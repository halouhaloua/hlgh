from typing import List, Dict, Tuple
import math
import geopandas as gpd
from shapely.geometry import Polygon
from shapely.ops import unary_union
from pyproj import CRS, Geod
from geographiclib.geodesic import Geodesic
from function.logger import logger

# 全局地理计算器
GEOD = Geodesic.WGS84

# 获取UTM坐标系
def _get_utm_crs(longitude: float, latitude: float) -> CRS:
    utm_zone = math.floor((longitude + 180) / 6) + 1
    epsg_code = 32600 + utm_zone if latitude >= 0 else 32700 + utm_zone
    return CRS.from_epsg(epsg_code)

# 获取环岛缓冲区边界线
def island_buffer_patrol(
    baseline_points: List[Tuple[float, float]],
    patrol_offset_nm: float = 3.0,
    speed_knots: float = None,
    island_name: str = "岛屿"
) -> Dict:
    if len(baseline_points) < 3:
        raise ValueError("基线点不足，无法构成多边形。")

    poly = Polygon(baseline_points)
    gdf = gpd.GeoDataFrame(geometry=[poly], crs="EPSG:4326")

    center = poly.centroid
    utm_crs = _get_utm_crs(center.x, center.y) # 获取岛屿中心的UTM坐标参考系
    gdf_utm = gdf.to_crs(utm_crs) # 根据获取的UTM带号将基线坐标转换到UTM平面坐标系

    offset_m = patrol_offset_nm * 1852.0 # 海里转换为米，定义偏移量
    buffered = gdf_utm.geometry.buffer(offset_m) # 构建缓冲区
    ring_line_utm = buffered.boundary.iloc[0] # 提取缓冲区的边界线

    gdf_ring = gpd.GeoDataFrame(geometry=[ring_line_utm], crs=utm_crs).to_crs("EPSG:4326") # 将边界线坐标转换回WGS84经纬度坐标系
    ring_line = gdf_ring.geometry.iloc[0] # 提取坐标列表
    coords = list(ring_line.coords) # 转为列表格式

    # 计算巡逻环多边形周长：通过大地测量方法计算相邻坐标点之间的距离并求和
    length_m = sum(
        GEOD.Inverse(p1[1], p1[0], p2[1], p2[0])['s12']
        for p1, p2 in zip(coords, coords[1:] + [coords[0]])
    )
    length_nm = length_m / 1852.0
    cycle_time = 0
    if speed_knots:
        cycle_time = length_nm / speed_knots if speed_knots > 0 else float('inf')

    return {
        "name": island_name,
        "ring_coords": coords,
        "total_distance_nm": round(length_nm, 2),
        "cycle_time_hours": round(cycle_time, 2),
        "polygon": Polygon(coords),
        "geometry": ring_line,  # shapely LineString
    }

def find_closest_point_on_path(point: List[float], path: List[Tuple[float, float]]) -> dict:
    """
    找出 path 上距离 point 最近的点及其索引
    point: [lon, lat]
    path: [(lon, lat), ...]
    """
    min_dist = float('inf')
    best_idx = 0
    GEOD = Geod(ellps="WGS84")

    for i, p in enumerate(path):
        _, _, dist = GEOD.inv(point[0], point[1], p[0], p[1])
        if dist < min_dist:
            min_dist = dist
            best_idx = i

    return {
        "closest_point": path[best_idx],
        "index": best_idx,
        "distance_nm": round(min_dist / 1852, 1)
    }

def find_closest_points_between_rings(ring1_coords: list, ring2_coords: list):
    """
    找出两个巡逻环上测地线距离最近的两个点

    返回:
        dict 包含:
            - 'point1': (lon, lat) on ring1
            - 'point2': (lon, lat) on ring2
            - 'distance_nm': 最近距离（海里）
            - 'index1', 'index2': 对应索引
    """
    min_dist_m = float('inf')
    best_i, best_j = 0, 0
    GEOD = Geod(ellps="WGS84")

    for i, p1 in enumerate(ring1_coords):
        for j, p2 in enumerate(ring2_coords):
            _, _, dist_m = GEOD.inv(p1[0], p1[1], p2[0], p2[1])
            if dist_m < min_dist_m:
                min_dist_m = dist_m
                best_i, best_j = i, j

    return {
        "point1": ring1_coords[best_i],
        "point2": ring2_coords[best_j],
        "distance_nm": round(min_dist_m / 1852, 1),
        "index1": best_i,
        "index2": best_j
    }

