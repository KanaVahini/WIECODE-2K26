
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StrictBool

from ..memory.db import transaction
from ..policy.policy_gate import PolicyGate
from ..reply.scenario_scripts import ScenarioScripts
from .profile import require_user


router = APIRouter(prefix="/consent", tags=["Consent"])

policy = PolicyGate()
scripts = ScenarioScripts()


class ConsentUpdate(BaseModel):

    consent_key: str
    granted: StrictBool


def validate_consent_key(key):

    if key in {
        "store_conversation",
        "learn_from_history"
    }:
        return True

    parts = key.split(":")

    if len(parts) != 3:
        return False

    prefix, scenario, slot = parts

    if prefix != "share":
        return False

    if slot in policy.rules["blocked_slots"]:
        return False

    if not scripts.get_partner_role(scenario):
        return False

    return scripts.is_valid_slot(scenario, slot)


@router.get("/{user_id}")
def list_consent(user_id: str):

    require_user(user_id)

    with transaction() as conn:

        rows = conn.execute(
            """
            SELECT consent_key, granted, updated_at
            FROM consent
            WHERE user_id = ?
            ORDER BY consent_key
            """,
            (user_id,)
        ).fetchall()

    return [
        {
            "consent_key": row["consent_key"],
            "granted": bool(row["granted"]),
            "updated_at": row["updated_at"]
        }
        for row in rows
    ]


@router.put("/{user_id}")
def update_consent(
    user_id: str,
    body: ConsentUpdate
):

    require_user(user_id)

    if not validate_consent_key(body.consent_key):
        raise HTTPException(400, "Invalid consent key")

    policy.set_consent(
        user_id,
        body.consent_key,
        body.granted
    )

    return {
        "consent_key": body.consent_key,
        "granted": policy.has_consent(
            user_id,
            body.consent_key
        )
    }
