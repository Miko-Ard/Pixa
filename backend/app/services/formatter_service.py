from __future__ import annotations

import asyncio

from app.database import add_prompt_history
from app.models.schemas import PromptStyleType, RefineResponse
from app.services import agy_client
from app.services.context_service import get_cached_snapshot, get_or_sync_context

_STYLE_INSTRUCTIONS: dict[PromptStyleType, str] = {
    "singkat": (
        "Output style: CONCISE (Singkat). Write a tight, direct, actionable prompt in 2–5 short sentences "
        "or bullet points with zero fluff."
    ),
    "teknis_detail": (
        "Output style: TECHNICAL DETAIL (Teknis Detail). Write a well-structured technical prompt with "
        "clear objective, exact file/symbol references from context, and numbered actionable steps."
    ),
    "bug_report": (
        "Output style: BUG REPORT. Structure the prompt with concise headings: "
        "Symptom, Context, Expected Behavior, and Requested Action."
    ),
}


def build_refine_prompt(
    context_summary: str,
    recent_messages_text: str,
    raw_transcript: str,
    style: PromptStyleType,
) -> str:
    style_rule = _STYLE_INSTRUCTIONS.get(style, _STYLE_INSTRUCTIONS["teknis_detail"])
    return f"""You are a STRICT prompt editor and formatter for an AI coding agent (Antigravity CLI).

RULES (MUST FOLLOW):
1. You are PURELY an editor & formatter, NOT a feature designer.
2. NEVER invent new features, requirements, libraries, or change the user's original intent.
3. Preserve exact technical terms, file names, function names, CLI commands, and error messages from the Context Snapshot and Recent Messages.
4. Fix speech-to-text mishearings using the Context Snapshot vocabulary (mixed Indonesian & English coding terms are normal). Remove spoken filler words (e.g., "ehh", "anu", "gitu", "kayak").
5. Keep the prompt language natural matching the user's spoken language (clean Indonesian with accurate English technical terms, or English if the user spoke English).
6. {style_rule}
7. Output ONLY the final ready-to-paste prompt. Do NOT add preamble like "Berikut hasil prompt:" or wrap the whole reply in markdown code fences.

=== CONTEXT SNAPSHOT ===
{context_summary or "(No session context selected)"}

=== LAST 1–2 RAW MESSAGES ===
{recent_messages_text or "(None)"}

=== RAW VOICE TRANSCRIPT ===
{raw_transcript.strip()}"""


async def refine_prompt(
    model_id: str,
    session_id: str,
    raw_transcript: str,
    style: PromptStyleType = "teknis_detail",
    auto_sync: bool = True,
) -> RefineResponse:
    cleaned_transcript = raw_transcript.strip()
    if not cleaned_transcript:
        raise ValueError("Transkrip suara masih kosong.")

    context_summary = ""
    recent_text = ""
    tokens_saved = True
    context_used = False
    recent_count = 0

    if session_id:
        if auto_sync:
            snapshot = await get_or_sync_context(session_id, model_id=model_id, force_full=False)
        else:
            snapshot = get_cached_snapshot(session_id)

        context_summary = snapshot.context_summary.strip()
        tokens_saved = snapshot.tokens_saved_by_cache
        context_used = bool(context_summary or snapshot.recent_messages)
        recent_count = len(snapshot.recent_messages)
        if snapshot.recent_messages:
            recent_text = "\n\n".join(
                f"{'USER' if m.role == 'user' else 'ASSISTANT'} (step {m.step_index}): {m.content}"
                for m in snapshot.recent_messages
            )

    prompt = build_refine_prompt(
        context_summary=context_summary,
        recent_messages_text=recent_text,
        raw_transcript=cleaned_transcript,
        style=style,
    )

    refined = await asyncio.to_thread(agy_client.invoke_prompt, model_id, prompt)
    if not refined:
        raise RuntimeError("Model mengembalikan prompt kosong.")

    history_id = add_prompt_history(
        session_id=session_id,
        model_id=model_id,
        style=style,
        raw_transcript=cleaned_transcript,
        refined_prompt=refined,
    )

    return RefineResponse(
        refined_prompt=refined,
        context_used=context_used,
        tokens_saved_by_cache=tokens_saved,
        style=style,
        history_id=history_id,
        recent_messages_count=recent_count,
        session_id=session_id,
    )
