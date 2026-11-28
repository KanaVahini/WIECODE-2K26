
import json

from uuid import uuid4

from .db import transaction
from .profile_store import utc_now, ProfileStore
from ..reply.scenario_scripts import ScenarioScripts
from ..policy.policy_gate import PolicyGate


def deserialize_context(row):

    if row is None:
        return None

    context = dict(row)

    for field, default in [
        ("filled_slots", "{}"),
        ("allowed_fact_ids", "[]"),
        ("prepared_messages", "[]")
    ]:

        context[field] = json.loads(
            context[field] or default
        )

    return context


class ContextStore:

    def __init__(self):

        self.profile = ProfileStore()
        self.scripts = ScenarioScripts()
        self.policy = PolicyGate()

    def create_context(
        self,
        user_id,
        scenario,
        purpose="",
        scheduled_at=None
    ):

        if not self.profile.get_user(user_id):
            raise ValueError("Unknown user")

        partner_role = self.scripts.get_partner_role(
            scenario
        )

        if not partner_role:
            raise ValueError("Invalid scenario")

        if self.policy.contains_secret(purpose):
            raise ValueError("Confidential information detected")

        context_id = f"ctx_{uuid4().hex}"

        with transaction() as conn:

            conn.execute(
                """
                INSERT INTO contexts (
                    id, user_id, scenario,
                    partner_role, purpose, status,
                    filled_slots, allowed_fact_ids,
                    prepared_messages, scheduled_at,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    context_id,
                    user_id,
                    scenario,
                    partner_role,
                    purpose,
                    "upcoming",
                    "{}",
                    "[]",
                    "[]",
                    scheduled_at,
                    utc_now(),
                    utc_now()
                )
            )

        return self.get_context(
            user_id,
            context_id
        )

    def get_context(self, user_id, context_id):

        with transaction() as conn:

            row = conn.execute(
                """
                SELECT * FROM contexts
                WHERE user_id = ? AND id = ?
                """,
                (user_id, context_id)
            ).fetchone()

        return deserialize_context(row)

    def list_contexts(self, user_id, status=None):

        query = """
            SELECT * FROM contexts
            WHERE user_id = ?
        """

        params = [user_id]

        if status:
            query += " AND status = ?"
            params.append(status)

        query += " ORDER BY created_at DESC"

        with transaction() as conn:

            rows = conn.execute(
                query,
                params
            ).fetchall()

        return [
            deserialize_context(row)
            for row in rows
        ]

    def get_active_context(self, user_id):

        contexts = self.list_contexts(
            user_id,
            status="active"
        )

        return contexts[0] if contexts else None

    def update_slots(
        self,
        user_id,
        context_id,
        slots
    ):

        context = self.get_context(
            user_id,
            context_id
        )

        if not context:
            raise ValueError("Context not found")

        if context["status"] not in {
            "upcoming", "active"
        }:
            raise ValueError("Context is closed")

        valid_slots = self.scripts.get_slots(
            context["scenario"]
        )

        for slot, value in slots.items():

            if slot not in valid_slots:
                raise ValueError(
                    f"Invalid slot: {slot}"
                )

            if slot in self.policy.rules["blocked_slots"]:
                raise ValueError("Restricted slot")

            if value is not None and not isinstance(
                value, (str, int, float, bool)
            ):
                raise ValueError("Invalid slot value")

            if self.policy.contains_secret(str(value)):
                raise ValueError(
                    "Confidential information detected"
                )

        filled_slots = context["filled_slots"]

        for slot, value in slots.items():

            if value is None:
                filled_slots.pop(slot, None)
            else:
                filled_slots[slot] = value

        with transaction() as conn:

            cursor = conn.execute(
                """
                UPDATE contexts
                SET filled_slots = ?,
                    updated_at = ?
                WHERE user_id = ?
                  AND id = ?
                  AND status IN ('upcoming', 'active')
                """,
                (
                    json.dumps(
                        filled_slots,
                        ensure_ascii=False
                    ),
                    utc_now(),
                    user_id,
                    context_id
                )
            )

            if cursor.rowcount != 1:
                raise ValueError("Context is closed")

        return self.get_context(
            user_id,
            context_id
        )

    def activate_context(
        self,
        user_id,
        context_id
    ):

        with transaction() as conn:

            conn.execute("BEGIN IMMEDIATE")

            row = conn.execute(
                """
                SELECT status FROM contexts
                WHERE user_id = ? AND id = ?
                """,
                (user_id, context_id)
            ).fetchone()

            if row is None:
                raise ValueError("Context not found")

            if row["status"] not in {
                "upcoming", "active"
            }:
                raise ValueError("Context is closed")

            conn.execute(
                """
                UPDATE contexts
                SET status = 'upcoming',
                    activated_at = NULL,
                    updated_at = ?
                WHERE user_id = ?
                  AND status = 'active'
                  AND id != ?
                """,
                (
                    utc_now(),
                    user_id,
                    context_id
                )
            )

            conn.execute(
                """
                UPDATE contexts
                SET status = 'active',
                    activated_at = ?,
                    updated_at = ?
                WHERE user_id = ? AND id = ?
                """,
                (
                    utc_now(),
                    utc_now(),
                    user_id,
                    context_id
                )
            )

        return self.get_context(
            user_id,
            context_id
        )

    def end_context(
        self,
        user_id,
        context_id
    ):

        with transaction() as conn:

            cursor = conn.execute(
                """
                UPDATE contexts
                SET status = 'completed',
                    ended_at = ?,
                    updated_at = ?
                WHERE user_id = ?
                  AND id = ?
                  AND status = 'active'
                """,
                (
                    utc_now(),
                    utc_now(),
                    user_id,
                    context_id
                )
            )

            if cursor.rowcount != 1:
                raise ValueError("Active context not found")

        return self.get_context(
            user_id,
            context_id
        )

    def delete_context(
        self,
        user_id,
        context_id
    ):

        with transaction() as conn:

            cursor = conn.execute(
                """
                DELETE FROM contexts
                WHERE user_id = ? AND id = ?
                """,
                (user_id, context_id)
            )

            return cursor.rowcount > 0
