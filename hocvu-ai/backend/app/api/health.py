from fastapi import APIRouter

from ..schemas.document import Health
from .common import Deps

router = APIRouter()


@router.get("/health")
async def health(deps: Deps) -> Health:
    return Health(embedding_status=deps.store.model.status, ollama_status=await deps.llm.status())
