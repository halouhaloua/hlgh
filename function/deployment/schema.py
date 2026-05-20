from pydantic import BaseModel
from typing import List,Optional

# 兵力部署
class DeployCoordinateRequest(BaseModel):
    ships: dict[str, List[float]]
    type_: str
    r: float | int
    path: list | None = None # 预留字段
    heading: float = None
    enemy_ship_coordinate: List[float]  # [lon, lat]
    base_line: Optional[List[List[float]]] = None  # [[lon, lat], [lon, lat], ...]
    default_gap: Optional[float] = 6.0
