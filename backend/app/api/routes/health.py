from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_paths
from app.core.paths import QreadPaths

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check(paths: QreadPaths = Depends(get_paths)) -> dict[str, str]:
    return {
        "status": "healthy",
        "service": "qread-backend",
        "qread_root": str(paths.root),
    }
