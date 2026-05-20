import json
import numpy as np
import geopandas as gpd
from function import settings
from shapely.geometry import box
from function.logger import logger
from shapely.strtree import STRtree
from function.settings import idx
from shapely.geometry import Point, Polygon, MultiPolygon, MultiPoint
from function.grid.wave_height import wave_height as wave_wind_height_list


COST = idx['cost']
LON = idx['lon']
LAT = idx['lat']
WIND_WAVE_HEIGHT = idx['wind_wave_height']

# -------------  从 GeoDataFrame 中提取指定 OBJL 类型的要素 ---------------
def extract_polygons_and_points(gdf, target_objls=None) -> dict:
    """
    从 GeoDataFrame 中提取指定 OBJL 类型的要素，
    并将 Polygon/MultiPolygon 汇总为 GeoDataFrame，
    将 Point/MultiPoint 汇总为 [(lon, lat), ...] 列表。

    :param gdf: 输入的 GeoDataFrame，需包含 'OBJL' 列和 geometry 列
    :return:
        polygons_gdf: GeoDataFrame，包含所有面要素（Polygon/MultiPolygon）
        points_list: List[Tuple[float, float]]，所有点坐标的列表 (lon, lat)
    """
    # 定义需要处理的 OBJL 类型
    # target_objls = [159, 86, 153]  # 沉船、障碍物、礁石
    # target_objls = [71, 73]  # 陆地区域、陆地区域

    # 默认航路的默认地图
    if target_objls is None:
        target_objls = [71, 73]

    mask = gdf['OBJL'].isin(target_objls)
    filtered_gdf = gdf[mask].copy()

    if filtered_gdf.empty:
        polygons_gdf = gpd.GeoDataFrame()
        point_coordinate = []

        detail = {
            'polygons_gdf': polygons_gdf,
            'point_coordinate': point_coordinate,
        }
        return detail

    # 分离面要素和点要素
    polygon_geoms = []
    point_coordinate = []

    for geom in filtered_gdf.geometry:
        if geom.is_empty:
            continue

        # 面要素：Polygon / MultiPolygon
        if isinstance(geom, (Polygon, MultiPolygon)):
            polygon_geoms.append(geom)

        # 点要素：Point / MultiPoint
        elif isinstance(geom, Point):
            point_coordinate.append((geom.x, geom.y))
        elif isinstance(geom, MultiPoint):
            for pt in geom.geoms:
                point_coordinate.append((pt.x, pt.y))

    # 构建面要素 GeoDataFrame
    if polygon_geoms:
        polygons_gdf = gpd.GeoDataFrame({'geometry': polygon_geoms}, crs=filtered_gdf.crs)
    else:
        polygons_gdf = gpd.GeoDataFrame(geometry=[], crs=filtered_gdf.crs)

    # 去重点坐标可能重复
    point_coordinate = list(set(point_coordinate))

    detail = {
        'polygons_gdf': polygons_gdf,
        'point_coordinate': point_coordinate,
    }

    return detail


