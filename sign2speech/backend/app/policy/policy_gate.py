
import re
import yaml

from pathlib import Path

from ..memory.db import transaction


RULES_PATH = Path(__file__).with_name("rules.yaml")


class PolicyGate:

    def __init__(self):

        with open(
            RULES_PATH,
            "r",
            encoding="utf-8"
        ) as file:

            self.rules = yaml.safe_load(file)

    def contains_secret(self, text):

        patterns = [

            r"\b(?:otp|pin|cvv|passcode|password|"
            r"security code)\b\s*"
            r"(?:is|:|=|-)?\s*"
            r"[a-zA-Z0-9@#$!]{3,}",

            r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"
        ]

        return any(
            re.search(
                pattern,
                text,
                flags=re.IGNORECASE
            )
            for pattern in patterns
        )

    def has_consent(self, user_id, consent_key):

        with transaction() as conn:

            row = conn.execute(
                """
                SELECT granted
                FROM consent
                WHERE user_id = ?
                  AND consent_key = ?
                """,
                (user_id, consent_key)
            ).fetchone()

        return bool(row and row["granted"])

    def set_consent(
        self,
        user_id,
        consent_key,
        granted
    ):

        with transaction() as conn:

            conn.execute(
                """
                INSERT INTO consent (
                    user_id,
                    consent_key,
                    granted
                )
                VALUES (?, ?, ?)
                ON CONFLICT(user_id, consent_key)
                DO UPDATE SET
                    granted = excluded.granted,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    user_id,
                    consent_key,
                    int(bool(granted))
                )
            )

    def evaluate(self, candidate, state):

        sensitivity = candidate.get(
            "sensitivity", "L3"
        )

        slot = candidate.get("slot")
        text = candidate.get("text", "")
        source = candidate.get("source")
        scenario = state.get("scenario")
        partner_role = state.get("partner_role")

        if not candidate.get("grounded"):
            return False, "not_grounded"

        if not candidate.get("needs_confirm"):
            return False, "confirmation_required"

        if sensitivity not in {"L0", "L1", "L2"}:
            return False, "restricted_sensitivity"

        if self.contains_secret(text):
            return False, "secret_detected"

        if slot in self.rules["blocked_slots"]:

            if source != "safe_fallback":
                return False, "blocked_slot"

        if sensitivity == "L2":

            expected_role = self.rules[
                "scenario_roles"
            ].get(scenario)

            if not expected_role:
                return False, "unknown_scenario"

            if partner_role != expected_role:
                return False, "partner_role_mismatch"

            allowed = self.rules[
                "sensitive_slot_scenarios"
            ].get(slot, [])

            if scenario not in allowed:

                if not candidate.get("context_match"):
                    return False, "scenario_not_allowed"

            consent_key = (
                f"share:{scenario}:{slot}"
            )

            if not self.has_consent(
                state["user_id"],
                consent_key
            ):
                return False, "consent_required"

        return True, "allowed"

    def filter_candidates(self, candidates, state):

        allowed = []
        blocked = []

        for candidate in candidates:

            valid, reason = self.evaluate(
                candidate,
                state
            )

            if valid:

                allowed.append({
                    **candidate,
                    "policy_allowed": True
                })

            else:

                blocked.append({
                    "candidate_id": candidate.get("id"),
                    "reason": reason
                })

        return allowed, blocked


if __name__ == "__main__":

    gate = PolicyGate()

    assert gate.contains_secret(
        "My OTP is 123456"
    )

    assert gate.contains_secret(
        "My PIN is 4821"
    )

    assert not gate.contains_secret(
        "I am allergic to Penicillin."
    )

    assert not gate.contains_secret(
        "My account ends in 4821."
    )

    print("Policy smoke tests passed.")
