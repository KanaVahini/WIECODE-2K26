
import json
from ..memory.context_store import ContextStore

from uuid import uuid4
from functools import lru_cache
from time import perf_counter

from .rewrite import rewrite_standalone
from .classify import classify
from .retrieval import EvidenceRetriever
from .candidates import (
    CandidateGenerator,
    safe_candidate
)
from .grounding import GroundingValidator
from .ranker import ReplyRanker
from .emergency import emergency_script
from .scenario_scripts import ScenarioScripts

from ..policy.policy_gate import PolicyGate

from ..memory.db import transaction
from ..memory.profile_store import (
    ProfileStore,
    utc_now
)


class ReplyEngine:

    def __init__(self):

        self.retriever = EvidenceRetriever()
        self.generator = CandidateGenerator()
        self.grounding = GroundingValidator()
        self.ranker = ReplyRanker()
        self.policy = PolicyGate()
        self.scripts = ScenarioScripts()
        self.profile = ProfileStore()
        self.contexts = ContextStore()

    def prepare_state(self, state):

        state = dict(state)

        user_id = state.get("user_id")

        if not user_id:
            raise ValueError("user_id is required")

        if not self.profile.get_user(user_id):
            raise ValueError("Unknown user")

        state.setdefault("language", "en")
        state.setdefault("turns", [])

        if state["language"] == "kn-en":
            state["language"] = "kn"

        if state["language"] not in {
            "en", "hi", "kn"
        }:
            state["language"] = "en"

        active_context = self.contexts.get_active_context(
            user_id
        )

        if active_context:

            if (
                active_context["scenario"] == state.get("scenario")
                and active_context["partner_role"] == state.get("partner_role")
                and state.get("context_id") in {
                    None, active_context["id"]
                }
            ):

                state["context_id"] = active_context["id"]

            else:

                state["context_id"] = None

        else:

            state["context_id"] = None

        return state

    def fallback(self, kind, state):

        return {
            **safe_candidate(
                kind,
                state["language"]
            ),
            "grounded": True,
            "policy_allowed": True,
            "score": 0.0
        }

    def save_turn(
        self,
        turn_id,
        question,
        rewritten,
        state,
        slot,
        dialogue_act,
        suggestions
    ):

        # Do not persist secret-bearing questions
        # or sensitive prediction payloads.
        if slot in {"secret", "emergency"}:
            return False

        if self.policy.contains_secret(question):
            return False

        if any(
            item.get("sensitivity") != "L0"
            for item in suggestions
        ):
            return False

        if not self.policy.has_consent(
            state["user_id"],
            "store_conversation"
        ):
            return False

        with transaction() as conn:

            conn.execute(
                """
                INSERT INTO turns (
                    id,
                    user_id,
                    session_id,
                    context_id,
                    question,
                    rewritten_question,
                    scenario,
                    partner_role,
                    language,
                    slot,
                    dialogue_act,
                    suggestions,
                    evidence,
                    debug_info,
                    created_at
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?
                )
                """,
                (
                    turn_id,
                    state["user_id"],
                    state.get("session_id"),
                    state.get("context_id"),
                    question,
                    rewritten,
                    state.get("scenario"),
                    state.get("partner_role"),
                    state["language"],
                    slot,
                    dialogue_act,
                    json.dumps(
                        suggestions,
                        ensure_ascii=False
                    ),
                    "[]",
                    "{}",
                    utc_now()
                )
            )

        return True

    def answer(self, utterance, state):

        started = perf_counter()

        state = self.prepare_state(state)

        if isinstance(utterance, dict):
            question = utterance.get("text", "")
        else:
            question = str(utterance)

        question = question.strip()

        if not question:
            raise ValueError("Question cannot be empty")

        rewritten = rewrite_standalone(
            question,
            state["turns"]
        )

        turn_id = str(uuid4())

        act, slot, urgency = classify(
            rewritten,
            state
        )

        rejected = []
        blocked = []

        if urgency == "emergency":

            suggestions = emergency_script(state)

        elif slot == "secret":

            suggestions = [
                self.fallback("secret", state)
            ]

        elif act in {"greeting", "thanks"}:

            suggestions = [
                self.fallback(act, state)
            ]

        else:

            scenario = state.get("scenario")

            expected_role = (
                self.scripts.get_partner_role(
                    scenario
                )
            )

            if (
                not expected_role
                or state.get("partner_role")
                != expected_role
            ):

                suggestions = [
                    self.fallback("clarify", state),
                    self.fallback("unknown", state)
                ]

            else:

                hits = self.retriever.search_similar(
                    rewritten,
                    state,
                    top_k=10
                )

                # Use semantic retrieval as supporting
                # evidence for intent classification.
                if slot == "unknown":

                    act, slot, urgency = classify(
                        rewritten,
                        state,
                        retrieval_hits=hits
                    )

                evidence = self.retriever.retrieve(
                    rewritten,
                    slot,
                    state,
                    retrieval_hits=hits
                )

                candidates = self.generator.generate(
                    slot,
                    evidence,
                    state
                )

                grounded, rejected = (
                    self.grounding.filter_candidates(
                        candidates,
                        evidence
                    )
                )

                allowed, blocked = (
                    self.policy.filter_candidates(
                        grounded,
                        state
                    )
                )

                ranked = self.ranker.rank(
                    rewritten,
                    allowed,
                    evidence,
                    slot,
                    state
                )

                minimum_score = self.policy.rules[
                    "ranking"
                ]["minimum_score"]

                personalized = [
                    item for item in ranked
                    if item["source"] in {
                        "grounded_template",
                        "safe_fixed_template"
                    }
                    and item["score"] >= minimum_score
                ]

                suggestions = personalized[:2]

                suggestions.append(
                    self.fallback("clarify", state)
                )

        if not suggestions:

            suggestions = [
                self.fallback("clarify", state)
            ]

        stored = self.save_turn(
            turn_id,
            question,
            rewritten,
            state,
            slot,
            act,
            suggestions
        )

        # Exclude internal evidence values from
        # the response returned to the frontend.
        public_suggestions = []

        for item in suggestions:

            public_suggestions.append({

                "id": item["id"],
                "text": item["text"],
                "slot": item["slot"],
                "language": item["language"],
                "source": item["source"],
                "sensitivity": item["sensitivity"],
                "score": item.get("score", 0.0),
                "needs_confirm": True
            })

        return {
            "turn_id": turn_id,
            "slot": slot,
            "dialogue_act": act,
            "urgency": urgency,
            "suggestions": public_suggestions,
            "can_sign": True,
            "auto_speak": False,
            "feedback_available": stored,
            "latency_ms": round(
                (perf_counter() - started) * 1000,
                2
            ),
            "debug": {
                "grounding_rejections": len(rejected),
                "policy_rejections": len(blocked)
            }
        }


@lru_cache(maxsize=1)
def get_reply_engine():

    return ReplyEngine()


def answer(utterance, state, stores=None):

    return get_reply_engine().answer(
        utterance,
        state
    )


if __name__ == "__main__":

    engine = get_reply_engine()

    state = {
        "user_id": "usr_demo_001",
        "scenario": "hospital_opd",
        "partner_role": "doctor",
        "language": "en"
    }

    consent_key = "share:hospital_opd:allergy"

    previous = engine.policy.has_consent(
        state["user_id"],
        consent_key
    )

    try:

        # Temporary consent for the synthetic demo.
        engine.policy.set_consent(
            state["user_id"],
            consent_key,
            True
        )

        result = engine.answer(
            "Do you have any drug allergies?",
            state
        )

        print(json.dumps(
            result,
            indent=2,
            ensure_ascii=False
        ))

        assert result["slot"] == "allergy"

        assert any(
            "penicillin" in item["text"].lower()
            for item in result["suggestions"]
        )

        assert result["auto_speak"] is False

        print("\nReply engine smoke test passed.")

    finally:

        engine.policy.set_consent(
            state["user_id"],
            consent_key,
            previous
        )
