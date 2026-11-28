
import pytest

from backend.app.memory import db
from backend.app.memory.profile_store import ProfileStore
from backend.app.memory.learned_store import LearnedStore
from backend.app.policy.policy_gate import PolicyGate
from backend.app.reply.learning import LearningEngine
from backend.app.reply.answer import ReplyEngine

from scripts.seed_db import seed_all


USER_ID = "e2e_learning_user"


@pytest.fixture(scope="module")
def setup_engine(tmp_path_factory):

    patch = pytest.MonkeyPatch()

    temp_dir = tmp_path_factory.mktemp("learning_e2e")

    patch.setattr(
        db,
        "DB_PATH",
        temp_dir / "learning_e2e.db"
    )

    seed_all(skip_vectors=True)

    profile = ProfileStore()

    profile.create_user(
        USER_ID,
        display_name="Learning Test User",
        preferred_language="en",
        synthetic=True
    )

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

    engine = ReplyEngine()

    state = {
        "user_id": USER_ID,
        "scenario": "shop",
        "partner_role": "shopkeeper",
        "language": "en",
        "turns": []
    }

    yield engine, state

    patch.undo()


def test_complete_learning_cycle(setup_engine):

    engine, state = setup_engine

    question = "Are you vegetarian?"

    # Stage 1: Prediction before learning

    before = engine.answer(question, state)

    before_texts = [
        item["text"]
        for item in before["suggestions"]
    ]

    print("\nBEFORE LEARNING:")

    for text in before_texts:
        print(" -", text)

    assert not any(
        "vegetarian" in text.casefold()
        for text in before_texts
    )

    # Stage 2: Record confirmed observations

    learning = LearningEngine()

    for i in range(3):

        result = learning.record_observation(
            user_id=USER_ID,
            session_id=f"learning_session_{i + 1}",
            scenario="shop",
            slot="food_preference",
            text="I prefer vegetarian food.",
            user_confirmed=True
        )

        print(
            f"\nObservation {i + 1}:",
            result["proposals_generated"],
            "new proposals"
        )

    # Stage 3: Verify automatic proposal

    store = LearnedStore()

    proposals = store.list_proposals(USER_ID)

    assert len(proposals) == 1

    proposal = proposals[0]

    assert proposal["proposed_value"] == "vegetarian"
    assert proposal["status"] == "pending"

    print("\nGENERATED PROPOSAL:")

    print(proposal)

    # Stage 4: Verify pending fact is not used

    pending = engine.answer(question, state)

    assert not any(
        "vegetarian" in item["text"].casefold()
        for item in pending["suggestions"]
    )

    # Stage 5: Explicit user approval

    approval = store.approve(
        user_id=USER_ID,
        proposal_id=proposal["id"],
        allowed_scenarios=["shop"],
        allowed_roles=["shopkeeper"],
        user_confirmed=True
    )

    assert approval["approved"]

    print("\nUSER APPROVED LEARNING")

    # Stage 6: Prediction after learning

    after = engine.answer(question, state)

    after_texts = [
        item["text"]
        for item in after["suggestions"]
    ]

    print("\nAFTER LEARNING:")

    for text in after_texts:
        print(" -", text)

    assert any(
        "vegetarian" in text.casefold()
        for text in after_texts
    )

    assert after["auto_speak"] is False

    assert all(
        item["needs_confirm"]
        for item in after["suggestions"]
    )

    # Stage 7: Verify learned fact

    fact = ProfileStore().get_fact(
        USER_ID,
        "food_preference",
        "shop",
        "shopkeeper"
    )

    assert fact["value"] == "vegetarian"

    assert fact["source"] == "approved_learning"

    print("\nLEARNED FACT:", fact["value"])

    print("\nHISTORICAL LEARNING CYCLE PASSED")
