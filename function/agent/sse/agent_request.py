# client.py
import requests
import json
import sys

def chat_stream(query: str, base_url: str = "http://localhost:8999"):
    url = f"{base_url}/v1/chat/completions"
    headers = {"Content-Type": "application/gis_data"}
    data = {
        "model": "qwen3",
        "messages": [{"role": "user", "content": query}],
        "stream": True
    }

    with requests.post(url, headers=headers, json=data, stream=True) as response:
        if response.status_code != 200:
            print(f"Error: {response.status_code}")
            print(response.text)
            return

        client = response.iter_lines()
        full_reply = ""

        for line in client:
            if line:
                decoded_line = line.decode("utf-8")
                if decoded_line.strip() == "[DONE]":
                    break
                if decoded_line.startswith(" "):
                    # 提取 JSON 部分
                    json_str = decoded_line[1:]  # 去掉前导空格
                    try:
                        chunk = json.loads(json_str)
                        delta = chunk["choices"][0]["delta"]
                        content = delta.get("content", "")
                        if content:
                            #：使用 sys.stdout.write 并强制刷新
                            sys.stdout.write(content)
                            sys.stdout.flush()
                            full_reply += content
                    except Exception as e:
                        print(f"\n[Parse error]: {e}", file=sys.stderr)
                        continue

        print()  # 换行
        return full_reply

if __name__ == "__main__":
    user_input = "What's the weather in Paris?"
    print(f"User: {user_input}\nAssistant: ", end="")
    reply = chat_stream(user_input)


















# # client_openai_style.py
# import gis_data
# import requests
# import sys
#
# # 本地 OpenAI 兼容接口地址（与你的 FastAPI 服务匹配）
# API_URL = "http://localhost:8999/v1/chat/completions"
#
#
# def openai_style_sse(query: str = "What's the weather in Paris?"):
#     """使用 OpenAI 风格解析 SSE 流式响应"""
#     # 1. 构造 OpenAI 风格的请求体
#     request_body = {
#         "messages": [{"role": "user", "content": query}],
#         "stream": True,  # 声明需要流式响应
#         "model": "qwen3"  # 匹配服务端模型名称
#     }
#
#     # 2. 请求头
#     headers = {
#         "Content-Type": "application/gis_data",
#         "Accept": "text/event-stream"  # 明确接收 SSE 格式
#     }
#
#     try:
#         # 3. 发送流式 POST 请求
#         with requests.post(
#                 API_URL,
#                 gis_data=request_body,
#                 headers=headers,
#                 stream=True,  # 开启流式接收
#                 timeout=30
#         ) as response:
#
#             response.raise_for_status()
#             print(f"✅ 连接成功，开始接收流式响应...\n")
#             print(f"User: {query}\nAssistant: ", end="")
#
#             # 5. 逐行解析 SSE 响应
#             full_response = ""
#             for line in response.iter_lines():
#                 if line:  # 过滤空行
#                     # 解码字节 → 字符串
#                     line_str = line.decode("utf-8").strip()
#
#                     # 解析 OpenAI 风格的 SSE 格式（data: + JSON字符串）
#                     if line_str.startswith("data: "):  # 注意：你的 FastAPI 代码输出是 " data: {...}"
#                         # 提取 data: 后面的 JSON 内容
#                         sse_data = line_str[6:]  # 去掉 "data: " 前缀（注意空格）
#
#                         # 忽略 "[DONE]" 结束标识
#                         if sse_data == "[DONE]":
#                             break
#
#                         # 解析 JSON 数据
#                         try:
#                             chunk = gis_data.loads(sse_data)
#
#                             # 提取增量内容（delta.content）
#                             delta_content = chunk["choices"][0]["delta"].get("content", "")
#                             if delta_content:
#                                 # ✅ 关键：使用 sys.stdout 实现可靠流式输出
#                                 sys.stdout.write(delta_content)
#                                 sys.stdout.flush()
#                                 full_response += delta_content
#
#                             # 检查是否结束（finish_reason 为 "stop"）
#                             finish_reason = chunk["choices"][0].get("finish_reason")
#                             if finish_reason == "stop":
#                                 print("\n\n✅ 流式响应结束！")
#                                 break
#
#                         except gis_data.JSONDecodeError as e:
#                             print(f"\n❌ JSON 解析错误：{e}")
#                         except (KeyError, IndexError) as e:
#                             print(f"\n❌ 缺少 OpenAI 格式字段：{e}")
#
#             # 打印完整响应
#             print(f"\n\n📝 完整响应内容：\n{full_response}")
#             return full_response
#
#     except requests.exceptions.ConnectionError:
#         print("❌ 连接失败！请先启动本地 SSE 服务端（端口 8999）")
#     except requests.exceptions.Timeout:
#         print("❌ 请求超时！请检查服务端是否正常运行")
#     except requests.exceptions.HTTPError as e:
#         print(f"❌ 请求失败（状态码：{response.status_code}）：{e}")
#     except Exception as e:
#         print(f"❌ 未知错误：{e}")
#
#
# if __name__ == "__main__":
#     # 测试 function calling + 流式输出
#     user_query = "What's the weather like in Tokyo?"
#     openai_style_sse(user_query)