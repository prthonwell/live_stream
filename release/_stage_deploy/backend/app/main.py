from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.avatars import avatars_dir
from app.config import get_settings
from app.errors import AppError, error_response
from app.routers import auth, health, streams, users, verify

settings = get_settings()

app = FastAPI(title="live_stream API", version="0.1.0")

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
app.include_router(verify.router)
app.mount("/api/avatars", StaticFiles(directory=str(avatars_dir())), name="avatars")
