
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..reply.answer import get_reply_engine
from ..reply.learning import LearningEngine
from ..reply.scenario_scripts import ScenarioScripts
from .profile import require_user


router = APIRouter(
    prefix="/replies",
    tags=["Reply Prediction"]
)

scripts = ScenarioScripts()


class PredictionRequest(BaseModel):

    user_id: str
    question: str = Field(min_length=1, max_length=2000)
    scenario: str
    partner_role: str | None = None
    language: str = "en"
    session_id: str | None = None
    context_id: str | None = None
    turns: list[dict] = Field(default_factory=list)


class FeedbackRequest(BaseModel):

    user_id: str
    turn_id: str
    suggestion_id: str
    action: str
    edited_text: str | None = None


@router.post("/predict")
def predict_reply(body: PredictionRequest):

    require_user(body.user_id)

    expected_role = scripts.get_partner_role(
        body.scenario
    )

    if not expected_role:
        raise HTTPException(400, "Invalid scenario")

    if body.partner_role not in {
        None, expected_role
    }:
        raise HTTPException(400, "Invalid partner role")

    if body.language not in {
        "en", "hi", "kn", "kn-en"
    }:
        raise HTTPException(400, "Unsupported language")

    state = {
        "user_id": body.user_id,
        "scenario": body.scenario,
        "partner_role": expected_role,
        "language": body.language,
        "session_id": body.session_id,
        "context_id": body.context_id,
        "turns": body.turns
    }

    try:

        engine = get_reply_engine()

        result = engine.answer(
            body.question,
            state
        )

        return result

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/feedback")
def submit_feedback(body: FeedbackRequest):

    require_user(body.user_id)

    if body.action not in {
        "accept",
        "edit",
        "ignore",
        "not_relevant"
    }:
        raise HTTPException(400, "Invalid action")

    if body.action == "edit":

        if not body.edited_text or not body.edited_text.strip():
            raise HTTPException(
                400, "Edited text required"
            )

    try:

        learning = LearningEngine()

        return learning.record_feedback(
            user_id=body.user_id,
            turn_id=body.turn_id,
            suggestion_id=body.suggestion_id,
            action=body.action,
            edited_text=body.edited_text
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc))
