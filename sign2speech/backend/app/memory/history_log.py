import json
from uuid import uuid4

from .db import transaction, init_db, BACKEND_DIR
from .profile_store import (
    utc_now,
    is_fact_valid,
    deserialize_fact
)


def deserialize_history(row):

    record = dict(row)

    record["evidence_ids"] = json.loads(
        record["evidence_ids"] or "[]"
    )

    record["metadata"] = json.loads(
        record["metadata"] or "{}"
    )

    return record


class HistoryLog:

    def add_record(self, record):

        record_id = record.get("id") or uuid4().hex

        sensitivity = record.get("sensitivity", "L0")

        if sensitivity not in {"L0", "L1", "L2"}:
            raise ValueError("Prohibited sensitivity")

        source = record.get("source", "user")

        if source not in {"user", "synthetic"}:
            raise ValueError("Invalid history source")

        metadata = dict(record.get("metadata", {}))

        metadata["eligible_for_retrieval"] = record.get(
            "eligible_for_retrieval", False
        )

        with transaction() as conn:

            user = conn.execute("""
                SELECT synthetic FROM users
                WHERE id = ?
            """, (record["user_id"],)).fetchone()

            if not user:
                raise ValueError("Unknown user")

            if source == "synthetic" and not user["synthetic"]:
                raise ValueError("Synthetic user required")

            context_id = record.get("context_id")

            if context_id:

                context = conn.execute("""
                    SELECT id FROM contexts
                    WHERE id = ? AND user_id = ?
                """, (
                    context_id,
                    record["user_id"]
                )).fetchone()

                if context is None:
                    raise ValueError("Invalid context")

            evidence_ids = record.get("evidence_ids", [])

            for fact_id in evidence_ids:

                fact = conn.execute("""
                    SELECT id FROM facts
                    WHERE id = ? AND user_id = ?
                """, (
                    fact_id,
                    record["user_id"]
                )).fetchone()

                if fact is None:
                    raise ValueError("Invalid history evidence")

            cursor = conn.execute("""
                INSERT INTO conversation_history (
                    id,
                    user_id,
                    session_id,
                    context_id,
                    scenario,
                    partner_role,
                    language,
                    question,
                    reply,
                    slot,
                    dialogue_act,
                    evidence_ids,
                    sensitivity,
                    source,
                    weight,
                    times_accepted,
                    times_edited,
                    valid_from,
                    valid_to,
                    metadata,
                    created_at,
                    updated_at
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                ON CONFLICT(id) DO NOTHING
            """, (
                record_id,
                record["user_id"],
                record.get("session_id"),
                context_id,
                record.get("scenario"),
                record.get("partner_role"),
                record.get("language", "en"),
                record["question"],
                record["reply"],
                record.get("slot"),
                record.get("dialogue_act"),
                json.dumps(evidence_ids),
                sensitivity,
                source,
                0.2 if source == "synthetic" else max(
                    0.0, min(2.0, float(record.get("weight", 1.0)))
                ),
                0 if source == "synthetic" else max(
                    0, int(record.get("times_accepted", 0))
                ),
                0 if source == "synthetic" else max(
                    0, int(record.get("times_edited", 0))
                ),
                record.get("valid_from"),
                record.get("valid_to"),
                json.dumps(metadata, ensure_ascii=False),
                record.get("created_at", utc_now()),
                utc_now()
            ))

            return cursor.rowcount > 0

    def load_seed_history(self, file_path=None):

        file_path = file_path or (
            BACKEND_DIR
            / "data"
            / "seed"
            / "synthetic_history.json"
        )

        with open(file_path, encoding="utf-8") as file:
            records = json.load(file)

        inserted = 0

        for record in records:

            if self.add_record(record):
                inserted += 1

        return {
            "inserted": inserted,
            "dataset_size": len(records)
        }

    def get_record(self, user_id, record_id):

        with transaction() as conn:

            row = conn.execute("""
                SELECT * FROM conversation_history
                WHERE id = ? AND user_id = ?
            """, (record_id, user_id)).fetchone()

        return deserialize_history(row) if row else None

    def list_history(
        self,
        user_id,
        scenario=None,
        limit=100,
        offset=0
    ):

        limit = max(1, min(int(limit), 10000))
        offset = max(0, int(offset))

        query = """
            SELECT * FROM conversation_history
            WHERE user_id = ?
        """

        params = [user_id]

        if scenario:
            query += " AND scenario = ?"
            params.append(scenario)

        query += """
            ORDER BY created_at DESC, id
            LIMIT ? OFFSET ?
        """

        params.extend([limit, offset])

        with transaction() as conn:

            rows = conn.execute(
                query, params
            ).fetchall()

        return [
            deserialize_history(row)
            for row in rows
        ]

    def retrieval_records(
        self,
        user_id,
        scenario,
        partner_role=None,
        context_id=None
    ):

        records = self.list_history(
            user_id,
            scenario=scenario,
            limit=10000
        )

        eligible = []

        with transaction() as conn:

            for record in records:

                if record["source"] != "user":
                    continue

                if record["sensitivity"] != "L0":
                    continue

                if record["times_accepted"] < 1:
                    continue

                if record["context_id"]:
                    continue

                if not record["metadata"].get(
                    "eligible_for_retrieval", False
                ):
                    continue

                if record["sensitivity"] == "L3":
                    continue

                if not is_fact_valid(record):
                    continue

                if (
                    record["partner_role"]
                    and record["partner_role"] != partner_role
                ):
                    continue

                if record["context_id"]:

                    if record["context_id"] != context_id:
                        continue

                    context = conn.execute("""
                        SELECT status FROM contexts
                        WHERE id = ? AND user_id = ?
                    """, (
                        context_id,
                        user_id
                    )).fetchone()

                    if not context or context["status"] != "active":
                        continue

                valid_evidence = True

                for fact_id in record["evidence_ids"]:

                    row = conn.execute("""
                        SELECT * FROM facts
                        WHERE id = ? AND user_id = ?
                    """, (fact_id, user_id)).fetchone()

                    if not row:
                        valid_evidence = False
                        break

                    fact = deserialize_fact(row)

                    if (
                        not fact["confirmed"]
                        or not is_fact_valid(fact)
                        or fact["sensitivity"] == "L3"
                    ):
                        valid_evidence = False
                        break

                    scenarios = fact["allowed_scenarios"]
                    roles = fact["allowed_roles"]

                    if scenarios and scenario not in scenarios:
                        valid_evidence = False
                        break

                    if roles and partner_role not in roles:
                        valid_evidence = False
                        break

                    if (
                        fact["sensitivity"] == "L2"
                        and scenario not in scenarios
                    ):
                        valid_evidence = False
                        break

                if not valid_evidence:
                    continue

                # History is a retrieval hint, not an
                # authoritative source of personal facts.
                eligible.append(record)

        return eligible

    def update_feedback(
        self,
        user_id,
        record_id,
        action
    ):

        columns = {
            "accept": "times_accepted",
            "edit": "times_edited",
            "ignore": "times_ignored",
            "not_relevant": "times_not_relevant"
        }

        adjustments = {
            "accept": 0.15,
            "edit": 0.05,
            "ignore": -0.05,
            "not_relevant": -0.20
        }

        if action not in columns:
            raise ValueError("Invalid feedback action")

        column = columns[action]

        with transaction() as conn:

            conn.execute(f"""
                UPDATE conversation_history
                SET {column} = {column} + 1,
                    weight = MAX(
                        0.0, MIN(2.0, weight + ?)
                    ),
                    updated_at = ?
                WHERE id = ?
                  AND user_id = ?
                  AND source = 'user'
            """, (
                adjustments[action],
                utc_now(),
                record_id,
                user_id
            ))

        return self.get_record(user_id, record_id)

    def log_signed(
        self,
        user_id,
        text,
        scenario=None,
        language="en",
        session_id=None,
        context_id=None
    ):

        record_id = f"signed_{uuid4().hex}"

        self.add_record({
            "id": record_id,
            "user_id": user_id,
            "question": "",
            "reply": text,
            "scenario": scenario,
            "language": language,
            "session_id": session_id,
            "context_id": context_id,
            "dialogue_act": "signed",
            "source": "user",
            "sensitivity": "L2",
            "eligible_for_retrieval": False,
            "metadata": {
                "input_method": "sign"
            }
        })

        return record_id

    def stats(self, user_id):

        with transaction() as conn:

            row = conn.execute("""
                SELECT
                    COUNT(*) AS total,
                    COALESCE(SUM(
                        CASE WHEN source = 'synthetic'
                        THEN 1 ELSE 0 END
                    ), 0) AS synthetic_records,
                    COALESCE(SUM(
                        CASE WHEN source = 'user'
                        THEN 1 ELSE 0 END
                    ), 0) AS user_records,
                    COALESCE(SUM(times_accepted), 0)
                        AS accepted,
                    COALESCE(SUM(times_edited), 0)
                        AS edited
                FROM conversation_history
                WHERE user_id = ?
            """, (user_id,)).fetchone()

        return dict(row)

    def delete_record(self, user_id, record_id):

        with transaction() as conn:

            cursor = conn.execute("""
                DELETE FROM conversation_history
                WHERE id = ? AND user_id = ?
            """, (record_id, user_id))

            return cursor.rowcount > 0


if __name__ == "__main__":

    init_db()

    history = HistoryLog()

    print(json.dumps(
        history.stats("usr_demo_001"),
        indent=2
    ))

    assert history.list_history("unknown_user") == []

    print("\nHistory store initialized successfully!")