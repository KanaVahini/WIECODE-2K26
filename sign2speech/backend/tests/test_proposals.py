
import pytest

from backend.app.memory import db
from backend.app.memory.profile_store import ProfileStore
from backend.app.memory.learned_store import LearnedStore
from backend.app.policy.policy_gate import PolicyGate
from backend.app.reply.learning import LearningEngine
from backend.app.reply.proposal_engine import ProposalEngine
from scripts.seed_db import seed_scenario_scripts


USER_ID = "proposal_test_user"


@pytest.fixture
def engine(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db,
        "DB_PATH",
        tmp_path / "proposals.db"
    )

    db.init_db()

    ProfileStore().create_user(
        USER_ID,
        display_name="Test User"
    )

    seed_scenario_scripts()

    policy = PolicyGate()

    policy.set_consent(
        USER_ID,
        "learn_from_history",
        True
    )

    policy.set_consent(
        USER_ID,
        "store_conversation",
        True
    )

    return LearningEngine()


def observe(
    engine,
    session_id,
    text="I prefer vegetarian food.",
    confirmed=True
):

    return engine.record_observation(
        user_id=USER_ID,
        session_id=session_id,
        scenario="shop",
        slot="food_preference",
        text=text,
        user_confirmed=confirmed
    )


def test_first_observation(engine):

    result = observe(engine, "session_1")

    assert result["recorded"]
    assert result["proposals_generated"] == 0


def test_automatic_proposal(engine):

    observe(engine, "session_1")
    observe(engine, "session_2")

    result = observe(engine, "session_3")

    assert result["proposals_generated"] == 1

    proposal = result["proposals"][0]

    assert proposal["slot"] == "food_preference"
    assert proposal["proposed_value"] == "vegetarian"
    assert proposal["status"] == "pending"


def test_same_session_not_counted_twice(engine):

    observe(engine, "session_1")
    observe(engine, "session_1")

    result = observe(engine, "session_1")

    assert result["proposals_generated"] == 0


def test_duplicate_proposal_prevented(engine):

    for i in range(3):
        observe(engine, f"session_{i}")

    result = observe(engine, "session_4")

    assert result["proposals_generated"] == 0

    assert len(
        LearnedStore().list_proposals(USER_ID)
    ) == 1


def test_confirmation_required(engine):

    with pytest.raises(ValueError):

        observe(
            engine,
            "session_1",
            confirmed=False
        )


def test_learning_consent_required(engine):

    PolicyGate().set_consent(
        USER_ID,
        "learn_from_history",
        False
    )

    with pytest.raises(ValueError):
        observe(engine, "session_1")


def test_storage_consent_required(engine):

    PolicyGate().set_consent(
        USER_ID,
        "store_conversation",
        False
    )

    with pytest.raises(ValueError):
        observe(engine, "session_1")


def test_conflicting_observations(engine):

    observe(engine, "session_1")
    observe(engine, "session_2")

    observe(
        engine,
        "session_3",
        text="I am vegan."
    )

    result = observe(engine, "session_4")

    assert result["proposals_generated"] == 0


def test_no_fact_before_approval(engine):

    for i in range(3):
        observe(engine, f"session_{i}")

    fact = ProfileStore().get_fact(
        USER_ID,
        "food_preference",
        "shop",
        "shopkeeper"
    )

    assert fact is None


def test_approved_fact_available(engine):

    for i in range(3):
        observe(engine, f"session_{i}")

    store = LearnedStore()

    proposal = store.list_proposals(USER_ID)[0]

    result = store.approve(
        user_id=USER_ID,
        proposal_id=proposal["id"],
        allowed_scenarios=["shop"],
        allowed_roles=["shopkeeper"],
        user_confirmed=True
    )

    assert result["approved"]

    fact = ProfileStore().get_fact(
        USER_ID,
        "food_preference",
        "shop",
        "shopkeeper"
    )

    assert fact["value"] == "vegetarian"
    assert fact["source"] == "approved_learning"


def test_rejected_proposal_not_regenerated(engine):

    for i in range(3):
        observe(engine, f"session_{i}")

    store = LearnedStore()

    proposal = store.list_proposals(USER_ID)[0]

    assert store.reject(
        USER_ID,
        proposal["id"]
    )

    assert ProposalEngine().generate_proposals(
        USER_ID
    ) == []


def test_unsupported_information_blocked(engine):

    with pytest.raises(ValueError):

        observe(
            engine,
            "session_1",
            text="My password is abc123."
        )
