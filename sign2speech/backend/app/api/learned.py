from ..reply.learning import LearningEngine
from ..reply.proposal_engine import ProposalEngine

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool

from ..memory.learned_store import LearnedStore
from ..policy.policy_gate import PolicyGate
from ..reply.scenario_scripts import ScenarioScripts
from .profile import require_user


router = APIRouter(
    prefix="/learned",
    tags=["Historical Learning"]
)

store = LearnedStore()
policy = PolicyGate()
scripts = ScenarioScripts()


class ApprovalRequest(BaseModel):

    user_confirmed: StrictBool

    allowed_scenarios: list[str] = Field(
        default_factory=list
    )

    allowed_roles: list[str] = Field(
        default_factory=list
    )


@router.get("/{user_id}")
def list_proposals(
    user_id: str,
    status: str = "pending"
):

    require_user(user_id)

    if status not in {
        "pending", "approved", "rejected"
    }:
        raise HTTPException(400, "Invalid status")

    return store.list_proposals(
        user_id,
        status
    )


@router.get("/{user_id}/{proposal_id}")
def get_proposal(
    user_id: str,
    proposal_id: str
):

    require_user(user_id)

    proposal = store.get_proposal(
        user_id,
        proposal_id
    )

    if not proposal:
        raise HTTPException(
            404, "Proposal not found"
        )

    return proposal


@router.post("/{user_id}/{proposal_id}/approve")
def approve_proposal(
    user_id: str,
    proposal_id: str,
    body: ApprovalRequest
):

    require_user(user_id)

    proposal = store.get_proposal(
        user_id,
        proposal_id
    )

    if not proposal:
        raise HTTPException(
            404, "Proposal not found"
        )

    if not body.user_confirmed:
        raise HTTPException(
            400, "Explicit approval required"
        )

    if not policy.has_consent(
        user_id,
        "learn_from_history"
    ):
        raise HTTPException(
            403, "Learning consent required"
        )

    for scenario in body.allowed_scenarios:

        if not scripts.get_script(scenario):
            raise HTTPException(
                400, "Invalid scenario"
            )

    valid_roles = {
        scripts.get_partner_role(scenario)
        for scenario in scripts.list_scenarios()
    }

    if not set(body.allowed_roles).issubset(
        valid_roles
    ):
        raise HTTPException(
            400, "Invalid partner role"
        )

    sensitive_slots = policy.rules[
        "sensitive_slot_scenarios"
    ]

    if (
        proposal["slot"] in sensitive_slots
        and proposal["sensitivity"] != "L2"
    ):
        raise HTTPException(
            400, "Invalid proposal sensitivity"
        )

    try:

        return store.approve(
            user_id=user_id,
            proposal_id=proposal_id,
            allowed_scenarios=body.allowed_scenarios,
            allowed_roles=body.allowed_roles,
            user_confirmed=body.user_confirmed
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/{user_id}/{proposal_id}/reject")
def reject_proposal(
    user_id: str,
    proposal_id: str
):

    require_user(user_id)

    rejected = store.reject(
        user_id,
        proposal_id
    )

    if not rejected:
        raise HTTPException(
            400, "Pending proposal not found"
        )

    return {"rejected": True}

class ObservationRequest(BaseModel):

    session_id: str = Field(min_length=1)
    scenario: str
    slot: str
    text: str = Field(min_length=1, max_length=500)
    user_confirmed: StrictBool


@router.post("/{user_id}/observe")
def record_observation(
    user_id: str,
    body: ObservationRequest
):

    require_user(user_id)

    try:

        return LearningEngine().record_observation(
            user_id=user_id,
            session_id=body.session_id,
            scenario=body.scenario,
            slot=body.slot,
            text=body.text,
            user_confirmed=body.user_confirmed
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/{user_id}/generate")
def generate_proposals(user_id: str):

    require_user(user_id)

    try:

        proposals = ProposalEngine().generate_proposals(
            user_id
        )

        return {
            "generated": len(proposals),
            "proposals": proposals
        }

    except ValueError as exc:
        raise HTTPException(400, str(exc))
