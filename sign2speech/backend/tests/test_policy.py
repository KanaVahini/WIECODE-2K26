
import pytest

from backend.app.memory import db
from backend.app.memory.profile_store import ProfileStore
from backend.app.policy.policy_gate import PolicyGate


USER_ID = "usr_demo_001"


@pytest.fixture
def gate(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db,
        "DB_PATH",
        tmp_path / "policy_test.db"
    )

    db.init_db()

    ProfileStore().load_demo_profile()

    return PolicyGate()


def make_candidate(
    text="I am allergic to Penicillin.",
    slot="allergy",
    sensitivity="L2"
):

    return {
        "id": "test_candidate",
        "text": text,
        "slot": slot,
        "sensitivity": sensitivity,
        "source": "grounded_template",
        "grounded": True,
        "needs_confirm": True
    }


def hospital_state():

    return {
        "user_id": USER_ID,
        "scenario": "hospital_opd",
        "partner_role": "doctor",
        "language": "en"
    }


def test_secret_detection(gate):

    assert gate.contains_secret(
        "My OTP is 123456"
    )

    assert gate.contains_secret(
        "My PIN is 1234"
    )


def test_masked_account_allowed(gate):

    assert not gate.contains_secret(
        "My account ends in 4821."
    )


def test_l3_blocked(gate):

    candidate = make_candidate(
        sensitivity="L3"
    )

    allowed, _ = gate.evaluate(
        candidate,
        hospital_state()
    )

    assert not allowed


def test_confirmation_required(gate):

    candidate = make_candidate()

    candidate["needs_confirm"] = False

    allowed, reason = gate.evaluate(
        candidate,
        hospital_state()
    )

    assert not allowed
    assert reason == "confirmation_required"


def test_sensitive_consent_required(gate):

    allowed, reason = gate.evaluate(
        make_candidate(),
        hospital_state()
    )

    assert not allowed
    assert reason == "consent_required"


def test_sensitive_with_consent(gate):

    gate.set_consent(
        USER_ID,
        "share:hospital_opd:allergy",
        True
    )

    allowed, reason = gate.evaluate(
        make_candidate(),
        hospital_state()
    )

    assert allowed
    assert reason == "allowed"


def test_wrong_scenario_blocked(gate):

    state = hospital_state()

    state["scenario"] = "shop"
    state["partner_role"] = "shopkeeper"

    allowed, _ = gate.evaluate(
        make_candidate(),
        state
    )

    assert not allowed


def test_wrong_role_blocked(gate):

    state = hospital_state()

    state["partner_role"] = "shopkeeper"

    allowed, reason = gate.evaluate(
        make_candidate(),
        state
    )

    assert not allowed
    assert reason == "partner_role_mismatch"


def test_ungrounded_blocked(gate):

    candidate = make_candidate()

    candidate["grounded"] = False

    allowed, _ = gate.evaluate(
        candidate,
        hospital_state()
    )

    assert not allowed


def test_consent_revocation(gate):

    key = "share:hospital_opd:allergy"

    gate.set_consent(USER_ID, key, True)

    assert gate.has_consent(USER_ID, key)

    gate.set_consent(USER_ID, key, False)

    assert not gate.has_consent(USER_ID, key)
