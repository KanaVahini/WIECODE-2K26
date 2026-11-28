
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool

from ..memory.context_store import ContextStore
from ..memory.prepared_store import PreparedMessageStore
from .profile import require_user


router = APIRouter(
    prefix="/contexts",
    tags=["Advance Context"]
)

store = ContextStore()
prepared = PreparedMessageStore()


class ContextCreate(BaseModel):

    scenario: str
    purpose: str = ""
    scheduled_at: str | None = None


class SlotUpdate(BaseModel):

    slots: dict[str, Any]


class MessageCreate(BaseModel):

    text: str = Field(min_length=1, max_length=1000)
    language: str = "en"


class Confirmation(BaseModel):

    user_confirmed: StrictBool


def require_context(user_id, context_id):

    require_user(user_id)

    context = store.get_context(user_id, context_id)

    if not context:
        raise HTTPException(404, "Context not found")

    return context


@router.get("/{user_id}")
def list_contexts(
    user_id: str,
    status: str | None = None
):

    require_user(user_id)

    return store.list_contexts(user_id, status)


@router.get("/{user_id}/active")
def get_active_context(user_id: str):

    require_user(user_id)

    return store.get_active_context(user_id)


@router.post("/{user_id}", status_code=201)
def create_context(
    user_id: str,
    body: ContextCreate
):

    require_user(user_id)

    try:

        return store.create_context(
            user_id,
            body.scenario,
            body.purpose,
            body.scheduled_at
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/{user_id}/{context_id}")
def get_context(user_id: str, context_id: str):

    return require_context(user_id, context_id)


@router.patch("/{user_id}/{context_id}/slots")
def update_slots(
    user_id: str,
    context_id: str,
    body: SlotUpdate
):

    require_context(user_id, context_id)

    try:

        return store.update_slots(
            user_id,
            context_id,
            body.slots
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/{user_id}/{context_id}/activate")
def activate_context(
    user_id: str,
    context_id: str
):

    require_context(user_id, context_id)

    try:

        return store.activate_context(
            user_id,
            context_id
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/{user_id}/{context_id}/end")
def end_context(
    user_id: str,
    context_id: str
):

    require_context(user_id, context_id)

    try:

        return store.end_context(
            user_id,
            context_id
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.delete("/{user_id}/{context_id}")
def delete_context(
    user_id: str,
    context_id: str
):

    require_context(user_id, context_id)

    return {
        "deleted": store.delete_context(
            user_id,
            context_id
        )
    }


@router.get("/{user_id}/{context_id}/messages")
def list_messages(
    user_id: str,
    context_id: str
):

    require_context(user_id, context_id)

    return prepared.list_messages(
        user_id,
        context_id
    )


@router.post(
    "/{user_id}/{context_id}/messages",
    status_code=201
)
def add_message(
    user_id: str,
    context_id: str,
    body: MessageCreate
):

    require_context(user_id, context_id)

    try:

        return prepared.add_message(
            user_id,
            context_id,
            body.text,
            body.language
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/{user_id}/{context_id}/messages/ready")
def ready_messages(
    user_id: str,
    context_id: str
):

    require_context(user_id, context_id)

    return prepared.get_ready_messages(
        user_id,
        context_id
    )


@router.post(
    "/{user_id}/{context_id}/messages/{message_id}/confirm"
)
def confirm_message(
    user_id: str,
    context_id: str,
    message_id: str,
    body: Confirmation
):

    require_context(user_id, context_id)

    if not body.user_confirmed:
        raise HTTPException(
            400, "User confirmation required"
        )

    try:

        return prepared.confirm_message(
            user_id,
            context_id,
            message_id
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post(
    "/{user_id}/{context_id}/messages/{message_id}/speak"
)
def speak_message(
    user_id: str,
    context_id: str,
    message_id: str,
    body: Confirmation
):

    require_context(user_id, context_id)

    try:

        result = prepared.get_for_speech(
            user_id,
            context_id,
            message_id,
            user_confirmed=body.user_confirmed
        )

        return {
            **result,
            "ready_for_tts": True,
            "audio_generated": False
        }

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.delete(
    "/{user_id}/{context_id}/messages/{message_id}"
)
def delete_message(
    user_id: str,
    context_id: str,
    message_id: str
):

    require_context(user_id, context_id)

    try:

        deleted = prepared.delete_message(
            user_id,
            context_id,
            message_id
        )

        if not deleted:
            raise HTTPException(404, "Message not found")

        return {"deleted": True}

    except ValueError as exc:
        raise HTTPException(400, str(exc))