def build_eight_shape_path(ring1_coords: List[Tuple], ring2_coords: List[Tuple], connection: Dict) -> List[Tuple]:
    """
    构建8字形巡航路径：
    1. 从钓鱼岛环上靠近连接点的位置开始巡航
    2. 完成钓鱼岛环
    3. 沿连接线前往赤尾屿环
    4. 完成赤尾屿环
    5. 沿连接线返回钓鱼岛环
    6. 循环
    """
    p1 = connection['point1']  # 钓鱼岛侧最近点
    p2 = connection['point2']  # 赤尾屿侧最近点

    # 找到钓鱼岛环上最接近连接点的索引
    idx1 = min(range(len(ring1_coords)), key=lambda i: GEOD.Inverse(
        ring1_coords[i][1], ring1_coords[i][0], p1[1], p1[0]
    )['s12'])

    # 找到赤尾屿环上最接近连接点的索引
    idx2 = min(range(len(ring2_coords)), key=lambda i: GEOD.Inverse(
        ring2_coords[i][1], ring2_coords[i][0], p2[1], p2[0]
    )['s12'])

    # 构建路径：从钓鱼岛环的指定点开始 -> 环1 -> 连接线 -> 环2 -> 连接线 -> 环1...
    path = []

    # 1. 从钓鱼岛环的指定点开始
    path.extend(ring1_coords[idx1:] + ring1_coords[:idx1])

    # 2. 连接线（从钓鱼岛环的起始点到赤尾屿环的起始点）
    path.append(p1)
    path.append(p2)

    ring2_coords.reverse()
    idx2 = len(ring2_coords) - idx2
    # 3. 赤尾屿环
    path.extend(ring2_coords[idx2:] + ring2_coords[:idx2])

    # 4. 连接线（从赤尾屿环的起始点返回钓鱼岛环的起始点）
    path.append(p2)
    path.append(p1)

    # 为了动画循环，将路径首尾相连
    path.append(path[0])

    return path

def island_patrol(
    patrol_offset_nm: float = 24.0,
    speed_knots: float = 15.0,
    ring1_points: List[Tuple[float,float]] = None,
    ring2_points: List[Tuple[float,float]] = None,
    name_1: str = '',
    name_2: str = ''
) -> Dict:
    if ring1_points is None:
        raise ValueError("ring1_points 不能为空")
    ring1 = island_buffer_patrol(ring1_points, patrol_offset_nm, speed_knots, name_1)

    result = {"diaoyu": ring1,'ring1': ring1}

    if ring2_points:
        ring2 = island_buffer_patrol(ring2_points, patrol_offset_nm, speed_knots, name_2)
        connection = find_closest_points_between_rings(ring1["ring_coords"], ring2["ring_coords"])

        # 构建8字形路径
        eight_shape_path = build_eight_shape_path(ring1["ring_coords"], ring2["ring_coords"], connection)

        # 融合几何体（用于静态图显示）
        union_geom = unary_union([ring1["polygon"], ring2["polygon"]])

        result.update({
            "chiwei": ring2,
            "ring2": ring2,
            "connection": connection,
            "union_geometry": union_geom.boundary,
            "eight_shape_path": eight_shape_path # 新增：完整的8字形路径
        })

    return result


