from pydantic import BaseModel,  Field
from typing import List,Optional, Any


# 钓鱼岛巡航数据模型定义
class IslandPatrolRequest(BaseModel):
    tons: float = None
    patrol_offset_nm: float = 24.0  # 巡逻偏移距离（海里）
    speed_knots: float = 15.0       # 航速（节）
    ring1_points: List[List[float]]  # 钓鱼岛基线点，格式：[[lon, lat], ...]
    ring2_points: Optional[List[List[float]]] = None  # 赤尾屿基线点（可选）
    name_1: str = "钓鱼岛"
    name_2: str = "赤尾屿"
    start: List[float]  # [lon, lat]
    waypoints: List[List[float]] = []  # [[lon, lat], ...]

    point_obstacles: List[List[float]] = []  # [[lon, lat], ...]    手动传入的障碍点
    polygon_obstacles: List[List[List[float]]] = []  # [[[lon, lat], ...], ...] 多边形列表