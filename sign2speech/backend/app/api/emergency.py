
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..reply.emergency import emergency_script
from .profile import require_user


router = APIRouter(
    prefix="/emergency",
    tags=["Emergency Communication"]
)


class EmergencyRequest(BaseModel):

    user_id: str
    language: str = "en"


@router.post("/suggestions")
def emergency_suggestions(
    body: EmergencyRequest
):

    require_user(body.user_id)

    if body.language not in {
        "en", "hi", "kn", "kn-en"
    }:
        raise HTTPException(
            400, "Unsupported language"
        )

    language = (
        "kn"
        if body.language == "kn-en"
        else body.language
    )

    state = {
        "user_id": body.user_id,
        "language": language
    }

    suggestions = emergency_script(state)

    return {
        "urgency": "emergency",
        "suggestions": suggestions,
        "auto_speak": False,
        "requires_confirmation": True,
        "can_sign": True
    }
