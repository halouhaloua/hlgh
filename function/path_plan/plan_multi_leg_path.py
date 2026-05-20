from typing import List, Dict
from function.path_plan.path_planning import PathFinder
from function.patrol.patrol_planner import create_full_voyage_path
from function.settings import BASE_LINE
# 构建的网格数据（使用面障碍和点障碍）
from function.grid.grid_func import grid, grid_meta, grid_func
from shapely.geometry import Polygon
from function.logger import logger
from function.settings import idx
import geopandas as gpd
import time


COST = idx['cost']
WIND_WAVE_HEIGHT = idx['wind_wave_height']
LON = idx['lon']
LAT = idx['lat']

def plan_multi_leg_path(
        start: list,
        end: list,
        waypoints: List,
        speed: float,  # 注意：这里假设 speed 单位是 km/h
        tons: float = None,
        path_type: str = None,

        radar_zone: List[List[List[float]]] = None, # 隐蔽航路不经过雷达区域
        polygons: List[List[List[float]]] = None, # 面障碍
        points: list[list[float]] = None, # 点障碍
        zones_12nm: List[List[List[float]]] = None, # 慑压12海里外
        zones_24nm: List[List[List[float]]] = None, # 常规24海里外
) -> Dict:
    """
    规划多航段路径：起点 → 航经点1 → 航经点2 → ... → 终点
    使用 GeoJSON 面障碍和点障碍

    参数:
        start: 起点 (经度, 纬度)
        end: 终点 (经度, 纬度)
        waypoints: 航经点列表，每个为 (经度, 纬度)
        speed: 速度（km/h），用于计算耗时

    返回:
        dict 包含:
            - 'full_path': 完整路径（经纬度列表）
            - 'segments': 每段路径详情（起点、终点、路径、距离、耗时）
            - 'total_distance': 总距离（km）
            - 'total_time': 总耗时（小时）
    """
    a = time.time()
    # 构建人工障碍网格
    if radar_zone is None:
        radar_zone = []
    if polygons is None:
        polygons = []
    if points is None:
        points = []

    method = "A_star"

    # 有障碍的情况
    if polygons or points:
        # 处理点障碍
        points_obstacle = [l[:2] for l in points]
        # 处理面障碍
        frontend_polygons = []
        if polygons:
            frontend_polygons = [p for p in polygons if len(p) < 2000]

        # 处理网格数据
        if path_type == 'fast':
            method = "dijkstra"
            logger.info(path_type)
            # 只有陆地区域的网格网格
            if zones_24nm: # 正常区域边界 不进入24海里以内
                frontend_polygons.extend(zones_24nm)
            polygons = [Polygon(polygon) for polygon in frontend_polygons]  # 面障碍数据
            gdf = gpd.GeoDataFrame(geometry=polygons)  # 面障碍数据转为 GeoDataFrame
            grid_ = grid_func(polygons_gdf=gdf, point_obstacles=points_obstacle)[0]

        elif path_type == 'hidden':
            logger.info(path_type)
            if radar_zone: # 隐蔽航路 在雷达之外
                frontend_polygons.extend(radar_zone)
            if zones_24nm: # 非慑压在24海里边界之外
                frontend_polygons.extend(zones_24nm)
            polygons = [Polygon(polygon) for polygon in frontend_polygons]  # 面障碍数据
            gdf = gpd.GeoDataFrame(geometry=polygons)  # 面障碍数据转为 GeoDataFrame
            # 带有雷达区域的网格
            grid_ = grid_func(polygons_gdf=gdf, point_obstacles=points_obstacle)[0]

        elif path_type == 'deterrence':
            logger.info(path_type)
            if zones_12nm: # 慑压区域边界 不进入12海里以内
                frontend_polygons.extend(zones_12nm)
            polygons = [Polygon(polygon) for polygon in frontend_polygons]  # 面障碍数据
            gdf = gpd.GeoDataFrame(geometry=polygons)  # 面障碍数据转为 GeoDataFrame
            grid_ = grid_func(polygons_gdf=gdf, point_obstacles=points_obstacle)[0]

        else: # 一般航路
            logger.info("normal type")
            # 默认网格
            if zones_24nm:
                frontend_polygons.extend(zones_24nm)
            polygons = [Polygon(polygon) for polygon in frontend_polygons] # 面障碍数据
            gdf = gpd.GeoDataFrame(geometry=polygons)  # 面障碍数据转为 GeoDataFrame
            grid_ = grid_func(polygons_gdf=gdf, point_obstacles=points_obstacle)[0]
        # 初始化路径规划对象
        planner = PathFinder(grid=grid_, grid_meta=grid_meta)

    # 无障碍的情况 一般航路
    else:
        print('normal')
        logger.info("normal type")
        if zones_24nm:
            polygons = [Polygon(polygon) for polygon in zones_24nm]  # 面障碍数据
            gdf = gpd.GeoDataFrame(geometry=polygons)  # 面障碍数据转为 GeoDataFrame
            grid_ = grid_func(polygons_gdf=gdf, point_obstacles=[])[0]
            # 初始化路径规划对象
            planner = PathFinder(grid=grid_, grid_meta=grid_meta)
        else:
            planner = PathFinder(grid=grid, grid_meta=grid_meta)

    #  构建航段序列：[start, wp1, wp2, ..., end]
    leg_points = [start] + waypoints + [end]

    # ini_path 不再在主循环中构建，因为它可能不用于最终输出
    segments = []
    total_distance = 0.0
    total_time = 0.0

    # 逐段规划
    for i in range(len(leg_points) - 1):
        seg_start = leg_points[i]
        seg_end = leg_points[i + 1]

        optimized_path, _ = planner.find_path((seg_start[0],seg_start[1]), (seg_end[0],seg_end[1]),
                                              tons = tons, method = method)

        # 计算该段距离和时间
        detail, cost_time = planner.calculate_total_path_distance(optimized_path, speed)

        # print('seg',optimized_path)

        segment_info = {
            "from": seg_start,
            "to": seg_end,
            "path": optimized_path, # 这里存储的是从 seg_start 到 seg_end 的完整路径
            "distance_km": detail['total_distance'],
            "time_hr": cost_time  # 注意：calculate_total_path_distance 内部 speed 单位是 km/min
                                 # 所以 cost_time 单位是 min。如果 speed 传入的是 km/h，
                                 # 需要在这里转换。假设 speed 是 km/h，则 time_hr = (distance_km / speed) * 60
        }
        segments.append(segment_info)
        total_distance += detail['total_distance']
        if cost_time is not None:
            total_time += cost_time

    full_path = []
    # 拼接路径（避免重复点）
    if waypoints:
        for segment in segments:
            path = segment['path']
            full_path = full_path + path[1:]
    else:
        full_path = segments[0]['path']
    full_path = [list(p) for p in full_path]

    # 规划路径的沿途浪高
    wave_height = {}
    for point in full_path:
        i, j = planner.get_index(point)
        wave_height[f'{point}'] = grid[i][j][WIND_WAVE_HEIGHT]

    warn = "正常路径"
    if not planner.validate_final_path(full_path, tons):
        warn = "警告：最终路径可能包含不安全区域"

    b = time.time()
    print(f'路径规划时间花费{b-a}')

    return {
        "full_path": full_path,
        "wave_height": wave_height,
        "segments": segments,
        "warn": warn,
        "total_distance": total_distance,
        "total_time": total_time # 单位取决于 speed 的单位和转换逻辑
    }

