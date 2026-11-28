
from fastapi import APIRouter, HTTPException

from ..memory.db import database_stats
from ..memory.knowledge_graph import KnowledgeGraph
from ..memory.history_log import HistoryLog
from ..memory.vector_store import VectorStore
from ..reply.scenario_scripts import ScenarioScripts

from .profile import require_user


router = APIRouter(
    prefix="/debug",
    tags=["Debug and Diagnostics"]
)


@router.get("/database")
def database_diagnostics():

    return {
        "status": "healthy",
        "database": "SQLite",
        "tables": database_stats()
    }


@router.get("/vectors")
def vector_diagnostics():

    try:

        vectors = VectorStore()

        return vectors.stats()

    except Exception:
        raise HTTPException(
            503, "Vector store unavailable"
        )


@router.get("/{user_id}/memory")
def memory_diagnostics(user_id: str):

    user = require_user(user_id)

    if not user.get("synthetic"):
        raise HTTPException(
            403, "Synthetic diagnostics only"
        )

    graph = KnowledgeGraph()
    history = HistoryLog()
    scripts = ScenarioScripts()

    return {
        "user_id": user_id,
        "knowledge_graph": graph.stats(user_id),
        "history": history.stats(user_id),
        "scenarios": scripts.list_scenarios()
    }


@router.get("/system")
def system_diagnostics():

    return {
        "project": "Sign2Speech",
        "module": "Person 1",
        "database": "SQLite",
        "vector_database": "ChromaDB",
        "embedding_model": (
            "intfloat/multilingual-e5-small"
        ),
        "retrieval": "Dense + BM25 + RRF",
        "grounding_enabled": True,
        "policy_filter_enabled": True,
        "advance_context_enabled": True,
        "prepared_responses_enabled": True,
        "learning_requires_approval": True,
        "automatic_speech": False,
        "supported_languages": [
            "en", "hi", "kn", "kn-en"
        ]
    }
