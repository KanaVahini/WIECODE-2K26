
from fastapi import APIRouter, HTTPException, Query

from ..memory.history_log import HistoryLog
from ..memory.vector_store import VectorStore
from .profile import require_user


router = APIRouter(
    prefix="/history",
    tags=["Conversation History"]
)

store = HistoryLog()


@router.get("/{user_id}")
def list_history(
    user_id: str,
    scenario: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):

    require_user(user_id)

    return store.list_history(
        user_id,
        scenario=scenario,
        limit=limit,
        offset=offset
    )


@router.get("/{user_id}/stats")
def history_stats(user_id: str):

    require_user(user_id)

    return store.stats(user_id)


@router.get("/{user_id}/{record_id}")
def get_record(user_id: str, record_id: str):

    require_user(user_id)

    record = store.get_record(
        user_id,
        record_id
    )

    if not record:
        raise HTTPException(
            404, "History record not found"
        )

    return record


@router.delete("/{user_id}/{record_id}")
def delete_record(user_id: str, record_id: str):

    require_user(user_id)

    record = store.get_record(
        user_id,
        record_id
    )

    if not record:
        raise HTTPException(
            404, "History record not found"
        )

    # Remove indexed user history before deleting
    # the underlying record.
    VectorStore().delete_user_index(user_id)

    store.delete_record(
        user_id,
        record_id
    )

    return {"deleted": True}
