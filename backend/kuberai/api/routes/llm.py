from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from kuberai.llm import ModelRole, acomplete, resolve_model

router = APIRouter(prefix="/api/llm", tags=["llm"])


class PingRequest(BaseModel):
    role: ModelRole = ModelRole.FAST
    prompt: str = "Reply with the single word: pong"


@router.post("/ping")
async def ping(req: PingRequest) -> dict:
    """Smoke-test LiteLLM connectivity for a model role."""
    try:
        text = await acomplete([{"role": "user", "content": req.prompt}], role=req.role)
    except Exception as e:  # surface provider/config errors clearly
        raise HTTPException(status_code=502, detail=f"{type(e).__name__}: {e}") from e
    return {"model": resolve_model(req.role), "reply": text}
