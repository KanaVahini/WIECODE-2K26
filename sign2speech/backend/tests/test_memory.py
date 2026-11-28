import json

from backend.app.memory import db

from backend.app.memory.profile_store import (
    ProfileStore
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

from scripts.seed_db import seed_all

import pytest


USER_ID = "usr_demo_001"


@pytest.fixture(scope="module", autouse=True)
def test_database(tmp_path_factory):

    original_path = db.DB_PATH

    db.DB_PATH = (
        tmp_path_factory.mktemp("memory")
        / "test.db"
    )

    seed_all(skip_vectors=True)

    yield

    db.DB_PATH = original_path


def test_database_tables():

    assert len(db.list_tables()) == 14


def test_seed_counts():

    stats = db.database_stats()

    assert stats["users"] == 1
    assert stats["facts"] == 11
    assert stats["kg_nodes"] == 12
    assert stats["kg_edges"] == 12
    assert stats["personas"] == 1
    assert stats["contexts"] == 12
    assert stats["phrase_packs"] == 720
    assert stats["conversation_history"] == 360
    assert stats["scenario_scripts"] == 6


def test_exact_fact_retrieval():

    fact = ProfileStore().get_fact(
        USER_ID,
        "allergy",
        scenario="hospital_opd",
        partner_role="doctor"
    )

    assert fact is not None
    assert fact["value"] == "Penicillin"


def test_private_fact_blocked():

    fact = ProfileStore().get_fact(
        USER_ID,
        "allergy",
        scenario="shop",
        partner_role="shopkeeper"
    )

    assert fact is None


def test_two_hop_reasoning():

    results = KnowledgeGraph().traverse(
        user_id=USER_ID,
        scenario="hospital_opd",
        partner_role="doctor",
        target_type="medication",
        relation_path=[
            "HAS_CONDITION",
            "TREATED_WITH"
        ],
        max_hops=2
    )

    assert len(results) == 1
    assert results[0]["value"] == "Metformin 500 mg"
    assert results[0]["hops"] == 2


def test_graph_privacy():

    results = KnowledgeGraph().get_related_facts(
        user_id=USER_ID,
        slot="medication",
        scenario="shop",
        partner_role="shopkeeper"
    )

    assert results == []


def test_persona():

    persona = PersonaStore().get_persona(USER_ID)

    assert persona["speaking_style"] == "short and polite"

    assert persona["style_stats"]["times_accepted"] == 0


def test_history_counts():

    stats = HistoryLog().stats(USER_ID)

    assert stats["total"] == 360
    assert stats["synthetic_records"] == 360
    assert stats["user_records"] == 0
    assert stats["accepted"] == 0


def test_user_isolation():

    assert ProfileStore().list_facts(
        "unknown_user"
    ) == []

    assert HistoryLog().list_history(
        "unknown_user"
    ) == []

    assert PersonaStore().get_persona(
        "unknown_user"
    ) is None


def test_context_history_not_reused():

    records = HistoryLog().retrieval_records(
        user_id=USER_ID,
        scenario="hospital_opd",
        partner_role="doctor"
    )

    assert all(
        record["context_id"] is None
        for record in records
    )


def test_idempotent_seeding():

    before = db.database_stats()

    seed_all(skip_vectors=True)

    after = db.database_stats()

    assert before == after


def test_rrf():

    from backend.app.memory.vector_store import rrf_fuse

    results = rrf_fuse(
        [{"id": "a"}, {"id": "b"}],
        [{"id": "b"}, {"id": "c"}]
    )

    assert results[0]["id"] == "b"