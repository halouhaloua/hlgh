from fastapi import APIRouter

from function.schema import ApiResponse
from function.forecast.path_predict import ShipPathPredictor
from function.forecast.schema import PathPredictRequest, PathPredictResponse

router = APIRouter()
# ------------------------ 舰船路径预测接口 -------------------------
@router.post("/predict_ship_path", response_model=ApiResponse)
async def predict_ship_path_api(request: PathPredictRequest):
    """
    舰船路径预测：根据当前航向、航速、位置和目标区域预测完整航行路径
    坐标格式为 [lon, lat]
    """
    try:
        # 创建路径预测器实例
        predictor = ShipPathPredictor(
            heading=request.heading,
            speed=request.speed,
            position=request.position,
            destination_zone=request.destination_zone,
            history_data=request.history_data
        )

        # 预测路径
        prediction_result = predictor.predict_path()

        response_data = PathPredictResponse(
            full_path=prediction_result['full_path'],
            cost_time=prediction_result['cost_time'],
            destination=predictor.destination
        )

        return ApiResponse(
            code=200,
            data=response_data.dict(),  # 转换为字典格式
            msg="舰船路径预测成功"
        )

    except Exception as e:
        return ApiResponse(
            code=500,
            data=None,
            msg=f"舰船路径预测失败: {str(e)}"
        )