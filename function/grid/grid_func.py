import copy
import json
import geopandas as gpd
from function.settings import idx, GRID_SAVE_PATH
from shapely.geometry import box

COST = idx['cost']
WIND_WAVE_HEIGHT = idx['wind_wave_height']
LON = idx['lon']
LAT = idx['lat']


# ---------------- 在海图网格的基础上处理人工添加区域的网格（基于度数分辨率）-----------------
def process_incremental_data(
        polygons_gdf: gpd.GeoDataFrame,
        point_obstacles: list = None,
        coordinate_begin: tuple = None,
        coordinate_end: tuple = None,
        resolution_deg: float = 0.1,  # 新参数：度数分辨率
        grid: list[list[list]] = None,
        grid_meta: dict = None  # 传入元数据，用于获取经纬度范围和分辨率
):
    """
    基于面障碍（如陆地、礁石、沉船等）和点障碍，生成带航行代价的度数级网格。

    :param polygons_gdf: GeoDataFrame，包含所有面障碍（Polygon/MultiPolygon），CRS 应为 EPSG:4326 或已设置
    :param point_obstacles: List[Tuple[lon, lat]]，点障碍坐标列表
    :param coordinate_begin: (lon, lat) 网格区域左上角
    :param coordinate_end: (lon, lat) 网格区域右下角
    :param resolution_deg: 网格边长（度数）
    :param grid: 二维列表，包含海图数据的所有网格信息
    :param grid_meta: 网格元数据，包含经纬度范围等信息
    :return: 二维列表 grid，grid[i][j] = {"terrain": str, "threat": int, "cost": float}
    """
    if grid_meta is None:
        raise ValueError("必须提供 grid_meta 以获取经纬度范围和分辨率")

    # 从 grid_meta 获取范围和分辨率
    min_lon = grid_meta['min_lon']
    max_lon = grid_meta['max_lon']
    min_lat = grid_meta['min_lat']
    max_lat = grid_meta['max_lat']
    resolution_deg = grid_meta['resolution_deg']
    rows = grid_meta['rows']
    cols = grid_meta['cols']

    # 设置 CRS：确保 polygons_gdf 是 EPSG:4326
    if polygons_gdf.crs is None:
        polygons_gdf = polygons_gdf.set_crs("EPSG:4326")
    else:
        polygons_gdf = polygons_gdf.to_crs("EPSG:4326")

    # 裁剪网格区域优化性能
    if not polygons_gdf.empty:

        # 使用每个多边形的边界框
        for geom in polygons_gdf.geometry:
            if geom.is_empty:
                continue

            # 获取单个障碍物的边界
            minx, miny, maxx, maxy = geom.bounds

            # 计算网格索引范围
            # min_j = int((minx - min_lon) / resolution_deg)
            # max_j = int((maxx - min_lon) / resolution_deg)
            # min_i = int((miny - min_lat) / resolution_deg)
            # max_i = int((maxy - min_lat) / resolution_deg)

            min_j = max(0, int((minx - min_lon) / resolution_deg))
            max_j = min(len(grid[0]) - 1, int((maxx - min_lon) / resolution_deg))
            min_i = max(0, int((miny - min_lat) / resolution_deg))
            max_i = min(len(grid) - 1, int((maxy - min_lat) / resolution_deg))

            # 遍历这个障碍物可能影响的范围
            for i in range(min_i, max_i + 1):
                for j in range(min_j, max_j + 1):
                    # 如果已经是障碍物，跳过
                    if grid[i][j][COST] == 9999.0:
                        continue

                    lon_min = min_lon + j * resolution_deg
                    lat_min = min_lat + i * resolution_deg
                    lon_max = min_lon + (j + 1) * resolution_deg
                    lat_max = min_lat + (i + 1) * resolution_deg

                    cell = box(lon_min, lat_min, lon_max, lat_max)

                    if geom.intersects(cell):
                        grid[i][j][COST] = 9999.0

    # 处理点障碍
    if point_obstacles:
        for lon, lat in point_obstacles:
            # 计算点所在的网格索引
            j = int((lon - min_lon) // resolution_deg)
            i = int((lat - min_lat) // resolution_deg)

            if 0 <= i < rows and 0 <= j < cols:
                # 只有在非面障碍区域才设置点障碍（避免覆盖陆地）
                grid[i][j][COST] = 9999.0
    return grid, grid_meta


with open(GRID_SAVE_PATH) as f:
    data = json.load(f)

grid = data['grid']
grid_meta = data['grid_meta']


def initial_grid_arguments(grid_meta_data: dict, initial_grid_template: list[list[list]]):
    """
    返回一个处理前端障碍的函数，每次调用都基于 initial_grid_template 的干净副本。
    """
    def process_grid_with_ini_grid(polygons_gdf: gpd.GeoDataFrame, point_obstacles: list):
        # 每次都从模板 deep copy 一份新的 grid
        fresh_grid = copy.deepcopy(initial_grid_template)
        return process_incremental_data(
            polygons_gdf=polygons_gdf,
            point_obstacles=point_obstacles,

            grid=fresh_grid,      # 使用全新副本
            grid_meta=grid_meta_data
        )
    return process_grid_with_ini_grid


#----------- 网格后处理函数 -----------
grid_func = initial_grid_arguments(
    grid_meta_data=grid_meta,
    initial_grid_template=grid,  # 注意：这里传的是原始 grid，但不会被修改
)