# 获取所有路径
def plan_all_path(
        start: list,
        end: list,
        waypoints: List,
        speed: float,  # 注意：这里假设 speed 单位是 km/h
        tons: float = None,

        radar_zone: List[List[List[float]]] = None,
        polygons: List[List[List[float]]] = None,
        points: list[list[float]] = None,
        zones_12nm: List[List[List[float]]] = None,
        zones_24nm: List[List[List[float]]] = None,
):
    path_types = ['fast', 'hidden', 'deterrence','default']
    paths = {}
    for type_ in path_types:
        path = plan_multi_leg_path(
            start=start,
            end=end,
            waypoints=waypoints,
            speed=speed,
            tons=tons,
            path_type=type_,
            radar_zone=radar_zone,
            polygons=polygons,
            points=points,
            zones_12nm=zones_12nm,
            zones_24nm=zones_24nm,
        )
        paths[type_] = path

    paths['patrol'] = {
        'full_path': create_full_voyage_path(
            start=start,
            waypoints=waypoints,
            speed=speed,
            tons=tons,
            polygon_obstacles=polygons,
            point_obstacles=points,

            ring1_points=BASE_LINE['diaoyu_points'],
            ring2_points=BASE_LINE['chiwei_points'],
        )['full_union_path']
    }


    return paths

if __name__ == '__main__':
    p = plan_multi_leg_path([123.602218106, 27.4545557],[118.8411528, 22.53098964],waypoints=[],speed=30)
    print(p)