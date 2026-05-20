import json
from typing import Optional, Any
from pydantic import BaseModel
from shapely.geometry import mapping

from fastapi.responses import HTMLResponse
from function.agent.my_html import html
from fastapi.responses import StreamingResponse
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Request

from function.settings import BASE_LINE
from function.agent.agent import openai_stream_wrapper
# 参数模型
from function.agent.websocket_manager import websocket_manager, send_message_to_client
# 路径规划
from function.path_plan.plan_multi_leg_path import plan_multi_leg_path, plan_all_path
# 获取巡航路线
from function.patrol.patrol_planner import create_full_voyage_path
from function.forecast.path_predict import ShipPathPredictor
# 兵力部署位置
from function.deployment.deploy import get_deploy_coordinate
from function.suggestion.vessel import router as vessel_router
# 路径推断
from function.forecast.test.path_inference_point import get_inference_detail

from function.schema import (PathRequest, IslandPatrolRequest, DeployCoordinateRequest, InferenceDetailRequest,
                             PathPredictRequest, PathPredictResponse)

#-------------------- 定义路由 ---------------------
router = APIRouter()
router.include_router(vessel_router)
#----------------- 定义响应参数模型 -----------------------
class ApiResponse(BaseModel):
    code: int
    msg: str
    data: Optional[Any] = None


#---------------- websocket处理大模型tools与前端的通信 ------------
@router.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    """WebSocket 端点"""
    # 连接客户端
    connected_client_id = await websocket_manager.connect(websocket, client_id)

    try:
        while True:
            # 接收客户端消息
            data = await websocket.receive_text()
            await websocket_manager.handle_message(connected_client_id, data)

    except WebSocketDisconnect:
        websocket_manager.disconnect(connected_client_id)

# --------------------- 带tool call的大模型接口 ---------------
@router.post("/chat/completions")
async def chat_completions(request: Request):
    data = await request.json()

    # 将客户端的websocket id放在cookie中通过websocket推送消息
    # client_id = request.cookies.get('client_id', None)
    #
    # if client_id is None:
    #     client_id =
    # # print(client_id)

    messages = data.get("messages", [])
    stream = data.get("stream", False)
    model = data.get("model", "qwen3")

    if not stream:
        return {"error": "Only stream=True is supported in this endpoint"}

    async def openai_stream():
        for chunk in openai_stream_wrapper(messages, model_name=model, client_id='1'):
            yield f"data: {json.dumps(chunk, separators=(',', ':'), ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(openai_stream(), media_type="text/event-stream")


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

#------------------------------- 获取巡航线路api ----------------------------
# 辅助函数：将 Shapely 几何对象转为 GeoJSON 兼容格式
def geometry_to_geojson(geom):
    if geom is None:
        return None
    try:
        return mapping(geom)
    except Exception as e:
        print(e)
        return str(geom)  # fallback


@router.post("/island_patrol")
def island_patrol_api(request: IslandPatrolRequest):
    """
    生成岛屿巡逻路径：
    - 若仅提供 ring1_points：返回单岛巡逻环
    - 若同时提供 ring1_points 和 ring2_points：返回双岛8字形联合巡逻路径
    """
    try:
        result = create_full_voyage_path(
            patrol_offset_nm=request.patrol_offset_nm,
            speed=request.speed_knots,
            ring1_points=[(pt[0], pt[1]) for pt in request.ring1_points],  # 转为 (lon, lat) tuple
            ring2_points=[(pt[0], pt[1]) for pt in request.ring2_points] if request.ring2_points else None,
            name_1=request.name_1,
            name_2=request.name_2,
            start = request.start,
            waypoints = request.waypoints,
            point_obstacles = request.point_obstacles,
            polygon_obstacles = request.polygon_obstacles,
            tons = request.tons,
        )

        # 从 result 中获取 voyage_path 部分
        voyage_result = result["voyage_path"]

        # 序列化结果：将 Shapely 对象转为 GeoJSON 或坐标列表
        serializable_result = {
            "ring1(diaoyu)": {
                "name": voyage_result["diaoyu"]["name"],
                "ring_coords": voyage_result["diaoyu"]["ring_coords"],
                "total_distance_nm": voyage_result["diaoyu"]["total_distance_nm"],
                "cycle_time_hours": voyage_result["diaoyu"]["cycle_time_hours"],
                "polygon": geometry_to_geojson(voyage_result["diaoyu"]["polygon"]),
                "geometry": geometry_to_geojson(voyage_result["diaoyu"]["geometry"])
            }
        }

        if "chiwei" in voyage_result:
            serializable_result.update({
                "ring2(chiwei)": {
                    "name": voyage_result["chiwei"]["name"],
                    "ring_coords": voyage_result["chiwei"]["ring_coords"],
                    "total_distance_nm": voyage_result["chiwei"]["total_distance_nm"],
                    "cycle_time_hours": voyage_result["chiwei"]["cycle_time_hours"],
                    "polygon": geometry_to_geojson(voyage_result["chiwei"]["polygon"]),
                    "geometry": geometry_to_geojson(voyage_result["chiwei"]["geometry"])
                },
                "connection": voyage_result["connection"],
                "union_geometry": geometry_to_geojson(voyage_result["union_geometry"]),
                "eight_shape_path": voyage_result["eight_shape_path"]
            })

        # 添加其他路径信息
        serializable_result.update({
            "path_to_patrol": result["path_to_patrol"],
            "closest_detail": result["closest_detail"],
            "full_union_path": result["full_union_path"]
        })

        return ApiResponse(
            code=200,
            data=serializable_result,
            msg="巡航路线规划成功"
        )

    except ValueError as e:
        return ApiResponse(
            code=400,
            data=None,
            msg=f"巡航路线规划失败: {str(e)}"
        )
    except Exception as e:
        return ApiResponse(
            code=500,
            data=None,
            msg=f"巡航路线规划失败: {str(e)}"
        )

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
            type_=request.type_,
            r=request.r,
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

# ------------------------ 航线推断接口 -------------------------
@router.post("/get_inference_detail", response_model=ApiResponse)
async def get_inference_detail_api(request: InferenceDetailRequest):
    """
    获取航线推断详情：根据船舶当前位置、航向等信息推断最可能的航线并返回详细信息
    """
    try:
        result = get_inference_detail(
            lon=request.lon,
            lat=request.lat,
            course=request.course,
            default_time=request.default_time,
            default_speed=request.default_speed
        )

        return ApiResponse(
            code=200,
            data=result,
            msg="航线推断详情获取成功"
        )

    except Exception as e:
        return ApiResponse(
            code=500,
            data=None,
            msg=f"航线推断详情获取失败: {str(e)}"
        )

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


#------------ 定义一个根路径测试socket -----------
@router.get("/")
async def get():
    # 返回上面的HTML内容
    return HTMLResponse(html)

# 封装一个向指定socket client发消息的http api
@router.post("/send_message/{client_id}")
async def send_message_to_client_api(client_id: str, message: dict):
    """通过HTTP API向客户端发送消息
    具体为通过http请求接收到要向谁发消息，再通过socket转发过去那个客户端
    """
    response = await send_message_to_client(client_id, message.get("content", ""))
    if response is not None:
        return {"status": "success", "client_id": client_id, "response": response}
    else:
        return {"status": "failed", "message": "客户端未响应或已断开"}





