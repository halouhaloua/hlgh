from backend import router 
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware



app = FastAPI(
    title="模型",
    version="1.0.0"
)



# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有来源，生产环境具体配置
    allow_credentials=True,
    allow_methods=["*"],  # 允许所有HTTP方法
    allow_headers=["*"],  # 允许所有请求头
    expose_headers=["*"]  # 可选：暴露的响应头
)

# 将舰艇API路由集成到主应用中
app.include_router(
    router,
    prefix="/v1",
    # tags=["海警"]
)



if __name__ == "__main__":
    import uvicorn
    # 流式响应单进程
    uvicorn.run(app, host="0.0.0.0", port=8202, workers=1)