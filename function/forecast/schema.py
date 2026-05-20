from pydantic import BaseModel
from typing import List,Optional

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