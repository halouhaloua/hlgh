import json
from fastapi.responses import StreamingResponse
from function.agent.agent import openai_stream_wrapper
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Request
from function.agent.websocket_manager import websocket_manager


router = APIRouter()

# 带tool call的大模型接口
@router.post("/chat/completions")
async def chat_completions(request: Request):
    data = await request.json()

    # 将客户端的websocket id放在cookie中通过websocket推送消息
    client_id = request.cookies.get('client_id', None)

    if client_id is None:
        client_id = 'admin'
    # print(client_id)

    messages = data.get("messages", [])
    stream = data.get("stream", False)
    model = data.get("model", "qwen3")

    if not stream:
        return {"error": "Only stream=True is supported in this endpoint"}

    async def openai_stream():
        for chunk in openai_stream_wrapper(messages, model_name=model, client_id=client_id):
            yield f"data: {json.dumps(chunk, separators=(',', ':'), ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(openai_stream(), media_type="text/event-stream")


# websocket处理大模型tools与前端的通信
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