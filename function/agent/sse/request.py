import json
import requests

# 本地 OpenAI 兼容接口地址
API_URL = "http://localhost:8999/v1/chat/completions"


def openai_style_sse():
    """测试 OpenAI 风格的 SSE 流式响应"""
    # 1. 构造 OpenAI 风格的请求体（与官方 API 格式一致）
    request_body = {
        "messages": [{"role": "user", "content": "请详细介绍 FastAPI 的核心优势，用流式输出"}],
        "stream": True,  # 声明需要流式响应
        "model": "gpt-3.5-turbo"  # 匹配服务端模型名称
    }

    # 2. 请求头（模拟 OpenAI 客户端的请求格式）
    headers = {
        "Content-Type": "application/gis_data",
        "Accept": "text/event-stream"  # 明确接收 SSE 格式
    }

    try:
        # 3. 发送流式 POST 请求（stream=True 是核心）
        with requests.post(
                API_URL,
                json=request_body,
                headers=headers,
                stream=True,  # 开启流式接收，不等待全部数据
                timeout=30  # 超时时间（根据响应长度调整）
        ) as response:

            # 4. 检查请求是否成功（状态码 200 为正常）
            response.raise_for_status()
            print("✅ 连接成功，开始接收流式响应（OpenAI 风格）：\n")

            # 5. 逐行解析 SSE 响应（核心逻辑）
            full_response = ""  # 用于拼接完整响应
            for line in response.iter_lines():
                if line:  # 过滤空行（保持连接的心跳）
                    # 解码字节 → 字符串（处理中文需用 utf-8）
                    line_str = line.decode("utf-8").strip()

                    # 解析 OpenAI 风格的 SSE 格式（data: + JSON字符串）
                    if line_str.startswith("data:"):
                        # 提取 data: 后面的 JSON 内容
                        sse_data = line_str.split("data: ")[1]

                        # 忽略 OpenAI 可能的 "[DONE]" 结束标识
                        if sse_data == "[DONE]":
                            break

                        # 解析 JSON 数据（OpenAI 格式的核心字段）
                        try:
                            chunk = json.loads(sse_data)

                            # 提取增量内容（delta.content）
                            delta_content = chunk["choices"][0]["delta"].get("content", "")
                            if delta_content:
                                print(delta_content, end="", flush=True)  # 实时打印（不换行）
                                full_response += delta_content  # 拼接完整响应

                            # 检查是否结束（finish_reason 为 "stop"）
                            finish_reason = chunk["choices"][0]["finish_reason"]
                            if finish_reason == "stop":
                                print("\n\n✅ 流式响应结束！")
                                break

                        except json.JSONDecodeError as e:
                            print(f"\n❌ JSON 解析错误：{e}")
                        except KeyError as e:
                            print(f"\n❌ 缺少 OpenAI 格式字段：{e}")

            # 打印完整响应（方便对比）
            print(f"\n\n📝 完整响应内容：\n{full_response}")

    except requests.exceptions.ConnectionError:
        print("❌ 连接失败！请先启动本地 SSE 服务端（端口 8999）")
    except requests.exceptions.Timeout:
        print("❌ 请求超时！请检查服务端是否正常运行")
    except requests.exceptions.HTTPError as e:
        print(f"❌ 请求失败（状态码：{response.status_code}）：{e}")
    except Exception as e:
        print(f"❌ 未知错误：{e}")


if __name__ == "__main__":
    openai_style_sse()

