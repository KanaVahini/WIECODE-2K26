
from collections import defaultdict

from ..memory.history_log import HistoryLog
from ..memory.learned_store import LearnedStore
from ..memory.profile_store import ProfileStore, is_fact_valid
from ..policy.policy_gate import PolicyGate


LEARNABLE_VALUES = {
    "food_preference": {
        "vegetarian": {
            "i am vegetarian",
            "i am a vegetarian",
            "i prefer vegetarian food"
        },
        "vegan": {
            "i am vegan",
            "i prefer vegan food"
        },
        "non-vegetarian": {
            "i am non-vegetarian",
            "i prefer non-vegetarian food"
        }
    }
}


def normalize_text(text):

    return " ".join(
        str(text).casefold().strip().split()
    ).rstrip(".!?।")


class ProposalEngine:

    def __init__(self):

        self.history = HistoryLog()
        self.learned = LearnedStore()
        self.profile = ProfileStore()
        self.policy = PolicyGate()

    def extract_value(self, slot, text):

        normalized = normalize_text(text)

        for value, patterns in LEARNABLE_VALUES.get(
            slot, {}
        ).items():

            if normalized in patterns:
                return value

        return None

    def generate_proposals(self, user_id):

        if not self.profile.get_user(user_id):
            raise ValueError("Unknown user")

        if not self.policy.has_consent(
            user_id,
            "learn_from_history"
        ):
            return []

        minimum = self.policy.rules[
            "learning"
        ]["minimum_observations"]

        records = self.history.list_history(
            user_id,
            limit=10000
        )

        observations = defaultdict(dict)

        for record in records:

            if record["source"] != "user":
                continue

            if record["times_accepted"] < 1:
                continue

            if record["sensitivity"] not in {"L0", "L1"}:
                continue

            if record.get("context_id"):
                continue

            if not is_fact_valid(record):
                continue

            if not record["metadata"].get(
                "user_verified_observation"
            ):
                continue

            session_id = record.get("session_id")

            if not session_id:
                continue

            slot = record.get("slot")

            if slot in self.policy.rules["blocked_slots"]:
                continue

            value = self.extract_value(
                slot,
                record["reply"]
            )

            if value is None:
                continue

            observations[(slot, value)][session_id] = (
                record["id"]
            )

        existing_facts = self.profile.list_facts(
            user_id,
            confirmed_only=True,
            valid_only=True
        )

        existing_proposals = []

        for status in (
            "pending", "approved", "rejected"
        ):

            existing_proposals.extend(
                self.learned.list_proposals(
                    user_id,
                    status
                )
            )

        generated = []

        for (slot, value), sessions in observations.items():

            if len(sessions) < minimum:
                continue

            conflicting = any(
                other_slot == slot
                and other_value != value
                for other_slot, other_value in observations
            )

            if conflicting:
                continue

            if any(
                fact["slot"] == slot
                for fact in existing_facts
            ):
                continue

            if any(
                proposal["slot"] == slot
                and proposal["proposed_value"] == value
                for proposal in existing_proposals
            ):
                continue

            confidence = min(
                0.95,
                0.60 + 0.05 * len(sessions)
            )

            proposal = self.learned.create_proposal(
                user_id=user_id,
                slot=slot,
                value=value,
                evidence_ids=list(sessions.values()),
                confidence=confidence,
                sensitivity="L1"
            )

            generated.append(proposal)

        return generated