# ---------------- 处理网格（基于度数分辨率）-----------------
def create_grid(
        polygons_gdf: gpd.GeoDataFrame,
        wind_wave_height: list = None,
        point_obstacles: list = None,
        coordinate_begin: tuple = None,
        coordinate_end: tuple = None,
        resolution_deg: float = 0.1,  # 新参数：网格分辨率（度数）
):
    """
    基于面障碍（如陆地、礁石、沉船等）和点障碍，生成带航行代价的度数级网格。

    :param polygons_gdf: GeoDataFrame，包含所有面障碍（Polygon/MultiPolygon），CRS 应为 EPSG:4326 或已设置
    :param wind_wave_height: 风浪高数据
    :param point_obstacles: List[Tuple[lon, lat]]，点障碍坐标列表
    :param coordinate_begin: (lon, lat) 网格区域左上角
    :param coordinate_end: (lon, lat) 网格区域右下角
    :param resolution_deg: 网格边长（度数），如 0.1 表示 0.1 度 × 0.1 度
    :param if_save_grid_json: 将网格数据保存到文件
    :return: 二维列表 grid，grid[i][j] = {"terrain": str, "threat": int, "cost": float}
    """


    if coordinate_begin is None or coordinate_end is None:
        raise ValueError("必须提供 coordinate_begin 和 coordinate_end")

    #  确定经纬度范围
    min_lon = min(coordinate_begin[0], coordinate_end[0])
    max_lon = max(coordinate_begin[0], coordinate_end[0])
    min_lat = min(coordinate_begin[1], coordinate_end[1])
    max_lat = max(coordinate_begin[1], coordinate_end[1])

    #  设置 CRS：确保 polygons_gdf 是 EPSG:4326
    if polygons_gdf.crs is None:
        polygons_gdf = polygons_gdf.set_crs("EPSG:4326")
    else:
        polygons_gdf = polygons_gdf.to_crs("EPSG:4326")

    # 计算网格行列数（基于度数分辨率）
    cols = int(np.ceil((max_lon - min_lon) / resolution_deg))
    rows = int(np.ceil((max_lat - min_lat) / resolution_deg))

    cols = max(1, cols)
    rows = max(1, rows)

    grid = [[[1, 0, None, None] for _ in range(cols)] for _ in range(rows)]


    logger.info('处理浪高数据')
    valid_wind_wave_data = []
    if wind_wave_height:
        # 过滤掉浪高为零的数据并预处理几何体
        for geom_data in wind_wave_height:
            value = geom_data['value']  # 风浪高
            if value == 0:
                continue

            # 预处理几何体
            latlngs = np.array(geom_data['latlngs'], dtype=np.float64)
            lnglats = latlngs[:, ::-1]  # [lat, lng] -> [lng, lat]
            geom = Polygon(lnglats)

            # 检查是否与目标区域相交
            if geom.intersects(box(min_lon, min_lat, max_lon, max_lat)):
                bounds = geom.bounds
                valid_wind_wave_data.append({
                    'geometry': geom,
                    'bounds': bounds,
                    'value': geom_data['value'],
                    'level': geom_data['level']
                })

    wave_tree = None
    if valid_wind_wave_data:
        wave_tree = STRtree([i['geometry'] for i in valid_wind_wave_data])

    #处理面障碍：使用空间索引优化（STRtree）
    logger.info('处理海图数据')
    if not polygons_gdf.empty:  # 非空

        tree = STRtree(polygons_gdf.geometry.values)

        for i in range(rows):
            for j in range(cols):

                lon_center = min_lon + j * resolution_deg
                lat_center = min_lat + i * resolution_deg

                grid[i][j][LON] = lon_center
                grid[i][j][LAT] = lat_center

                point = Point([lon_center, lat_center])

                # 使用空间索引快速查询：是否有任何面障碍与当前网格单元相交
                intersecting_geoms = tree.query(point, predicate='intersects')
                if len(intersecting_geoms) > 0:
                    grid[i][j][COST] = 9999
                
                if wave_tree:
                    intersecting_wave_geoms = wave_tree.query(point, predicate='within')
                    if len(intersecting_wave_geoms) > 0:
                        geoms = [valid_wind_wave_data[i] for i in intersecting_wave_geoms]
                        grid[i][j][WIND_WAVE_HEIGHT] = max([i['value'] for i in geoms])

    # 6. 处理点障碍
    if point_obstacles:
        for lon, lat in point_obstacles:
            # 计算点所在的网格索引
            j = int((lon - min_lon) // resolution_deg)
            i = int((lat - min_lat) // resolution_deg)

            if 0 <= i < rows and 0 <= j < cols:
                # 只有在非面障碍区域才设置点障碍（避免覆盖陆地）
                grid[i][j][COST] = 999

    logger.info('海图数据处理完成')



    # 网格元数据
    grid_meta = {
        'resolution_deg': resolution_deg,
        'min_lon': min_lon,
        'max_lon': max_lon,
        'min_lat': min_lat,
        'max_lat': max_lat,
        'rows': rows,
        'cols': cols,
        # 可选：经纬度到网格索引的映射函数
        # 'lon_to_col': lambda lon: int((lon - min_lon) // resolution_deg),
        # 'lat_to_row': lambda lat: int((lat - min_lat) // resolution_deg),
        # 'col_to_lon': lambda col: min_lon + col * resolution_deg,
        # 'row_to_lat': lambda row: min_lat + row * resolution_deg,
    }

    print(f"网格尺寸（列数, 行数）: {len(grid[0])}, {len(grid)}")
    print(f"分辨率: {resolution_deg} 度")
    print(f"经纬度范围: lon[{min_lon:.3f}, {max_lon:.3f}], lat[{min_lat:.3f}, {max_lat:.3f}]")
    print(f"左上角坐标: {coordinate_begin},右下角坐标: {coordinate_end}")

    return grid, grid_meta


# ------------------ 将海图数据处理为网格 ---------------------
# 读取geojson海图数据
gdf = gpd.read_file(settings.GEOJSON_PATH)
total_bounds = gdf.total_bounds  # geojson的基本参数 返回：[minx, miny, maxx, maxy]
print(f'geojson total_bounds([minx, miny, maxx, maxy]):{total_bounds}')
# 获取左上和右下点坐标
coordinate_begin = (float(total_bounds[0]), float(total_bounds[-1]))
coordinate_end = (float(total_bounds[2]), float(total_bounds[1]))
# 提取障碍物
logger.info("提取障碍物")
# 只含地形的网格 陆地区域、陆地区域 [71, 73]
land_obstacles = extract_polygons_and_points(gdf)

# 根据地形构建网格
#---------------- 构建快捷航路的默认网格 ------------------
logger.info("开始构建网格")
grid, grid_meta = create_grid(
    polygons_gdf=land_obstacles['polygons_gdf'],
    wind_wave_height=wave_wind_height_list,
    point_obstacles=land_obstacles['point_coordinate'],
    coordinate_begin=coordinate_begin,
    coordinate_end=coordinate_end,
    resolution_deg=settings.GRID_CELL_LENGTH,
)


grid_json = {
    'grid': grid,
    'grid_meta': grid_meta,
}

if __name__ == '__main__':
    with open(settings.GRID_SAVE_PATH, 'w', encoding='utf-8') as f:
        json.dump(grid_json, f, ensure_ascii=False, indent=4)

logger.info(f"网格存储在{settings.GRID_SAVE_PATH}")


