from fastapi import APIRouter
from pydantic import BaseModel
from typing import List
from function.patrol.patrol_planner import find_closest_point_on_path

def get_point_to_region_distance_stage(point: list[float], region,
                                       near_dist=10.0, mid_dist=20.0, away_dist = 30.0, far_dist=40.0):
    """
    判断点到矩形区域的距离，并返回5个距离阶段
    """

    distance = find_closest_point_on_path(point, region)["distance_nm"]

    # 判断5个距离阶段
    if distance == 0:
        stage = 0
        desc = "点在区域内部/边界上"
    elif distance <= near_dist:
        stage = 1
        desc = f"极近区域,水炮（{distance}，<={near_dist}）"
    elif distance <= mid_dist:
        stage = 2
        desc = f"靠近区域，驱逐（{distance}，<={mid_dist}）"
    elif distance <= away_dist:
        stage = 3
        desc = f"中等距离，喊话（{distance}，<={mid_dist}）"
    elif distance <= far_dist:
        stage = 4
        desc = f"远离区域，喊话（{distance}，<={far_dist}）"
    else:
        stage = 5
        desc = f"极远区域，喊话（{distance}，>{far_dist}）"


    return distance, stage, desc


# 初始化 FastAPI 应用
router = APIRouter()

# 数据模型定义
class DistanceRequest(BaseModel):
    """请求体模型：点 + 多边形区域"""
    point: List[float]  # [经度, 纬度]
    region: List[List[float]]  # 多边形区域点列表 [[lng1, lat1], [lng2, lat2], ...]
    near_dist: float = 10      # 极近阈值
    mid_dist: float = 20       # 靠近阈值
    away_dist: float = 30      # 中等距离阈值
    far_dist: float = 40       # 远离阈值

# FastAPI 接口
@router.post("/suggestion", summary="判断点到多边形区域的距离阶段")
async def point_to_region_distance(request: DistanceRequest):
    """
    输入：经纬度点 + 多边形区域点列表
    输出：距离值、阶段 0~4、阶段描述
    """
    try:
        distance, stage, desc = get_point_to_region_distance_stage(
            point=request.point,
            region=request.region,
            near_dist=request.near_dist,
            mid_dist=request.mid_dist,
            away_dist=request.away_dist,
            far_dist=request.far_dist
        )

        return {
            "code": 200,
            "message": "success",
            "data": {
                "distance_nm": round(distance, 6),  # 距离（海里）
                "msg": stage,                     # 阶段 0-4
                "description": desc                 # 文字描述
            }
        }
    except Exception as e:
        return {
            "code": 500,
            "msg": f"计算失败：{str(e)}",
            "data": None
        }

