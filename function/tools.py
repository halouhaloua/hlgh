import math
from typing import List, Tuple
from matplotlib import pyplot as plt
import numpy as np
from geopy.distance import geodesic
from geopy.point import Point


plt.rcParams['font.family'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False




#--------------- 计算朝某个方向引动某距离后的坐标 -----------------
def calculate_new_position_geopy(lon, lat, bearing, distance_nm):
    """
    使用geopy库计算新位置（更精确）
    """
    start_point = Point(latitude=lat, longitude=lon)

    # geopy使用公里，海里条件下需要转换
    distance_km = distance_nm * 1.852  # 1海里 = 1.852公里

    # 计算新位置
    destination = geodesic(kilometers=distance_km).destination(
        start_point, bearing
    )

    return  destination.longitude, destination.latitude

# 使用示例
# new_lon, new_lat = calculate_new_position_geopy(116.4074, 39.9042, 260, 10)
# print(f"精确计算结果: ({new_lat:.6f}, {new_lon:.6f})")

# -------------- 计算距离 ----------------
def calculate_distance(
        coordinates: np.ndarray | list,
        target: tuple,
        unit: str = 'km'
) -> np.ndarray | float:
    """
    使用Haversine公式向量化计算多个经纬度坐标到目标点的大圆距离

    参数:
    coordinates: shape为 (N, 2) 的 ndarray，每行是 [lon, lat]
    target: 目标点 (lon, lat) —— 注意：顺序是 (经度, 纬度)
    unit: 距离单位，可选 'km'（公里，默认）、'm'（米）、'mi'（英里）、'nmi'（海里）

    返回:
    shape为 (N,) 的距离数组（单位由 unit 指定）或 距离 distance 标量
    """
    # 地球半径（单位：公里）
    EARTH_RADIUS_KM = 6371.0
    EARTH_RADIUS_MI = 3958.8  # 英里
    EARTH_RADIUS_NMI = 3440.1  # 海里

    if np.asarray(coordinates).ndim == 1:
        lon1, lat1 = coordinates
        lon2, lat2 = target

        # 将十进制度数转换为弧度
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)

        # 计算纬度和经度的差值
        delta_lat = lat2_rad - lat1_rad
        delta_lon = lon2_rad - lon1_rad

        # Haversine公式
        a = (math.sin(delta_lat / 2) ** 2 +
             math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        # 根据单位选择地球半径
        if unit.lower() == 'km':
            distance = EARTH_RADIUS_KM * c
        elif unit.lower() == 'm':
            distance = EARTH_RADIUS_KM * c * 1000
        elif unit.lower() == 'mi':
            distance = EARTH_RADIUS_MI * c
        elif unit.lower() == 'nmi':
            distance = EARTH_RADIUS_NMI * c
        else:
            raise ValueError("单位必须是 'km', 'm', 'mi', 或 'nmi'")

        return distance

    else:
        coords = np.asarray(coordinates)
        if coords.ndim != 2 or coords.shape[1] != 2:
            raise ValueError("coordinates 必须是 shape 为 (N, 2) 的数组，每行格式为 [lon, lat]")

        target_lon, target_lat = target

        # 提取经度和纬度（注意：输入是 [lon, lat]）
        lons = coords[:, 0]
        lats = coords[:, 1]

        # 转换为弧度（NumPy 向量化）
        lat1 = np.radians(lats)
        lon1 = np.radians(lons)
        lat2 = np.radians(target_lat)
        lon2 = np.radians(target_lon)

        # 差值
        delta_lat = lat2 - lat1
        delta_lon = lon2 - lon1

        # Haversine 公式（全部向量化）
        a = (np.sin(delta_lat / 2) ** 2 +
             np.cos(lat1) * np.cos(lat2) * np.sin(delta_lon / 2) ** 2)

        # 避免除零或浮点误差导致 sqrt(1 - a) 为负（虽然理论上 a ∈ [0,1]）
        a = np.clip(a, 0, 1)
        c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))

        # 选择半径
        if unit.lower() == 'km':
            radius = EARTH_RADIUS_KM
        elif unit.lower() == 'm':
            radius = EARTH_RADIUS_KM * 1000
        elif unit.lower() == 'mi':
            radius = EARTH_RADIUS_MI
        elif unit.lower() == 'nmi':
            radius = EARTH_RADIUS_NMI
        else:
            raise ValueError("单位必须是 'km', 'm', 'mi', 或 'nmi'")

        distance = radius * c
        return distance

# if __name__ == "__main__":
#     # 北京和上海的坐标
#     beijing_lat, beijing_lon = 39.9042, 116.4074
#     shanghai_lat, shanghai_lon = 31.2304, 121.4737
#
#     # 计算距离（公里）
#     distance_km = calculate_distance((123.2231, 25.6467), (123.4575, 25.7404),'nmi')
#     print(f"北京到上海的距离: {distance_km:.2f} nmi")
#
#     # 计算距离（米）
#     distance_m = calculate_distance((beijing_lon, beijing_lat), (shanghai_lon, shanghai_lat), 'm')
#     print(f"北京到上海的距离: {distance_m:.0f} 米")
#
#     # 计算距离（英里）
#     distance_mi = calculate_distance((beijing_lon, beijing_lat), (shanghai_lon, shanghai_lat), 'mi')
#     print(f"北京到上海的距离: {distance_mi:.2f} 英里")


