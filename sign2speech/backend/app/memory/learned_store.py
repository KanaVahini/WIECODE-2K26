
import json

from uuid import uuid4

from .db import transaction
from .profile_store import ProfileStore, utc_now
from ..policy.policy_gate import PolicyGate


class LearnedStore:

    def __init__(self):

        self.profile = ProfileStore()
        self.policy = PolicyGate()

    def create_proposal(
        self,
        user_id,
        slot,
        value,
        evidence_ids,
        confidence=0.5,
        sensitivity="L1"
    ):

        if not self.profile.get_user(user_id):
            raise ValueError("Unknown user")

        if not self.policy.has_consent(
            user_id,
            "learn_from_history"
        ):
            raise ValueError("Learning consent required")

        if sensitivity not in {"L0", "L1", "L2"}:
            raise ValueError("Restricted sensitivity")

        if slot in self.policy.rules["blocked_slots"]:
            raise ValueError("Restricted slot")

        if self.policy.contains_secret(str(value)):
            raise ValueError("Confidential information detected")

        if not 0 <= confidence <= 1:
            raise ValueError("Invalid confidence")

        evidence_ids = sorted(set(evidence_ids))

        minimum = self.policy.rules[
            "learning"
        ]["minimum_observations"]

        if len(evidence_ids) < minimum:
            raise ValueError("Insufficient observations")

        proposal_id = f"learned_{uuid4().hex}"

        with transaction() as conn:

            for evidence_id in evidence_ids:

                row = conn.execute(
                    """
                    SELECT id, slot, source, reply,
                           times_accepted, sensitivity
                    FROM conversation_history
                    WHERE id = ? AND user_id = ?
                    """,
                    (evidence_id, user_id)
                ).fetchone()

                if (
                    row is None
                    or row["source"] != "user"
                    or row["slot"] != slot
                    or row["times_accepted"] < 1
                    or str(value).casefold()
                    not in row["reply"].casefold()
                ):
                    raise ValueError(
                        "Invalid learning evidence"
                    )

                levels = {
                    "L0": 0, "L1": 1,
                    "L2": 2, "L3": 3
                }

                if levels[row["sensitivity"]] > levels[sensitivity]:
                    raise ValueError("Sensitivity downgrade")

            conn.execute(
                """
                INSERT INTO learned_proposals (
                    id, user_id, slot,
                    proposed_value, sensitivity,
                    evidence_ids, confidence,
                    status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    proposal_id,
                    user_id,
                    slot,
                    json.dumps(
                        value,
                        ensure_ascii=False
                    ),
                    sensitivity,
                    json.dumps(evidence_ids),
                    confidence,
                    "pending",
                    utc_now()
                )
            )

        return self.get_proposal(
            user_id,
            proposal_id
        )

    def _deserialize(self, row):

        if row is None:
            return None

        proposal = dict(row)

        proposal["proposed_value"] = json.loads(
            proposal["proposed_value"]
        )

        proposal["evidence_ids"] = json.loads(
            proposal["evidence_ids"] or "[]"
        )

        return proposal

    def get_proposal(
        self,
        user_id,
        proposal_id
    ):

        with transaction() as conn:

            row = conn.execute(
                """
                SELECT * FROM learned_proposals
                WHERE user_id = ? AND id = ?
                """,
                (user_id, proposal_id)
            ).fetchone()

        return self._deserialize(row)

    def list_proposals(
        self,
        user_id,
        status="pending"
    ):

        with transaction() as conn:

            rows = conn.execute(
                """
                SELECT * FROM learned_proposals
                WHERE user_id = ? AND status = ?
                ORDER BY created_at DESC
                """,
                (user_id, status)
            ).fetchall()

        return [
            self._deserialize(row)
            for row in rows
        ]

    def approve(
        self,
        user_id,
        proposal_id,
        allowed_scenarios=None,
        allowed_roles=None,
        user_confirmed=False
    ):

        if user_confirmed is not True:
            raise ValueError("Explicit approval required")

        if not self.policy.has_consent(
            user_id,
            "learn_from_history"
        ):
            raise ValueError("Learning consent required")

        proposal = self.get_proposal(
            user_id,
            proposal_id
        )

        if not proposal:
            raise ValueError("Proposal not found")

        if proposal["status"] != "pending":
            raise ValueError("Proposal already reviewed")

        scenarios = allowed_scenarios or []
        roles = allowed_roles or []

        if proposal["sensitivity"] == "L2":

            allowed = self.policy.rules[
                "sensitive_slot_scenarios"
            ].get(proposal["slot"], [])

            if not scenarios or not set(scenarios).issubset(allowed):
                raise ValueError(
                    "Valid sensitive scenarios required"
                )

        fact_id = f"fact_{proposal_id}"

        with transaction() as conn:

            conn.execute("BEGIN IMMEDIATE")

            current = conn.execute(
                """
                SELECT status FROM learned_proposals
                WHERE user_id = ? AND id = ?
                """,
                (user_id, proposal_id)
            ).fetchone()

            if not current or current["status"] != "pending":
                raise ValueError("Proposal unavailable")

            conn.execute(
                """
                INSERT INTO facts (
                    id, user_id, slot, value,
                    sensitivity, allowed_scenarios,
                    allowed_roles, source,
                    confirmed, confidence,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fact_id,
                    user_id,
                    proposal["slot"],
                    json.dumps(
                        proposal["proposed_value"],
                        ensure_ascii=False
                    ),
                    proposal["sensitivity"],
                    json.dumps(scenarios),
                    json.dumps(roles),
                    "approved_learning",
                    1,
                    1.0,
                    utc_now(),
                    utc_now()
                )
            )

            conn.execute(
                """
                UPDATE learned_proposals
                SET status = 'approved',
                    reviewed_at = ?
                WHERE user_id = ? AND id = ?
                """,
                (
                    utc_now(),
                    user_id,
                    proposal_id
                )
            )

        return {
            "approved": True,
            "fact_id": fact_id
        }

    def reject(self, user_id, proposal_id):

        with transaction() as conn:

            cursor = conn.execute(
                """
                UPDATE learned_proposals
                SET status = 'rejected',
                    reviewed_at = ?
                WHERE user_id = ?
                  AND id = ?
                  AND status = 'pending'
                """,
                (
                    utc_now(),
                    user_id,
                    proposal_id
                )
            )

        return cursor.rowcount > 0
