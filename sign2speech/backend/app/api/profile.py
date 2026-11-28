
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..memory.profile_store import ProfileStore
from ..policy.policy_gate import PolicyGate


router = APIRouter(prefix="/profile", tags=["Profile"])

store = ProfileStore()
policy = PolicyGate()


class FactCreate(BaseModel):

    slot: str
    value: Any
    sensitivity: str = "L1"
    allowed_scenarios: list[str] = Field(default_factory=list)
    allowed_roles: list[str] = Field(default_factory=list)
    confirmed: bool = False
    valid_from: str | None = None
    valid_to: str | None = None


class FactUpdate(BaseModel):

    value: Any = None
    sensitivity: str | None = None
    allowed_scenarios: list[str] | None = None
    allowed_roles: list[str] | None = None
    confirmed: bool | None = None
    valid_from: str | None = None
    valid_to: str | None = None


def require_user(user_id):

    user = store.get_user(user_id)

    if not user:
        raise HTTPException(404, "User not found")

    return user


def validate_fact(slot, value, sensitivity, scenarios):

    if slot in policy.rules["blocked_slots"]:
        raise HTTPException(400, "Restricted slot")

    if sensitivity not in {"L0", "L1", "L2"}:
        raise HTTPException(400, "Invalid sensitivity")

    if policy.contains_secret(str(value)):
        raise HTTPException(400, "Restricted information")

    sensitive_slots = policy.rules[
        "sensitive_slot_scenarios"
    ]

    if slot in sensitive_slots:

        if sensitivity != "L2":
            raise HTTPException(
                400, "Sensitive slot requires L2"
            )

        if not scenarios or not set(scenarios).issubset(
            sensitive_slots[slot]
        ):
            raise HTTPException(
                400, "Invalid sensitive scenario scope"
            )


@router.get("/{user_id}")
def get_profile(user_id: str):

    return {
        "user": require_user(user_id),
        "facts": store.list_facts(
            user_id,
            confirmed_only=False,
            valid_only=False
        )
    }


@router.post("/{user_id}/facts", status_code=201)
def create_fact(user_id: str, body: FactCreate):

    require_user(user_id)

    data = body.model_dump()

    validate_fact(
        data["slot"],
        data["value"],
        data["sensitivity"],
        data["allowed_scenarios"]
    )

    data["source"] = "user"

    try:
        return store.add_fact(user_id, data)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.patch("/{user_id}/facts/{fact_id}")
def update_fact(
    user_id: str,
    fact_id: str,
    body: FactUpdate
):

    require_user(user_id)

    existing = store.get_fact_by_id(user_id, fact_id)

    if not existing:
        raise HTTPException(404, "Fact not found")

    updates = body.model_dump(exclude_unset=True)

    merged = {**existing, **updates}

    validate_fact(
        merged["slot"],
        merged["value"],
        merged["sensitivity"],
        merged["allowed_scenarios"]
    )

    try:
        return store.update_fact(
            user_id, fact_id, updates
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.delete("/{user_id}/facts/{fact_id}")
def delete_fact(user_id: str, fact_id: str):

    require_user(user_id)

    if not store.get_fact_by_id(user_id, fact_id):
        raise HTTPException(404, "Fact not found")

    store.delete_fact(user_id, fact_id)

    return {"deleted": True}
