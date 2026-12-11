"""健康检查接口。"""

from fastapi import APIRouter

from app.errors import ok

router = APIRouter(tags=["health"])


@router.get("/api/health")
def health():
    return ok({"service": "up"})
