from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from typing import Dict, Optional
import asyncio
import json
import uuid
from datetime import datetime


class WebSocketManager:
    def __init__(self):
        # 存储所有活跃的 WebSocket 连接
        self.active_connections: Dict[str, WebSocket] = {}
        # 存储等待响应的请求
        self.waiting_requests: Dict[str, asyncio.Future] = {}

    async def connect(self, websocket: WebSocket, client_id: str = None):
        """连接客户端"""
        if client_id is None:
            client_id = str(uuid.uuid4())

        await websocket.accept()
        self.active_connections[client_id] = websocket
        print(f"客户端 {client_id} 已连接")
        return client_id

    def disconnect(self, client_id: str):
        """断开客户端连接"""
        if client_id in self.active_connections:
            del self.active_connections[client_id]
        # 清理等待的请求
        for req_id in list(self.waiting_requests.keys()):
            if req_id.startswith(client_id):
                future = self.waiting_requests.pop(req_id)
                if not future.done():
                    future.set_exception(WebSocketDisconnect())
        print(f"客户端 {client_id} 已断开")

    async def send_message(self, client_id: str, message: any) -> Optional[str]:
        """
        向客户端发送消息并等待响应

        Args:
            client_id: 客户端ID
            message: 要发送的消息

        Returns:
            客户端的响应消息，如果超时则返回None
        """
        if client_id not in self.active_connections:
            raise ValueError(f"客户端 {client_id} 不在线")

        websocket = self.active_connections[client_id]

        # 生成请求ID
        request_id = f"{client_id}_{uuid.uuid4()}"
        # 创建 Future 对象用于等待响应
        response_future = asyncio.Future()
        self.waiting_requests[request_id] = response_future

        try:
            # 发送消息
            await websocket.send_text(json.dumps({
                "type": "request",
                "request_id": request_id,
                "message": message,
                "timestamp": datetime.now().isoformat()
            }))

            # 等待客户端响应（设置超时）
            response = await asyncio.wait_for(response_future, timeout=30.0)
            return response

        except asyncio.TimeoutError:
            # 超时处理
            if request_id in self.waiting_requests:
                del self.waiting_requests[request_id]
            print(f"请求 {request_id} 超时")
            return None
        except Exception as e:
            # 异常处理
            if request_id in self.waiting_requests:
                del self.waiting_requests[request_id]
            print(f"发送消息时出错: {e}")
            raise

    async def handle_message(self, client_id: str, data: str):
        """处理客户端消息关闭对应id的future对象"""
        try:
            message_data = json.loads(data)
            msg_type = message_data.get("type")

            if msg_type == "response" and "request_id" in message_data:
                # 这是request的响应
                request_id = message_data["request_id"]
                response_data = message_data.get("response")

                if request_id in self.waiting_requests:
                    future = self.waiting_requests[request_id]
                    if not future.done():
                        future.set_result(response_data)
                    del self.waiting_requests[request_id]

            elif msg_type == "ping":
                # 心跳消息
                await self.active_connections[client_id].send_text(
                    json.dumps({"type": "pong", "timestamp": datetime.now().isoformat()})
                )

        except json.JSONDecodeError:
            print("收到无效的JSON消息")
        except Exception as e:
            print(f"处理消息时出错: {e}")

# 创建全局 WebSocket 管理器实例
websocket_manager = WebSocketManager()


# 封装的函数：服务端向客户端发送消息并等待响应
# 可以用ip当作client_id，连接agent的时候可以获取到
async def send_message_to_client(client_id: str, message: any) -> Optional[str]:
    """
    服务端向指定客户端发送消息并等待响应

    Args:
        client_id: 目标客户端ID
        message: 要发送的消息

    Returns:
        客户端的响应，如果失败或超时则返回None
    """
    try:
        response = await websocket_manager.send_message(client_id, message)
        return response
    except Exception as e:
        print(f"发送请求失败: {e}")
        return None

if __name__ == "__main__":
    import uvicorn
    app = FastAPI()

    @app.websocket("/v1/ws/{client_id}")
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

    # API 端点示例：外部调用封装好的socket连接发送消息
    @app.post("/send_message/{client_id}")
    async def send_message_to_client_api(client_id: str, message: dict):
        """通过HTTP API向客户端发送消息
        具体为通过http请求接收到要向谁发消息，再通过socket转发过去那个客户端
        """
        response = await send_message_to_client(client_id, message.get("content", ""))
        if response is not None:
            return {"status": "success", "client_id": client_id, "response": response}
        else:
            return {"status": "failed", "message": "客户端未响应或已断开"}


    from fastapi.responses import HTMLResponse
    from function.agent.my_html import html


    @app.get("/")
    async def get():
        # 返回上面的HTML内容
        return HTMLResponse(html)

    uvicorn.run(app, host="0.0.0.0", port=8000)