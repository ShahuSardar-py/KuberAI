from fastapi import APIRouter

from kuberai import __version__
from kuberai.config import get_settings
from kuberai.llm.models import ModelRole, resolve_model

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    s = get_settings()
    return {
        "status": "ok",
        "version": __version__,
        "llm_mode": "proxy" if s.use_proxy else "direct",
        "models": {r.value: resolve_model(r, s) for r in ModelRole},
    }
