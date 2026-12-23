from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.database import delete_prompt_history, list_prompt_history
from app.models.schemas import HistoryItem, RefineRequest, RefineResponse
from app.services.formatter_service import refine_prompt

router = APIRouter(tags=["refine"])


@router.post("/refine", response_model=RefineResponse)
async def post_refine(body: RefineRequest) -> RefineResponse:
    try:
        return await refine_prompt(
            model_id=body.model_id,
            session_id=body.session_id,
            raw_transcript=body.raw_transcript,
            style=body.style,
            auto_sync=body.auto_sync,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal merapikan prompt: {exc}") from exc


@router.get("/history", response_model=list[HistoryItem])
async def get_history(limit: int = Query(default=30, ge=1, le=200)) -> list[HistoryItem]:
    rows = list_prompt_history(limit=limit)
    return [HistoryItem(**row) for row in rows]


@router.delete("/history/{history_id}")
async def remove_history(history_id: int) -> dict[str, bool]:
    deleted = delete_prompt_history(history_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="History item not found")
    return {"deleted": True}
