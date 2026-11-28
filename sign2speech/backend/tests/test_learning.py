
import pytest

from backend.app.memory import db
from backend.app.memory.profile_store import ProfileStore
from backend.app.memory.history_log import HistoryLog
from backend.app.memory.learned_store import LearnedStore
from backend.app.policy.policy_gate import PolicyGate
from backend.app.reply.learning import safe_to_reuse


USER_ID = "learning_test_user"


@pytest.fixture
def stores(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db,
        "DB_PATH",
        tmp_path / "learning_test.db"
    )

    db.init_db()

    profile = ProfileStore()

    profile.create_user(
        USER_ID,
        display_name="Test User"
    )

    policy = PolicyGate()

    policy.set_consent(
        USER_ID,
        "learn_from_history",
        True
    )

    return {
        "history": HistoryLog(),
        "learned": LearnedStore(),
        "profile": profile,
        "policy": policy
    }


def add_observation(history, record_id, **updates):

    record = {
        "id": record_id,
        "user_id": USER_ID,
        "scenario": "shop",
        "partner_role": "shopkeeper",
        "language": "en",
        "question": "Hello",
        "reply": "Hello",
        "slot": "greeting",
        "dialogue_act": "greeting",
        "sensitivity": "L0",
        "source": "user",
        "times_accepted": 1,
        "weight": 1.15,
        "eligible_for_retrieval": True
    }

    record.update(updates)

    history.add_record(record)


def test_acceptance_count(stores):

    history = stores["history"]

    add_observation(history, "obs_1")

    record = history.get_record(
        USER_ID,
        "obs_1"
    )

    assert record["times_accepted"] == 1
    assert record["weight"] == pytest.approx(1.15)


def test_accepted_history_retrieval(stores):

    history = stores["history"]

    add_observation(history, "obs_1")

    records = history.retrieval_records(
        USER_ID,
        "shop",
        "shopkeeper"
    )

    assert len(records) == 1


def test_unaccepted_history_blocked(stores):

    history = stores["history"]

    add_observation(
        history,
        "obs_1",
        times_accepted=0
    )

    records = history.retrieval_records(
        USER_ID,
        "shop",
        "shopkeeper"
    )

    assert records == []


def test_sensitive_history_blocked(stores):

    history = stores["history"]

    add_observation(
        history,
        "obs_1",
        sensitivity="L2"
    )

    records = history.retrieval_records(
        USER_ID,
        "shop",
        "shopkeeper"
    )

    assert records == []


def test_history_role_isolation(stores):

    history = stores["history"]

    add_observation(history, "obs_1")

    records = history.retrieval_records(
        USER_ID,
        "shop",
        "doctor"
    )

    assert records == []


def test_safe_learning_pair():

    assert safe_to_reuse(
        "Hello!",
        "Hello."
    )


def test_private_learning_pair_blocked():

    assert not safe_to_reuse(
        "What is your password?",
        "My password is example123"
    )


def test_unreviewed_personal_data_blocked():

    assert not safe_to_reuse(
        "Where do you live?",
        "I live in Bengaluru."
    )


def test_feedback_weight_update(stores):

    history = stores["history"]

    add_observation(history, "obs_1")

    record = history.update_feedback(
        USER_ID,
        "obs_1",
        "accept"
    )

    assert record["times_accepted"] == 2
    assert record["weight"] == pytest.approx(1.30)


def test_insufficient_learning_evidence(stores):

    with pytest.raises(ValueError):

        stores["learned"].create_proposal(
            USER_ID,
            "food_preference",
            "vegetarian",
            ["obs_1"],
            sensitivity="L1"
        )
