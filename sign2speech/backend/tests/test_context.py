
import pytest

from backend.app.memory import db
from backend.app.memory.context_store import ContextStore
from backend.app.memory.prepared_store import PreparedMessageStore
from backend.app.memory.learned_store import LearnedStore

from scripts.seed_db import seed_all


USER_ID = "usr_demo_001"


@pytest.fixture
def stores(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db,
        "DB_PATH",
        tmp_path / "context_test.db"
    )

    seed_all(skip_vectors=True)

    return ContextStore(), PreparedMessageStore()


def test_create_context(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID,
        "hospital_opd",
        "Doctor consultation"
    )

    assert context["status"] == "upcoming"
    assert context["partner_role"] == "doctor"


def test_update_slots(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID,
        "hospital_opd"
    )

    updated = contexts.update_slots(
        USER_ID,
        context["id"],
        {
            "complaint": "fever",
            "duration": "three days"
        }
    )

    assert updated["filled_slots"]["complaint"] == "fever"


def test_activate_context(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID,
        "hospital_opd"
    )

    contexts.activate_context(
        USER_ID,
        context["id"]
    )

    active = contexts.get_active_context(USER_ID)

    assert active["id"] == context["id"]


def test_single_active_context(stores):

    contexts, messages = stores

    first = contexts.create_context(
        USER_ID, "hospital_opd"
    )

    second = contexts.create_context(
        USER_ID, "bank"
    )

    contexts.activate_context(
        USER_ID, first["id"]
    )

    contexts.activate_context(
        USER_ID, second["id"]
    )

    active = contexts.list_contexts(
        USER_ID, "active"
    )

    assert len(active) == 1
    assert active[0]["id"] == second["id"]


def test_end_context(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID, "hospital_opd"
    )

    contexts.activate_context(
        USER_ID, context["id"]
    )

    ended = contexts.end_context(
        USER_ID, context["id"]
    )

    assert ended["status"] == "completed"


def test_context_isolation(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID, "bank"
    )

    assert contexts.get_context(
        "another_user",
        context["id"]
    ) is None


def test_invalid_slot(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID, "hospital_opd"
    )

    with pytest.raises(ValueError):

        contexts.update_slots(
            USER_ID,
            context["id"],
            {"invalid_slot": "test"}
        )


def test_prepared_message(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID, "hospital_opd"
    )

    message = messages.add_message(
        USER_ID,
        context["id"],
        "I have had a fever for three days."
    )

    assert message["confirmed"] is False

    confirmed = messages.confirm_message(
        USER_ID,
        context["id"],
        message["id"]
    )

    assert confirmed["confirmed"] is True
    assert confirmed["one_button"] is True


def test_prepared_message_activation(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID, "hospital_opd"
    )

    message = messages.add_message(
        USER_ID,
        context["id"],
        "I need a consultation."
    )

    messages.confirm_message(
        USER_ID,
        context["id"],
        message["id"]
    )

    assert messages.get_ready_messages(
        USER_ID, context["id"]
    ) == []

    contexts.activate_context(
        USER_ID, context["id"]
    )

    assert len(
        messages.get_ready_messages(
            USER_ID, context["id"]
        )
    ) == 1


def test_speech_confirmation(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID, "hospital_opd"
    )

    message = messages.add_message(
        USER_ID,
        context["id"],
        "I need help."
    )

    messages.confirm_message(
        USER_ID,
        context["id"],
        message["id"]
    )

    contexts.activate_context(
        USER_ID, context["id"]
    )

    with pytest.raises(ValueError):

        messages.get_for_speech(
            USER_ID,
            context["id"],
            message["id"]
        )

    result = messages.get_for_speech(
        USER_ID,
        context["id"],
        message["id"],
        user_confirmed=True
    )

    assert result["text"] == "I need help."


def test_secret_message_blocked(stores):

    contexts, messages = stores

    context = contexts.create_context(
        USER_ID, "bank"
    )

    with pytest.raises(ValueError):

        messages.add_message(
            USER_ID,
            context["id"],
            "My OTP is 123456"
        )


def test_learning_consent(stores):

    learned = LearnedStore()

    with pytest.raises(ValueError):

        learned.create_proposal(
            USER_ID,
            "food_preference",
            "Vegetarian",
            ["a", "b", "c"]
        )