def create_full_voyage_path(
    patrol_offset_nm: float = 12.0,
    speed: float = 20.0,
    ring1_points: List[Tuple[float,float]] = None,
    ring2_points: List[Tuple[float,float]] = None,
    name_1: str = '',
    name_2: str = '',

    start: List[float] = None,
    waypoints: List[List[float]] = None,
    point_obstacles = None,
    polygon_obstacles = None,
    tons: float = None,
) -> Dict:
    """
    先从船只当前位置到巡逻线（单岛环或双岛8字形），再进行巡逻
    """
    logger.info("patrol type")
    if start is None:
        raise ValueError("起点 'start' 不能为空")

    # 1. 生成巡逻路径
    voyage_path = island_patrol(
        patrol_offset_nm=patrol_offset_nm,
        speed_knots=speed,
        ring1_points=ring1_points,
        ring2_points=ring2_points,
        name_1=name_1,
        name_2=name_2,
    )

    # 2. 判断是单岛还是双岛模式
    if "eight_shape_path" in voyage_path:
        # --- 双岛模式 ---
        patrol_path_key = "eight_shape_path"
        patrol_path = voyage_path[patrol_path_key]
    else:
        # --- 单岛模式 ---
        # 使用钓鱼岛（ring1）的环作为巡逻路径
        patrol_path_key = "single_island_path"
        patrol_path = voyage_path["ring1"]["ring_coords"]

    # 单次绕岛巡逻耗时
    length_m = sum(
        GEOD.Inverse(p1[1], p1[0], p2[1], p2[0])['s12']
        for p1, p2 in zip(patrol_path, patrol_path[1:] + [patrol_path[0]])
    )

    length_nm = length_m / 1852.0

    circle_time = length_nm / speed

    patrol_path_describe =  f"绕岛巡逻环的路径长度为{length_nm}海里,按{speed}海里/h速度的单圈巡逻时间为{circle_time}小时。"

    # 3. 找到巡逻路径上离起点最近的点
    closest_detail = find_closest_point_on_path(start, patrol_path)
    end_point = closest_detail["closest_point"]
    end_idx = closest_detail["index"]

    # 4. 重新排列巡逻路径，使其从该点开始
    rotated_patrol_path = patrol_path[end_idx:] + patrol_path[:end_idx]
    # 用时导入
    from function.path_plan.plan_multi_leg_path import plan_multi_leg_path

    path_to_patrol = plan_multi_leg_path(
        start=start,
        end=list(end_point),
        waypoints=waypoints,
        speed=speed,
        points=point_obstacles,
        polygons=polygon_obstacles,
        tons=tons,
    )
    to_patrol_zone_path_describe = (f"船只按{speed}海里每小时的速度抵达巡逻区（巡逻环）所花费的时间为{path_to_patrol['total_time']}小时，"
                                    f"船只抵达巡逻区（巡逻环）的路径长度为{path_to_patrol['total_distance']}海里。")

    describe = to_patrol_zone_path_describe + patrol_path_describe

    # 6. 合并路径：前往 + 巡逻
    full_union_path = path_to_patrol['full_path'] + rotated_patrol_path

    return {
        "describe": describe,
        "voyage_path": voyage_path,
        "path_to_patrol": path_to_patrol,
        "closest_detail": closest_detail,
        "rotated_patrol_path": rotated_patrol_path,
        "full_union_path": full_union_path,
    }

# # --- 示例使用 ---
# if __name__ == "__main__":
#     # 示例数据
#     diaoyu_points = [
#         (123.4583, 25.7350), (123.4567, 25.7367), (123.4567, 25.7400),
#         (123.4583, 25.7450), (123.6783, 25.9300), (123.6850, 25.9300),
#         (123.6883, 25.9267), (123.6900, 25.9233), (123.6900, 25.9217),
#         (123.5567, 25.7200), (123.5533, 25.7200), (123.4600, 25.7333),
#         (123.4583, 25.7350)
#     ]
#
#     chiwei_points = [
#         (124.5617, 25.9217), (124.5533, 25.9200), (124.5550, 25.9217),
#         (124.5583, 25.9250), (124.5617, 25.9250), (124.5617, 25.9217)
#     ]
#
#     # 测试 island_patrol
#     print("--- 测试 island_patrol ---")
#     result = island_patrol(
#         patrol_offset_nm=12.0,
#         speed_knots=15.0,
#         ring1_points=diaoyu_points,
#         ring2_points=chiwei_points,
#         name_1='钓鱼岛',
#         name_2='赤尾屿'
#     )
#     print(f"钓鱼岛环周长: {result['diaoyu']['total_distance_nm']} 海里")
#     print(f"赤尾屿环周长: {result['chiwei']['total_distance_nm']} 海里")
#     print(f"两岛最近点距离: {result['connection']['distance_nm']} 海里")
#     print(f"8字形路径长度: {len(result['eight_shape_path'])} 个点")
#
#     # 测试 create_full_voyage_path
#     print("\n--- 测试 create_full_voyage_path ---")
#     start_pos = [122.5, 25.0]  # 起点位置
#     full_voyage_result = create_full_voyage_path(
#         patrol_offset_nm=12.0,
#         speed=15.0,
#         ring1_points=diaoyu_points,
#         ring2_points=chiwei_points,
#         name_1='钓鱼岛',
#         name_2='赤尾屿',
#         start=start_pos,
#         # waypoints=None, point_obstacles=None, polygon_obstacles=None # 示例中未设置
#     )
#
#     print(f"从起点到巡逻线的路径长度: {len(full_voyage_result['path_to_patrol']['full_path'])} 个点")
#     print(f"最近点距离起点: {full_voyage_result['closest_detail']['distance_nm']} 海里")
#     print(f"完整航行路径总长度: {len(full_voyage_result['full_union_path'])} 个点")
#     print("路径计算完成。")