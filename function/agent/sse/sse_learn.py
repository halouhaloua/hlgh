from fastapi import FastAPI
from fastapi.responses import StreamingResponse
import asyncio
import time
import json
from datetime import datetime
import uuid  # 用于生成唯一消息ID

app = FastAPI(title="OpenAI 兼容 SSE 流式响应")

# 模拟 OpenAI 模型名称
MODEL_NAME = "gpt-3.5-turbo"


def openai_style_generator(prompt: str = "请生成一段示例文本"):
    """生成符合 OpenAI 流式响应格式的 SSE 数据"""
    # 生成唯一会话ID
    session_id = str(uuid.uuid4())
    # 模拟生成的文本内容（实际场景中替换为模型输出）
    full_response = f"你问的是：{prompt}？这是一个符合 OpenAI 风格的流式响应示例。"

    # 逐字生成流式内容（模拟模型实时输出）
    for _, char in enumerate(full_response):
        # OpenAI 格式核心字段
        data = {
            "id": session_id,  # 会话唯一ID
            "object": "chat.completion.chunk",  # 固定值，标识为流式片段
            "created": int(time.time()),  # Unix 时间戳（秒）
            "model": MODEL_NAME,  # 模型名称
            "choices": [
                {
                    "delta": {"content": char},  # 增量内容（单字符，实际可按词/句拆分）
                    "index": 0,  # 选择索引（默认0）
                    "finish_reason": None  # 未结束（为null）
                }
            ]
        }

        # 按 SSE 格式包装（data: + JSON字符串 + \n\n）
        sse_line = f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
        yield sse_line.encode("utf-8")

        # 模拟生成延迟（每字符间隔0.1秒）
        time.sleep(0.1)

    # 发送结束信号（finish_reason为stop）
    end_data = {
        "id": session_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": MODEL_NAME,
        "choices": [
            {
                "delta": {},  # 结束时delta为空
                "index": 0,
                "finish_reason": "stop"  # 标识结束
            }
        ]
    }
    yield f"data: {json.dumps(end_data, ensure_ascii=False)}\n\n".encode("utf-8")


@app.post("/v1/chat/completions")  # 对齐 OpenAI API 路径
async def chat_completions(
        prompt: str = "请生成一段示例文本"  # 实际场景中应接收OpenAI格式的请求体
):
    # OpenAI 风格的 SSE 响应头（与标准SSE一致，无需额外修改）
    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Content-Type": "text/event-stream",
        "Access-Control-Allow-Origin": "*"  # 跨域支持（前端调用需添加）
    }

    return StreamingResponse(
        openai_style_generator(prompt),
        headers=headers
    )


# 异步版本（适合对接异步模型API）
async def async_openai_generator(prompt: str = "请生成一段示例文本"):
    session_id = str(uuid.uuid4())
    full_response = f"你问的是：{prompt}？这是异步生成的 OpenAI 风格流式响应。"

    for char in full_response:
        data = {
            "id": session_id,
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": MODEL_NAME,
            "choices": [{"delta": {"content": char}, "index": 0, "finish_reason": None}]
        }
        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")
        await asyncio.sleep(0.1)  # 异步延迟

    # 结束信号
    end_data = {
        "id": session_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": MODEL_NAME,
        "choices": [{"delta": {}, "index": 0, "finish_reason": "stop"}]
    }
    yield f"data: {json.dumps(end_data, ensure_ascii=False)}\n\n".encode("utf-8")


@app.post("/v1/async-chat/completions")
async def async_chat_completions(prompt: str = "请生成一段示例文本"):
    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Content-Type": "text/event-stream",
        "Access-Control-Allow-Origin": "*"
    }
    return StreamingResponse(async_openai_generator(prompt), headers=headers)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8999, workers=1)  # 必须单进程