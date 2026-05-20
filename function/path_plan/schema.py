from pydantic import BaseModel
from typing import List

# =========== 路径规划数据模型定义 ===========
class PathRequest(BaseModel):
    """
    路径规划请求体
    所有坐标格式为 [lon, lat]
    """
    start: List[float]  # [lon, lat]
    end: List[float]    # [lon, lat]
    waypoints: List[List[float]] = []  # [[lon, lat], ...]
    path_type: str = None
    speed: float = 30.0  # km/h
    tons: float = None

    radar_zone: List[List[List[float]]] = [] # [[[lon, lat], ...], ...] 多边形列表
    point_obstacles: List[List[float]] = []  # [[lon, lat], ...]
    polygon_obstacles: List[List[List[float]]] = []  # [[[lon, lat], ...], ...] 多边形列表
    zones_12nm: List[List[List[float]]] = [] # 慑压类型的区域边界
    zones_24nm: List[List[List[float]]] = [] # 其他的类型的区域边界