def points_on_radius_circle(center: list, distance_km: float,
                      num_points: int = 360) -> List:
    """
    计算以指定经纬度为中心、指定距离为半径的圆周上的点

    参数:
    center_lat: 中心点纬度（十进制度数）
    center_lon: 中心点经度（十进制度数）
    distance_km: 距离半径（公里）
    num_points: 返回的点的数量（默认36个，每10度一个点）

    返回:
    [(lat, lon), ...] 圆周上的点列表
    """
    # 地球半径（公里）
    EARTH_RADIUS_KM = 6371.0

    # 将距离转换为弧度
    angular_distance = distance_km / EARTH_RADIUS_KM

    center_lon, center_lat = center

    # 将中心点转换为弧度
    center_lat_rad = math.radians(center_lat)
    center_lon_rad = math.radians(center_lon)

    points = []

    # 计算圆周上的点
    for i in range(num_points):
        # 方位角（从北开始，顺时针）
        bearing = math.radians(i * (360 / num_points))

        # 使用球面三角公式计算目标点
        lat_rad = math.asin(
            math.sin(center_lat_rad) * math.cos(angular_distance) +
            math.cos(center_lat_rad) * math.sin(angular_distance) * math.cos(bearing)
        )

        lon_rad = center_lon_rad + math.atan2(
            math.sin(bearing) * math.sin(angular_distance) * math.cos(center_lat_rad),
            math.cos(angular_distance) - math.sin(center_lat_rad) * math.sin(lat_rad)
        )

        # 规范化经度到 [-180, 180]
        lon_rad = (lon_rad + 3 * math.pi) % (2 * math.pi) - math.pi

        # 转换回十进制度数
        lat_deg = math.degrees(lat_rad)
        lon_deg = math.degrees(lon_rad)

        points.append([lon_deg, lat_deg])

    return points


# 使用示例
if __name__ == "__main__":
    # 以北京为中心，50公里半径
    center_lat, center_lon = 39.9042, 116.4074
    radius_km = 1

    circle_points = points_on_radius_circle([center_lon, center_lat], radius_km, num_points=36)
    print(circle_points)
    x = [p[0] for p in circle_points]
    y = [p[1] for p in circle_points]
    plt.plot(x, y, '--')
    plt.show()

    print(f"以北京为中心，{radius_km}公里半径的圆周上的点：")
    for i, (lat, lon) in enumerate(circle_points[:5]):  # 只显示前5个点
        print(f"点{i + 1}: 纬度 {lat:.6f}, 经度 {lon:.6f}")
    print(f"... 共{len(circle_points)}个点")


def calculate_bearing(coordinate1, coordinate2):
    """
    计算从点1到点2的方位角（bearing），以正北为0度，顺时针方向为正。

    参数:
        coordinate1: 起点的纬度和经度（十进制度数）
        coordinate2: 终点的纬度和经度（十进制度数）

    返回:
        bearing: 方位角，范围 [0, 360) 度
    """

    lon1, lat1 = coordinate1
    lon2, lat2 = coordinate2

    # 将十进制度转换为弧度
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)

    # 计算经度差
    d_lon = lon2_rad - lon1_rad

    # 使用球面三角公式计算方位角
    y = math.sin(d_lon) * math.cos(lat2_rad)
    x = (math.cos(lat1_rad) * math.sin(lat2_rad) -
         math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(d_lon))

    bearing_rad = math.atan2(y, x)

    # 转换为度，并调整到 [0, 360) 范围
    bearing_deg = math.degrees(bearing_rad)
    bearing_deg = (bearing_deg + 360) % 360

    return bearing_deg


# 示例用法
if __name__ == "__main__":
    # 北京到上海的方位角
    beijing_lat, beijing_lon = 39.9042, 116.4074
    shanghai_lat, shanghai_lon = 31.2304, 121.4737

    bearing = calculate_bearing((beijing_lon, beijing_lat), (shanghai_lon, shanghai_lat))
    print(f"从北京到上海的方位角: {bearing:.2f}°")


# ===========================================================
#----------- 线性计算地图网格索引，不再适合当前的网格 ---------------
def get_index(coordinate: Tuple[float, float],
              min_lon: float , max_lon: float ,
              min_lat: float , max_lat: float ,
              rows: int, cols: int,) -> Tuple[int, int]:
    """
    将经纬度坐标转换为网格索引
    参数:
        coor: 经纬度坐标，格式为 (经度, 纬度)
    返回:
        网格索引，格式为 (行索引, 列索引)
    """
    lon, lat = coordinate
    # 计算每个网格的经度和纬度跨度
    lon_step = (max_lon - min_lon) / cols  # 经度方向网格数量
    lat_step = (max_lat - min_lat) / rows  # 纬度方向网格数量

    # 计算网格索引
    j = int((lon - min_lon) / lon_step)  # 列索引（东西方向）
    i = int((lat - min_lat) / lat_step)  # 行索引（南北方向）

    # 处理边界情况（防止因浮点数精度问题导致编号越界）
    j = min(j, cols - 1)
    i = min(i, rows - 1)

    return i, j
# ===========================================================