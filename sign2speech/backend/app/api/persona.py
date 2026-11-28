
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..memory.persona_store import PersonaStore
from ..policy.policy_gate import PolicyGate
from .profile import require_user


router = APIRouter(prefix="/persona", tags=["Persona"])

store = PersonaStore()
policy = PolicyGate()


class PersonaUpdate(BaseModel):

    language: str | None = None
    speaking_style: str | None = None


class StyleSample(BaseModel):

    text: str
    language: str = "en"


@router.get("/{user_id}")
def get_persona(user_id: str):

    require_user(user_id)

    persona = store.get_persona(user_id)

    if not persona:
        raise HTTPException(404, "Persona not found")

    return persona


@router.patch("/{user_id}")
def update_persona(user_id: str, body: PersonaUpdate):

    require_user(user_id)

    if body.language is not None:

        if body.language not in {"en", "hi", "kn", "kn-en"}:
            raise HTTPException(400, "Unsupported language")

    if body.speaking_style:

        if policy.contains_secret(body.speaking_style):
            raise HTTPException(400, "Restricted information")

    store.update_preferences(
        user_id,
        language=body.language,
        speaking_style=body.speaking_style
    )

    return store.get_persona(user_id)


@router.get("/{user_id}/guidance")
def get_style_guidance(user_id: str):

    require_user(user_id)

    return store.get_style_guidance(user_id)


@router.post("/{user_id}/samples")
def add_style_sample(user_id: str, body: StyleSample):

    require_user(user_id)

    if not policy.has_consent(
        user_id, "learn_from_history"
    ):
        raise HTTPException(403, "Learning consent required")

    if body.language not in {"en", "hi", "kn", "kn-en"}:
        raise HTTPException(400, "Unsupported language")

    # Only predefined, non-personal style examples
    # are accepted through this demo endpoint.
    safe_samples = {
        "Please explain again.",
        "Thank you.",
        "Yes, please.",
        "No, thank you.",
        "ದಯವಿಟ್ಟು ಮತ್ತೆ ವಿವರಿಸಿ.",
        "कृपया फिर समझाएँ।"
    }

    if body.text.strip() not in safe_samples:
        raise HTTPException(
            400, "Unsupported style sample"
        )

    store.add_style_sample(
        user_id,
        body.text.strip(),
        body.language,
        sensitivity="L0"
    )

    return {"saved": True}
