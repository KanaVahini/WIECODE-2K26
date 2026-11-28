import sys
import json
import argparse
from pathlib import Path

import yaml


ROOT_DIR = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT_DIR))


from backend.app.memory.db import (
    init_db,
    transaction,
    database_stats,
    BACKEND_DIR
)

from backend.app.memory.profile_store import (
    ProfileStore,
    utc_now
)

from backend.app.memory.knowledge_graph import (
    KnowledgeGraph
)

from backend.app.memory.persona_store import (
    PersonaStore
)

from backend.app.memory.history_log import (
    HistoryLog
)


SEED_DIR = BACKEND_DIR / "data" / "seed"


def read_json(path):

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def seed_phrase_packs():

    inserted = 0

    files = sorted(
        (SEED_DIR / "phrase_packs").glob("*.json")
    )

    if not files:
        raise FileNotFoundError("Phrase packs missing")

    with transaction() as conn:

        for path in files:

            records = read_json(path)

            for record in records:

                cursor = conn.execute("""
                    INSERT INTO phrase_packs (
                        id,
                        scenario,
                        partner_role,
                        language,
                        question,
                        reply_template,
                        slot,
                        dialogue_act,
                        required_facts,
                        required_context_slots,
                        sensitivity,
                        needs_confirm,
                        intent_group,
                        source
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?
                    )
                    ON CONFLICT(id) DO NOTHING
                """, (
                    record["id"],
                    record["scenario"],
                    record.get("partner_role"),
                    record["language"],
                    record["question"],
                    record["reply_template"],
                    record.get("slot"),
                    record.get("dialogue_act"),
                    json.dumps(
                        record.get("required_facts", [])
                    ),
                    json.dumps(
                        record.get(
                            "required_context_slots", []
                        )
                    ),
                    record.get("sensitivity", "L0"),
                    int(
                        record.get("needs_confirm", True)
                    ),
                    record.get("intent_group"),
                    record.get("source", "pack")
                ))

                inserted += cursor.rowcount

    return inserted


def seed_contexts():

    records = read_json(
        SEED_DIR / "advance_contexts.json"
    )

    inserted = 0

    with transaction() as conn:

        for record in records:

            user = conn.execute("""
                SELECT synthetic FROM users
                WHERE id = ?
            """, (record["user_id"],)).fetchone()

            if not user or not user["synthetic"]:
                raise ValueError("Synthetic user required")

            cursor = conn.execute("""
                INSERT INTO contexts (
                    id,
                    user_id,
                    scenario,
                    partner_role,
                    purpose,
                    status,
                    filled_slots,
                    allowed_fact_ids,
                    prepared_messages,
                    scheduled_at,
                    created_at,
                    updated_at
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                ON CONFLICT(id) DO NOTHING
            """, (
                record["id"],
                record["user_id"],
                record["scenario"],
                record.get("partner_role"),
                record.get("purpose"),
                record.get("status", "upcoming"),
                json.dumps(
                    record.get("filled_slots", {}),
                    ensure_ascii=False
                ),
                json.dumps(
                    record.get("allowed_fact_ids", [])
                ),
                json.dumps(
                    record.get("prepared_messages", []),
                    ensure_ascii=False
                ),
                record.get("scheduled_at"),
                utc_now(),
                utc_now()
            ))

            inserted += cursor.rowcount

    return inserted


def seed_scenario_scripts():

    path = SEED_DIR / "scenario_scripts.yaml"

    with open(path, encoding="utf-8") as file:
        scripts = yaml.safe_load(file)

    inserted = 0

    with transaction() as conn:

        for scenario, script in scripts.items():

            cursor = conn.execute("""
                INSERT INTO scenario_scripts (
                    scenario,
                    script,
                    updated_at
                )
                VALUES (?, ?, ?)
                ON CONFLICT(scenario) DO NOTHING
            """, (
                scenario,
                json.dumps(
                    script,
                    ensure_ascii=False
                ),
                utc_now()
            ))

            inserted += cursor.rowcount

    return inserted


def seed_all(skip_vectors=False):

    print("\nInitializing SQLite database...")

    init_db()

    print("\n[1/7] Loading demo profile...")

    profile = ProfileStore()

    profile_result = profile.load_demo_profile()

    user_id = profile_result["user_id"]

    print(profile_result)

    print("\n[2/7] Loading knowledge graph...")

    graph = KnowledgeGraph()

    print(graph.load_seed_graph(user_id))

    print("\n[3/7] Loading persona...")

    persona = PersonaStore().load_seed_persona()

    print("Persona:", persona["speaking_style"])

    print("\n[4/7] Loading advance contexts...")

    print("Inserted:", seed_contexts())

    print("\n[5/7] Loading phrase packs...")

    print("Inserted:", seed_phrase_packs())

    print("\n[6/7] Loading scenario scripts and history...")

    print("Scenario scripts:", seed_scenario_scripts())

    history = HistoryLog()

    print(history.load_seed_history())

    print("\n[7/7] Building vector index...")

    if skip_vectors:

        print("Vector indexing skipped.")

    else:

        from backend.app.memory.vector_store import (
            VectorStore
        )

        store = VectorStore()

        print(
            "Phrase embeddings indexed:",
            store.index_phrase_packs()
        )

        with transaction() as conn:

            scenarios = conn.execute("""
                SELECT DISTINCT scenario, partner_role
                FROM conversation_history
                WHERE user_id = ?
            """, (user_id,)).fetchall()

        indexed = 0

        for row in scenarios:

            indexed += store.index_user_history(
                user_id=user_id,
                scenario=row["scenario"],
                partner_role=row["partner_role"]
            )

        print("History embeddings indexed:", indexed)
        print("Vector statistics:", store.stats())

    print("\nDatabase statistics:")

    stats = database_stats()

    for table, count in stats.items():
        print(f"  {table}: {count}")

    print("\nSeeding completed successfully!")

    return stats


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--skip-vectors",
        action="store_true",
        help="Populate SQLite without loading the embedding model"
    )

    args = parser.parse_args()

    seed_all(
        skip_vectors=args.skip_vectors
    )