from pydantic import BaseModel,  Field
from typing import List,Optional, Any

class ApiResponse(BaseModel):
    code: int
    msg: str
    data: Optional[Any] = None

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


# =========== 钓鱼岛巡航数据模型定义 ===========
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


# =========== 兵力部署 ===========
class DeployCoordinateRequest(BaseModel):
    ships: dict[str, List[float]]
    type_: str
    r: float | int
    path: list | None = None # 预留字段
    heading: float = None
    enemy_ship_coordinate: List[float]  # [lon, lat]
    base_line: Optional[List[List[float]]] = None  # [[lon, lat], [lon, lat], ...]
    default_gap: Optional[float] = 6.0


# ============ 船只筛选 ==============
class ShipSelectionRequest(BaseModel):
    scenario: str = Field(..., description="场景类型：normal_patrol/law_enforce_raid/rescue_cooperation/joint_control/urgent_handle")
    target_longitude: float = Field(..., description="目标经度")
    target_latitude: float = Field(..., description="目标纬度")


# ============ 航线推断 ==============
class InferenceDetailRequest(BaseModel):
    lon: float
    lat: float
    course: float
    default_time: Optional[float] = 6.0
    default_speed: Optional[float] = 25.0


# ============== 路径预测响应和请求模型 ==============
class PathPredictRequest(BaseModel):
    heading: float  # 船只朝向
    speed: float  # 船只速度
    position: List[float]  # 当前位置 [lon, lat]
    destination_zone: List[List[float]]  # 目标区域 [[lon1, lat1], [lon2, lat2], ...]
    # 可选的历史数据参数（暂不使用）
    history_data: Optional[List] = None


class PathPredictResponse(BaseModel):
    full_path: List[List[float]]  # 完整路径 [[lon, lat], ...]
    cost_time: float  # 预计耗时（小时）
    destination: List[float]  # 目标点 [lon, lat]