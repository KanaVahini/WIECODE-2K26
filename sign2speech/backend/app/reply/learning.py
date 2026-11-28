
import json

from uuid import uuid4

from .proposal_engine import ProposalEngine
from .scenario_scripts import ScenarioScripts
from ..memory.db import transaction
from ..memory.profile_store import utc_now
from ..memory.persona_store import PersonaStore
from ..memory.history_log import HistoryLog
from ..policy.policy_gate import PolicyGate


VALID_ACTIONS = {
    "accept",
    "edit",
    "ignore",
    "not_relevant"
}
SAFE_LEARNING_PAIRS = {
    ("hello", "hello"),
    ("hi", "hello"),
    ("thank you", "you're welcome"),
    ("thanks", "you're welcome"),
    ("could you repeat that", "please explain again"),
    ("ನಮಸ್ಕಾರ", "ನಮಸ್ಕಾರ"),
    ("नमस्ते", "नमस्ते")
}


def normalize_learning_text(text):

    return " ".join(
        str(text).casefold().strip().split()
    ).rstrip(".!?।")


def safe_to_reuse(question, reply):

    pair = (
        normalize_learning_text(question),
        normalize_learning_text(reply)
    )

    return pair in SAFE_LEARNING_PAIRS


class LearningEngine:

    def __init__(self):

        self.persona = PersonaStore()
        self.history = HistoryLog()
        self.policy = PolicyGate()

    
    def record_observation(
        self,
        user_id,
        session_id,
        scenario,
        slot,
        text,
        user_confirmed=False
    ):

        if user_confirmed is not True:
            raise ValueError("Explicit confirmation required")

        if not session_id or not session_id.strip():
            raise ValueError("Session ID required")

        if not self.policy.has_consent(
            user_id,
            "learn_from_history"
        ):
            raise ValueError("Learning consent required")

        if not self.policy.has_consent(
            user_id,
            "store_conversation"
        ):
            raise ValueError("Storage consent required")

        if self.policy.contains_secret(text):
            raise ValueError("Confidential information detected")

        scripts = ScenarioScripts()

        if not scripts.is_valid_slot(scenario, slot):
            raise ValueError("Invalid scenario slot")

        engine = ProposalEngine()

        value = engine.extract_value(slot, text)

        if value is None:
            raise ValueError(
                "Unsupported learning observation"
            )

        record_id = f"observation_{uuid4().hex}"

        self.history.add_record({

            "id": record_id,
            "user_id": user_id,
            "session_id": session_id,
            "scenario": scenario,
            "partner_role": scripts.get_partner_role(
                scenario
            ),
            "language": "en",
            "question": "User-confirmed personal preference",
            "reply": text,
            "slot": slot,
            "dialogue_act": "inform",
            "sensitivity": "L1",
            "source": "user",
            "times_accepted": 1,
            "eligible_for_retrieval": False,
            "metadata": {
                "user_verified_observation": True,
                "extracted_value": value
            }
        })

        proposals = engine.generate_proposals(user_id)

        return {
            "recorded": True,
            "record_id": record_id,
            "slot": slot,
            "proposals_generated": len(proposals),
            "proposals": proposals
        }


    def record_feedback(
        self,
        user_id,
        turn_id,
        suggestion_id,
        action,
        edited_text=None
    ):

        if action not in VALID_ACTIONS:
            raise ValueError("Invalid feedback action")

        with transaction() as conn:

            turn = conn.execute(
                """
                SELECT *
                FROM turns
                WHERE id = ?
                  AND user_id = ?
                """,
                (turn_id, user_id)
            ).fetchone()

            if turn is None:
                raise ValueError("Turn not found")

            turn = dict(turn)

            suggestions = json.loads(
                turn["suggestions"] or "[]"
            )

            suggestion = next(
                (
                    item for item in suggestions
                    if item["id"] == suggestion_id
                ),
                None
            )

            if suggestion is None:
                raise ValueError("Suggestion not found")

            existing = conn.execute(
                """
                SELECT id
                FROM choices
                WHERE user_id = ?
                  AND turn_id = ?
                """,
                (user_id, turn_id)
            ).fetchone()

            if existing:

                return {
                    "recorded": False,
                    "reason": "feedback_already_recorded"
                }

            original_text = suggestion["text"]

            if action == "accept":

                final_text = original_text

            elif action == "edit":

                final_text = (
                    edited_text or ""
                ).strip()

                if not final_text:
                    raise ValueError("Edited text required")

            else:

                final_text = None

            if final_text and self.policy.contains_secret(
                final_text
            ):

                return {
                    "recorded": False,
                    "reason": "secret_detected"
                }

            choice_id = str(uuid4())

            # Do not persist unreviewed edited text.
            stored_final = (
                final_text
                if action == "accept"
                and suggestion.get("sensitivity") == "L0"
                else None
            )

            conn.execute(
                """
                INSERT INTO choices (
                    id,
                    user_id,
                    turn_id,
                    suggestion_id,
                    action,
                    original_text,
                    final_text,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    choice_id,
                    user_id,
                    turn_id,
                    suggestion_id,
                    action,
                    original_text
                    if suggestion.get("sensitivity") == "L0"
                    else None,
                    stored_final,
                    utc_now()
                )
            )

        learned = False
        reusable = (
            action == "accept"
            and final_text is not None
            and suggestion.get("sensitivity") == "L0"
            and not turn.get("context_id")
            and safe_to_reuse(
                turn["question"],
                final_text
            )
        )

        if (
            action == "accept"
            and suggestion.get("sensitivity") == "L0"
            and suggestion.get("grounded")
            and suggestion.get("policy_allowed")
            and (
                suggestion.get("source") == "grounded_template"
                or reusable
            )
            and self.policy.has_consent(
                user_id,
                "learn_from_history"
            )
        ):

            self.history.add_record({

                "id": f"history_{choice_id}",
                "user_id": user_id,
                "session_id": turn.get("session_id"),
                "context_id": turn.get("context_id"),
                "scenario": turn.get("scenario"),
                "partner_role": turn.get("partner_role"),
                "language": turn.get("language", "en"),
                "question": turn["question"],
                "reply": final_text,
                "slot": suggestion.get("slot"),
                "dialogue_act": turn.get("dialogue_act"),
                "evidence_ids": suggestion.get(
                    "evidence_ids", []
                ),
                "sensitivity": "L0",
                "source": "user",
                "weight": 1.0,
                "times_accepted": 1,
                "eligible_for_retrieval": reusable
                
            })

            self.persona.record_feedback(
                user_id,
                action,
                final_text,
                turn.get("language", "en")
            )

            learned = True

        return {
            "recorded": True,
            "choice_id": choice_id,
            "action": action,
            "learned": learned,
            "requires_review": action == "edit",
            "eligible_for_retrieval": learned and reusable
        }


if __name__ == "__main__":

    engine = LearningEngine()

    assert "accept" in VALID_ACTIONS
    assert "edit" in VALID_ACTIONS
    assert "ignore" in VALID_ACTIONS

    print("Learning engine initialized successfully.")
