from __future__ import annotations

from fastapi import APIRouter, Query

from app.models.schemas import ModelInfo
from app.services import agy_client

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=list[ModelInfo])
async def get_models(refresh: bool = Query(default=False)) -> list[ModelInfo]:
    return agy_client.list_models(force_refresh=refresh)
