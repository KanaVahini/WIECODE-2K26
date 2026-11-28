
from fastapi import APIRouter, HTTPException

from ..reply.scenario_scripts import ScenarioScripts
from ..memory.context_store import ContextStore
from .profile import require_user


router = APIRouter(
    prefix="/scenarios",
    tags=["Scenarios"]
)

scripts = ScenarioScripts()
contexts = ContextStore()


@router.get("/")
def list_scenarios():

    result = []

    for scenario in scripts.list_scenarios():

        result.append({
            "scenario": scenario,
            "partner_role": scripts.get_partner_role(
                scenario
            ),
            "slots": scripts.get_slots(scenario)
        })

    return result


@router.get("/{scenario}")
def get_scenario(scenario: str):

    script = scripts.get_script(scenario)

    if not script:
        raise HTTPException(404, "Scenario not found")

    return {
        "scenario": scenario,
        "partner_role": scripts.get_partner_role(
            scenario
        ),
        "slots": scripts.get_slots(scenario),
        "script": script
    }


@router.get("/{scenario}/{user_id}/open-slots")
def get_open_slots(
    scenario: str,
    user_id: str
):

    require_user(user_id)

    if not scripts.get_script(scenario):
        raise HTTPException(404, "Scenario not found")

    active = contexts.get_active_context(user_id)

    filled_slots = {}

    if active and active["scenario"] == scenario:

        filled_slots = active["filled_slots"]

    return {
        "scenario": scenario,
        "filled_slots": filled_slots,
        "open_slots": scripts.get_open_slots(
            scenario,
            filled_slots
        ),
        "next_expected_slot": scripts.next_expected_slot(
            scenario,
            filled_slots
        )
    }
