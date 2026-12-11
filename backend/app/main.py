"""FastAPI 入口：路由挂载、CORS、生命周期启动抽检 worker。"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.avatars import avatars_dir
from app.config import get_settings
from app.errors import AppError, error_response
from app.publish_probe import start_probe_workers
from app.routers import auth, health, publish_streams, streams, users, verify

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    start_probe_workers()
    yield


app = FastAPI(title="live_stream API", version="0.1.0", lifespan=lifespan)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError):
    return error_response(exc)


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"code": 50000, "message": "服务器错误", "data": None},
    )


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(streams.router)
app.include_router(publish_streams.router)
app.include_router(verify.router)
app.mount("/api/avatars", StaticFiles(directory=str(avatars_dir())), name="avatars")
