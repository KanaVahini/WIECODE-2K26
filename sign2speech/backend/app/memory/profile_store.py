import json
from uuid import uuid4
from datetime import datetime, timezone

from .db import transaction, init_db, BACKEND_DIR


SENSITIVITY_LEVELS = {"L0", "L1", "L2", "L3"}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def parse_datetime(value):
    if not value:
        return None

    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return dt.astimezone(timezone.utc)


def is_fact_valid(fact, at=None):
    """Check whether a fact is currently valid."""

    now = parse_datetime(at) if at else datetime.now(timezone.utc)

    valid_from = parse_datetime(fact.get("valid_from"))
    valid_to = parse_datetime(fact.get("valid_to"))

    if valid_from and now < valid_from:
        return False

    if valid_to and now >= valid_to:
        return False

    return True


def deserialize_fact(row):
    """Convert a SQLite row into a Python dictionary."""

    if row is None:
        return None

    fact = dict(row)

    fact["value"] = json.loads(fact["value"])
    fact["allowed_scenarios"] = json.loads(
        fact["allowed_scenarios"] or "[]"
    )
    fact["allowed_roles"] = json.loads(
        fact["allowed_roles"] or "[]"
    )
    fact["confirmed"] = bool(fact["confirmed"])

    return fact


class ProfileStore:

    def create_user(
        self,
        user_id,
        display_name=None,
        preferred_language="en",
        synthetic=False
    ):
        """Create a user if they do not already exist."""

        with transaction() as conn:
            conn.execute("""
                INSERT INTO users (
                    id,
                    display_name,
                    preferred_language,
                    synthetic,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO NOTHING
            """, (
                user_id,
                display_name,
                preferred_language,
                int(synthetic),
                utc_now(),
                utc_now()
            ))

        return self.get_user(user_id)

    def get_user(self, user_id):
        """Retrieve one user."""

        with transaction() as conn:
            row = conn.execute("""
                SELECT * FROM users
                WHERE id = ?
            """, (user_id,)).fetchone()

        if row is None:
            return None

        user = dict(row)
        user["synthetic"] = bool(user["synthetic"])

        return user

    def add_fact(self, user_id, fact):
        """Store a personal fact without using an LLM."""

        fact_id = fact.get("id") or f"f_{uuid4().hex}"

        slot = fact["slot"]
        value = fact["value"]

        sensitivity = fact.get("sensitivity", "L1")
        confidence = float(fact.get("confidence", 1.0))
        source = fact.get("source", "user")

        if sensitivity not in SENSITIVITY_LEVELS:
            raise ValueError("Invalid sensitivity level")

        if sensitivity == "L3":
            raise ValueError("L3 secrets must not be stored")

        if not 0 <= confidence <= 1:
            raise ValueError("Confidence must be between 0 and 1")

        if source not in {"user", "synthetic", "approved_learning"}:
            raise ValueError("Untrusted fact source")

        if not slot or value is None:
            raise ValueError("Slot and value are required")

        valid_from = fact.get("valid_from")
        valid_to = fact.get("valid_to")

        start = parse_datetime(valid_from)
        end = parse_datetime(valid_to)

        if start and end and start >= end:
            raise ValueError("Invalid validity interval")

        with transaction() as conn:

            user = conn.execute(
                "SELECT synthetic FROM users WHERE id = ?",
                (user_id,)
            ).fetchone()

            if user is None:
                raise ValueError("User does not exist")

            if source == "synthetic" and not user["synthetic"]:
                raise ValueError(
                    "Synthetic facts cannot be assigned to real users"
                )

            conn.execute("""
                INSERT INTO facts (
                    id,
                    user_id,
                    slot,
                    value,
                    sensitivity,
                    allowed_scenarios,
                    allowed_roles,
                    source,
                    confirmed,
                    confidence,
                    valid_from,
                    valid_to,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                fact_id,
                user_id,
                slot,
                json.dumps(value, ensure_ascii=False),
                sensitivity,
                json.dumps(fact.get("allowed_scenarios", [])),
                json.dumps(fact.get("allowed_roles", [])),
                source,
                int(fact.get("confirmed", False)),
                confidence,
                valid_from,
                valid_to,
                utc_now(),
                utc_now()
            ))

        return self.get_fact_by_id(user_id, fact_id)

    def get_fact_by_id(self, user_id, fact_id):
        """Retrieve a fact belonging to the specified user."""

        with transaction() as conn:
            row = conn.execute("""
                SELECT * FROM facts
                WHERE id = ? AND user_id = ?
            """, (fact_id, user_id)).fetchone()

        return deserialize_fact(row)

    def list_facts(
        self,
        user_id,
        confirmed_only=True,
        valid_only=True
    ):
        """Retrieve personal facts for one user."""

        with transaction() as conn:
            rows = conn.execute("""
                SELECT * FROM facts
                WHERE user_id = ?
                ORDER BY slot, updated_at DESC
            """, (user_id,)).fetchall()

        facts = [deserialize_fact(row) for row in rows]

        if confirmed_only:
            facts = [
                fact for fact in facts
                if fact["confirmed"]
            ]

        if valid_only:
            facts = [
                fact for fact in facts
                if is_fact_valid(fact)
            ]

        return facts

    def get_fact(
        self,
        user_id,
        slot,
        scenario=None,
        partner_role=None
    ):
        """
        Retrieve confirmed, valid evidence for a slot.

        This is preliminary evidence filtering.
        Final disclosure requires the policy gate.
        """

        with transaction() as conn:
            rows = conn.execute("""
                SELECT * FROM facts
                WHERE user_id = ?
                  AND slot = ?
                  AND confirmed = 1
                ORDER BY confidence DESC, updated_at DESC
            """, (user_id, slot)).fetchall()

        eligible = []

        for row in rows:

            fact = deserialize_fact(row)

            if not is_fact_valid(fact):
                continue

            sensitivity = fact["sensitivity"]

            if sensitivity == "L3":
                continue

            scenarios = fact["allowed_scenarios"]
            roles = fact["allowed_roles"]

            if scenarios and scenario not in scenarios:
                continue

            if roles and partner_role not in roles:
                continue

            if sensitivity == "L2":

                if not scenario or scenario not in scenarios:
                    continue

            fact["needs_confirm"] = sensitivity == "L2"

            eligible.append(fact)

        if not eligible:
            return None

        # Do not guess if multiple valid facts disagree.
        distinct_values = {
            json.dumps(f["value"], sort_keys=True)
            for f in eligible
        }

        if len(distinct_values) > 1:
            return None

        return eligible[0]

    def update_fact(self, user_id, fact_id, updates):
        """Update a fact through a trusted user-facing operation."""

        existing = self.get_fact_by_id(user_id, fact_id)

        if existing is None:
            raise ValueError("Fact not found")

        allowed_fields = {
            "value",
            "sensitivity",
            "allowed_scenarios",
            "allowed_roles",
            "confirmed",
            "valid_from",
            "valid_to"
        }

        invalid_fields = set(updates) - allowed_fields

        if invalid_fields:
            raise ValueError(
                f"Unsupported update fields: {invalid_fields}"
            )

        if not updates:
            return existing

        merged = {**existing, **updates}

        if merged["sensitivity"] not in {"L0", "L1", "L2"}:
            raise ValueError("Invalid or prohibited sensitivity")

        if merged["value"] is None:
            raise ValueError("Fact value cannot be null")

        start = parse_datetime(merged.get("valid_from"))
        end = parse_datetime(merged.get("valid_to"))

        if start and end and start >= end:
            raise ValueError("Invalid validity interval")

        # Changed values must be confirmed again.
        if (
            "value" in updates
            and updates["value"] != existing["value"]
        ):
            merged["confirmed"] = False

        with transaction() as conn:
            conn.execute("""
                UPDATE facts
                SET value = ?,
                    sensitivity = ?,
                    allowed_scenarios = ?,
                    allowed_roles = ?,
                    confirmed = ?,
                    valid_from = ?,
                    valid_to = ?,
                    updated_at = ?
                WHERE id = ? AND user_id = ?
            """, (
                json.dumps(merged["value"], ensure_ascii=False),
                merged["sensitivity"],
                json.dumps(merged["allowed_scenarios"]),
                json.dumps(merged["allowed_roles"]),
                int(merged["confirmed"]),
                merged["valid_from"],
                merged["valid_to"],
                utc_now(),
                fact_id,
                user_id
            ))

        return self.get_fact_by_id(user_id, fact_id)

    def delete_fact(self, user_id, fact_id):
        """Delete a personal fact from SQLite."""

        with transaction() as conn:
            cursor = conn.execute("""
                DELETE FROM facts
                WHERE id = ? AND user_id = ?
            """, (fact_id, user_id))

            return cursor.rowcount > 0

    def load_demo_profile(self, file_path=None):
        """Import the fictional demo profile."""

        if file_path is None:
            file_path = (
                BACKEND_DIR
                / "data"
                / "seed"
                / "demo_profile.json"
            )

        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        if data.get("synthetic") is not True:
            raise ValueError("Expected a synthetic demo profile")

        user_id = data["user_id"]

        display_name = next(
            (
                fact["value"]
                for fact in data["facts"]
                if fact["slot"] == "name"
            ),
            None
        )

        user = self.create_user(
            user_id=user_id,
            display_name=display_name,
            synthetic=True
        )

        if not user["synthetic"]:
            raise ValueError("Demo user ID conflicts with a real user")

        inserted = 0

        for fact in data["facts"]:

            if self.get_fact_by_id(user_id, fact["id"]):
                continue

            self.add_fact(user_id, fact)
            inserted += 1

        return {
            "user_id": user_id,
            "inserted": inserted,
            "total_facts": len(
                self.list_facts(
                    user_id,
                    confirmed_only=False,
                    valid_only=False
                )
            )
        }


if __name__ == "__main__":

    init_db()

    store = ProfileStore()

    print("\nLoading synthetic demo profile...")

    result = store.load_demo_profile()

    print(json.dumps(result, indent=2))

    user_id = result["user_id"]

    print("\nPersonal facts:")

    for fact in store.list_facts(user_id):
        print(
            f"  {fact['slot']}: "
            f"{fact['value']} "
            f"[{fact['sensitivity']}]"
        )

    print("\n--- TEST 1: Hospital allergy retrieval ---")

    allergy = store.get_fact(
        user_id,
        slot="allergy",
        scenario="hospital_opd",
        partner_role="doctor"
    )

    assert allergy is not None
    assert allergy["value"] == "Penicillin"
    assert allergy["needs_confirm"] is True

    print("Retrieved:", allergy["value"])
    print("Confirmation required:", allergy["needs_confirm"])
    print("PASS")

    print("\n--- TEST 2: Sensitive fact at a shop ---")

    blocked = store.get_fact(
        user_id,
        slot="allergy",
        scenario="shop",
        partner_role="shopkeeper"
    )

    assert blocked is None

    print("Retrieved:", blocked)
    print("PASS")

    print("\n--- TEST 3: Unknown personal fact ---")

    missing = store.get_fact(
        user_id,
        slot="father_name",
        scenario="hospital_opd"
    )

    assert missing is None

    print("Retrieved:", missing)
    print("PASS")

    print("\n--- TEST 4: Cross-user isolation ---")

    other_user_fact = store.get_fact_by_id(
        "another_user",
        "f_allergy"
    )

    assert other_user_fact is None

    print("Retrieved:", other_user_fact)
    print("PASS")

    print("\nAll profile store smoke tests passed!")