html = """
<!DOCTYPE html>
<html>
<head>
    <title>WebSocket接口测试</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
        }

        h1, h2 {
            color: #333;
        }

        .section {
            background: #f5f5f5;
            padding: 15px;
            margin: 15px 0;
            border-radius: 5px;
        }

        input, textarea, button {
            margin: 10px 0;
            padding: 8px;
            width: 100%;
            box-sizing: border-box;
        }

        button {
            background: #4CAF50;
            color: white;
            border: none;
            cursor: pointer;
            padding: 12px;
        }

        button:hover {
            background: #45a049;
        }

        .status {
            padding: 10px;
            margin: 10px 0;
            border-radius: 5px;
        }

        .connected {
            background: #d4edda;
            color: #155724;
        }

        .disconnected {
            background: #f8d7da;
            color: #721c24;
        }

        .log {
            background: #e9ecef;
            padding: 10px;
            max-height: 400px;
            overflow-y: auto;
            font-family: monospace;
            font-size: 14px;
        }

        .log-item {
            margin: 5px 0;
            padding: 5px;
            border-bottom: 1px solid #ddd;
        }

        .log-sent {
            color: #0066cc;
        }

        .log-received {
            color: #009900;
        }

        .log-system {
            color: #666;
        }
    </style>
</head>
<body>
    <h1>WebSocket接口测试</h1>

    <div class="section">
        <h2>1. 连接WebSocket</h2>
        <label for="clientId">客户端ID:</label>
        <input type="text" id="clientId" placeholder="输入客户端ID或留空自动生成" value="test_client_123">
        <button onclick="connectWebSocket()">连接WebSocket</button>
        <button onclick="disconnectWebSocket()" style="background: #dc3545;">断开连接</button>

        <div id="connectionStatus" class="status disconnected">
            状态: 未连接
        </div>
    </div>

    <div class="section">
        <h2>2. 测试HTTP API发送消息</h2>
        <label for="messageContent">消息内容:</label>
        <textarea id="messageContent" rows="3">{"content": "Hello from HTTP API"}</textarea>
        <button onclick="sendViaHttp()">通过HTTP API发送消息</button>
    </div>

    <div class="section">
        <h2>3. 直接发送WebSocket消息</h2>
        <label for="directMessage">直接发送的消息:</label>
        <input type="text" id="directMessage" value="Hello WebSocket">
        <button onclick="sendDirectMessage()">直接发送WebSocket消息</button>
    </div>

    <div class="section">
        <h2>4. 发送心跳消息</h2>
        <button onclick="sendPing()">发送Ping心跳</button>
    </div>

    <div class="section">
        <h2>消息日志</h2>
        <div id="messageLog" class="log">
            <!-- 日志将在这里显示 -->
        </div>
    </div>

    <script>
        let websocket = null;
        const baseUrl = window.location.origin.replace('http', 'ws');
        const httpBaseUrl = window.location.origin;

        function addLog(message, type = 'system') {
            const logDiv = document.getElementById('messageLog');
            const logItem = document.createElement('div');
            logItem.className = `log-item log-${type}`;
            logItem.innerHTML = `[${new Date().toLocaleTimeString()}] ${message}`;
            logDiv.appendChild(logItem);
            logDiv.scrollTop = logDiv.scrollHeight;
        }

        function connectWebSocket() {
            const clientId = document.getElementById('clientId').value || '';
            const url = `${baseUrl}/v1/ws/${clientId}`;

            addLog(`正在连接到: ${url}`, 'system');

            try {
                websocket = new WebSocket(url);

                websocket.onopen = function(event) {
                    const statusDiv = document.getElementById('connectionStatus');
                    statusDiv.className = 'status connected';
                    statusDiv.innerHTML = '状态: 已连接 ✓';
                    addLog('WebSocket连接成功', 'system');
                };

                websocket.onclose = function(event) {
                    const statusDiv = document.getElementById('connectionStatus');
                    statusDiv.className = 'status disconnected';
                    statusDiv.innerHTML = '状态: 已断开 ✗';
                    addLog('WebSocket连接已关闭', 'system');
                };

                websocket.onerror = function(error) {
                    addLog('连接出错: ' + error, 'system');
                };

                websocket.onmessage = function(event) {
                    try {
                        const data = JSON.parse(event.data);
                        addLog(`收到: ${JSON.stringify(data, null, 2)}`, 'received');

                        // 如果是请求类型，自动回复
                        if (data.type === 'request') {
                            setTimeout(() => {
                                const response = {
                                    type: 'response',
                                    request_id: data.request_id,
                                    response: `已收到请求: ${data.message}`
                                };
                                websocket.send(JSON.stringify(response));
                                addLog(`自动回复请求: ${JSON.stringify(response)}`, 'sent');
                            }, 1000);
                        }
                    } catch (e) {
                        addLog(`收到消息: ${event.data}`, 'received');
                    }
                };

            } catch (error) {
                addLog('连接失败: ' + error, 'system');
            }
        }

        function disconnectWebSocket() {
            if (websocket) {
                websocket.close();
                websocket = null;
            }
        }

        async function sendViaHttp() {
            const clientId = document.getElementById('clientId').value || 'test_client_123';
            const messageContent = document.getElementById('messageContent').value;

            try {
                addLog(`通过HTTP API发送消息到客户端 ${clientId}: ${messageContent}`, 'sent');

                const response = await fetch(`${httpBaseUrl}/v1/send_message/${clientId}`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/gis_data',
                    },
                    body: messageContent
                });

                const result = await response.gis_data();
                addLog(`HTTP响应: ${JSON.stringify(result, null, 2)}`, 'received');

            } catch (error) {
                addLog('HTTP请求失败: ' + error, 'system');
            }
        }

        function sendDirectMessage() {
            if (!websocket || websocket.readyState !== WebSocket.OPEN) {
                addLog('WebSocket未连接，请先连接', 'system');
                return;
            }

            const message = document.getElementById('directMessage').value;
            websocket.send(message);
            addLog(`直接发送: ${message}`, 'sent');
        }

        function sendPing() {
            if (!websocket || websocket.readyState !== WebSocket.OPEN) {
                addLog('WebSocket未连接，请先连接', 'system');
                return;
            }

            const pingMsg = JSON.stringify({ type: 'ping' });
            websocket.send(pingMsg);
            addLog(`发送心跳: ${pingMsg}`, 'sent');
        }

        // 页面加载时自动连接
        window.onload = function() {
            addLog('页面加载完成，点击"连接WebSocket"按钮开始测试', 'system');
        };
    </script>
</body>
</html>
"""
