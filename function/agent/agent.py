import asyncio
import json
import time
import uuid
from typing import Any
from qwen_agent.llm import get_chat_model
from fastapi.middleware.cors import CORSMiddleware
from function.agent.tools_schema import FUNCTIONS, AVAILABLE_FUNCTIONS
from function.agent.websocket_manager import websocket_manager


# ========== OpenAI 兼容流式格式生成器 ==========
def openai_stream_wrapper(messages, model_name="qwen3", client_id: Any = None):
    llm = get_chat_model({
        'model': 'Qwen/Qwen3-4B-Instruct-2507-Q4_K_M',
        'model_server': 'http://localhost:8100/v1/',
        'api_key': 'EMPTY',
        'generate_cfg': {
            'fncall_prompt_type': 'nous',
            'max_input_tokens': 58000
        },
    })

    request_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    created = int(time.time())
    last_content = ""
    role_sent = False

    full_response = []
    # === 阶段1: 主模型输出（可能包含 function_call）===
    for chunk in llm.chat(messages=messages, functions=FUNCTIONS, stream=True):
        full_response = chunk
        # print(chunk)
        # 当content为空，openai api兼容的接口允许发送空delta
        current_content = chunk[0].get("content", "") if chunk else ""
        delta = {}

        # 发送 role（仅一次）
        if not role_sent:
            delta["role"] = "assistant"
            role_sent = True

        # 发送 content 增量
        if current_content.startswith(last_content): # openai api兼容的接口允许发送空delta
            new_text = current_content[len(last_content):]
            if new_text:
                delta["content"] = new_text
            last_content = current_content

            if chunk[0].get("function_call"):
                delta["function_call"] = chunk[0].get("function_call")

        # 如果这个新content没有增量，有tool call
        else:
            delta["content"] = current_content
            last_content = current_content

        # 构造 OpenAI chunk
        yield {
            "id": request_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model_name,
            "choices": [{"index": 0, "delta": delta, "finish_reason": None}]
        }

    if not full_response:
        return

    last_msg = full_response[-1]
    messages.extend(full_response)
    # print(last_msg)

    # === 阶段2: 处理 function_call ===
    if last_msg.get("function_call"):
        func_name = last_msg["function_call"]["name"]
        try:
            args = json.loads(last_msg["function_call"]["arguments"])
        except Exception as e:
            print(e)
            # 错误处理：作为普通 content 输出
            yield {
                "id": request_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model_name,
                "choices": [{"index": 0, "delta": {"content": "\n[Function call error]"}, "finish_reason": None}]
            }
            return

        if func_name not in AVAILABLE_FUNCTIONS:
            yield {
                "id": request_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model_name,
                "choices": [{"index": 0, "delta": {"content": f"\n[Function {func_name} not found]"}, "finish_reason": None}]
            }
            return

        # 执行函数并通知前端
        result = AVAILABLE_FUNCTIONS[func_name](**args)

        # 如果有websocket连接，向连接推送消息
        if client_id:
            # 在后台任务中发送，不阻塞流式输出
            try:
                loop = asyncio.get_running_loop()
                # 创建后台任务发送WebSocket消息
                task = loop.create_task(
                    websocket_manager.send_message(client_id, {"type": "tools result", "data": result['response']})
                )

                # 添加回调处理结果
                def on_done(task):
                    try:
                        response = task.result()
                        print(f"WebSocket发送成功，响应: {response}")
                    except Exception as e:
                        print(f"通过WebSocket发送消息失败: {e}")

                task.add_done_callback(on_done)
            except RuntimeError:  # 没有运行的事件循环
                print("警告：无法在后台发送WebSocket消息")


        # 将函数结果加入上下文（不流式返回给用户）
        messages.append({
            "role": "function",
            "name": func_name,
            "content": result['description'],
        })
        # print(messages)

        # === 阶段3: 最终回答（第二轮调用）===
        role_sent = False
        last_content = ""
        for chunk in llm.chat(messages=messages, functions=FUNCTIONS, stream=True):
            # print(chunk)
            current_content = chunk[0].get("content", "") if chunk else ""
            delta = {}
            # 首次发送role assistant
            if not role_sent:
                delta["role"] = "assistant"
                role_sent = True

            if current_content.startswith(last_content):
                new_text = current_content[len(last_content):]
                if new_text:
                    delta["content"] = new_text
                last_content = current_content
            else:
                delta["content"] = current_content
                last_content = current_content

            yield {
                "id": request_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model_name,
                "choices": [{"index": 0, "delta": delta, "finish_reason": None}]
            }

    # === 发送结束信号 ===
    yield {
        "id": request_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model_name,
        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]
    }



if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI, Request
    from fastapi.responses import StreamingResponse

    # ========== FastAPI 应用 ==========
    app = FastAPI()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 允许所有来源，生产环境具体配置
        allow_credentials=True,
        allow_methods=["*"],  # 允许所有HTTP方法
        allow_headers=["*"],  # 允许所有请求头
        # expose_headers=["Access-Control-Allow-Origin"]  # 可选：暴露的响应头
    )

    @app.post("/v1/chat/completions")
    async def chat_completions(request: Request):
        data = await request.json()

        # 将客户端的websocket id放在cookie中通过websocket推送消息
        client_id = request.cookies.get('client_id', None)
        print(client_id)

        messages = data.get("messages", [])
        stream = data.get("stream", False)
        model = data.get("model", "qwen3")

        if not stream:
            return {"error": "Only stream=True is supported in this endpoint"}

        async def openai_stream():
            for chunk in openai_stream_wrapper(messages, model_name=model, client_id=client_id):
                await asyncio.sleep(0)
                yield f"data: {json.dumps(chunk, separators=(',', ':'), ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(openai_stream(), media_type="text/event-stream")

    # 必须单进程
    uvicorn.run(app, host="0.0.0.0", port=8999, workers=1)







