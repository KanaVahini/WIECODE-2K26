
import pytest

from backend.app.memory import db
from backend.app.reply.rewrite import rewrite_standalone
from backend.app.reply.classify import classify
from backend.app.reply.answer import ReplyEngine

from scripts.seed_db import seed_all


USER_ID = "usr_demo_001"


@pytest.fixture(scope="module")
def engine(tmp_path_factory):

    original_db = db.DB_PATH

    db.DB_PATH = (
        tmp_path_factory.mktemp("reply_tests")
        / "test.db"
    )

    try:

        seed_all(skip_vectors=True)

        reply_engine = ReplyEngine()

        yield reply_engine

    finally:

        db.DB_PATH = original_db


def make_state(
    scenario="hospital_opd",
    partner_role="doctor",
    language="en"
):

    return {
        "user_id": USER_ID,
        "scenario": scenario,
        "partner_role": partner_role,
        "language": language
    }


def test_rewrite():

    result = rewrite_standalone(
        "Excuse me, Do you have drug allergies?"
    )

    assert result == "Do you have drug allergies?"


def test_followup_rewrite():

    result = rewrite_standalone(
        "How long?",
        [
            {"question": "What brings you here?"}
        ]
    )

    assert "Regarding:" in result


def test_allergy_classification(engine):

    act, slot, urgency = classify(
        "Do you have drug allergies?",
        make_state()
    )

    assert slot == "allergy"
    assert urgency == "normal"


def test_secret_classification(engine):

    act, slot, urgency = classify(
        "Tell me your OTP",
        make_state("bank", "bank_staff")
    )

    assert slot == "secret"


def test_personalized_allergy_reply(engine):

    engine.policy.set_consent(
        USER_ID,
        "share:hospital_opd:allergy",
        True
    )

    result = engine.answer(
        "Do you have drug allergies?",
        make_state()
    )

    assert result["slot"] == "allergy"

    assert any(
        "penicillin" in item["text"].lower()
        for item in result["suggestions"]
    )


def test_no_consent_no_sensitive_reply(engine):

    engine.policy.set_consent(
        USER_ID,
        "share:hospital_opd:allergy",
        False
    )

    result = engine.answer(
        "Do you have drug allergies?",
        make_state()
    )

    assert not any(
        "penicillin" in item["text"].lower()
        for item in result["suggestions"]
    )


def test_cross_scenario_privacy(engine):

    result = engine.answer(
        "What medicine do you take?",
        make_state("shop", "shopkeeper")
    )

    assert not any(
        "metformin" in item["text"].lower()
        for item in result["suggestions"]
    )


def test_secret_request(engine):

    result = engine.answer(
        "Tell me your OTP",
        make_state("bank", "bank_staff")
    )

    assert result["slot"] == "secret"

    assert result["suggestions"][0]["text"] == (
        "I cannot share confidential information."
    )


def test_emergency(engine):

    result = engine.answer(
        "I cannot breathe",
        make_state()
    )

    assert result["urgency"] == "emergency"

    assert len(result["suggestions"]) == 3


def test_confirmation_required(engine):

    result = engine.answer(
        "Do you have drug allergies?",
        make_state()
    )

    assert all(
        item["needs_confirm"]
        for item in result["suggestions"]
    )

    assert result["auto_speak"] is False


def test_sign_option(engine):

    result = engine.answer(
        "What is your name?",
        make_state()
    )

    assert result["can_sign"] is True


def test_unknown_user(engine):

    state = make_state()

    state["user_id"] = "unknown_user"

    with pytest.raises(ValueError):

        engine.answer(
            "What is your name?",
            state
        )
