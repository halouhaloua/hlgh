from fastapi import APIRouter
from function.path_plan.plan_multi_leg_path import plan_multi_leg_path, plan_all_path
from function.path_plan.schema import PathRequest
from function.schema import ApiResponse

router = APIRouter()
# ------------------------ 路径规划 -------------------------
@router.post("/plan_multi_leg_path", response_model=ApiResponse)
async def plan_multi_leg_path_api(request: PathRequest):
    """
    规划多航段路径：起点 → 航经点1 → 航经点2 → ... → 终点
    所有坐标格式为 [lon, lat]
    """
    # try:
    if request.path_type == 'all':
        response_data = plan_all_path(
            start=request.start,
            end=request.end,
            waypoints=request.waypoints,
            speed=request.speed,
            points=request.point_obstacles,  # 点障碍
            polygons=request.polygon_obstacles,  # 面障碍
            tons=request.tons,
            radar_zone=request.radar_zone,
            zones_12nm=request.zones_12nm,
            zones_24nm=request.zones_24nm,
        )
    else:
        response_data = plan_multi_leg_path(
            start=request.start,
            end=request.end,
            waypoints=request.waypoints,
            speed=request.speed,
            points=request.point_obstacles,  # 点障碍
            polygons=request.polygon_obstacles,  # 面障碍
            tons=request.tons,
            path_type=request.path_type,
            radar_zone=request.radar_zone,
            zones_12nm=request.zones_12nm,
            zones_24nm=request.zones_24nm,
        )

    return ApiResponse(
        code=200,
        data=response_data,
        msg="路径规划成功"
    )

    # except HTTPException:
    #     raise  # 重新抛出 FastAPI 的 HTTPException
    # except Exception as e:
    #     return ApiResponse(
    #         code=500,
    #         data=None,
    #         msg=f"路径规划失败: {str(e)}"
    #     )