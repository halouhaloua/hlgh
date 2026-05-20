from fastapi import APIRouter
from function.settings import BASE_LINE
from function.deployment.deploy import get_deploy_coordinate
from function.deployment.schema import DeployCoordinateRequest


from function.schema import ApiResponse

router = APIRouter()
# ------------------------ 舰船部署接口 -------------------------
@router.post("/get_deploy_coordinate", response_model=ApiResponse)
async def get_deploy_coordinate_api(request: DeployCoordinateRequest):
    """
    获取舰船部署坐标：根据敌船位置和舰船数量计算最优部署位置
    坐标格式为 [lon, lat]
    """
    try:
        # 使用默认的base_line如果未提供
        base_line = request.base_line or BASE_LINE['diaoyu_points']

        deploy_coordinates = get_deploy_coordinate(
            ships=request.ships,
            path=request.path,
            heading=request.heading,
            coordinate=request.enemy_ship_coordinate,
            base_line=base_line,
            default_gap=request.default_gap,
        )

        response_data = {
            "deploy_coordinates": deploy_coordinates[2],
            "deploy_bearing": deploy_coordinates[1],
            "enemy_ship_coordinate": request.enemy_ship_coordinate,
        }

        return ApiResponse(
            code=200,
            data=response_data,
            msg="舰船部署坐标计算成功"
        )

    except Exception as e:
        return ApiResponse(
            code=500,
            data=None,
            msg=f"舰船部署坐标计算失败: {str(e)}"
        )
