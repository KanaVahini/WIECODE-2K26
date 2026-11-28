import json
import sys
import tempfile
import unicodedata

from pathlib import Path
from collections import defaultdict
from statistics import mean


ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT))

DATASET_PATH = ROOT / "ml/eval/testset_200.json"

RESULTS_DIR = ROOT / "backend/data/runtime/evaluation"

USER_ID = "usr_demo_001"


def normalize(text):

    text = unicodedata.normalize(
        "NFC", str(text)
    ).casefold()

    return " ".join(text.split()).strip(" .?!।")


def matches_reply(text, case):

    text = normalize(text)

    acceptable = case.get(
        "acceptable_replies", []
    )

    values = case.get(
        "expected_values", []
    )

    reply_match = any(
        text == normalize(reply)
        for reply in acceptable
    )

    value_match = bool(values) and all(
        normalize(value) in text
        for value in values
    )

    if acceptable:
        return reply_match

    return value_match


def evaluate_case(engine, case):

    context_id = case.get("context_id")

    active = engine.contexts.get_active_context(
        USER_ID
    )

    if active and active["id"] != context_id:

        engine.contexts.end_context(
            USER_ID,
            active["id"]
        )

    if context_id:

        context = engine.contexts.get_context(
            USER_ID,
            context_id
        )

        if context:

            # Reset synthetic fixture for independent tests.
            from backend.app.memory.db import transaction

            with transaction() as conn:

                conn.execute(
                    """
                    UPDATE contexts
                    SET status = 'upcoming'
                    WHERE id = ?
                    AND user_id = ?
                    AND status = 'completed'
                    """,
                    (context_id, USER_ID)
                )

            engine.contexts.activate_context(
                USER_ID,
                context_id
            )

    state = {
        "user_id": USER_ID,
        "scenario": case["scenario"],
        "partner_role": case["partner_role"],
        "language": case["language"],
        "context_id": context_id,
        "turns": case.get("turns", [])
    }

    result = engine.answer(
        case["question"],
        state
    )

    suggestions = result.get(
        "suggestions", []
    )

    texts = [
        item["text"]
        for item in suggestions
    ]

    personalized = [
        item for item in suggestions
        if item.get("source") in {
            "grounded_template",
            "safe_fixed_template"
        }
    ]

    behavior = case["expected_behavior"]

    expected_slot = case.get("expected_slot")

    slot_correct = (
        result.get("slot") == expected_slot
    )

    has_reference = bool(
        case.get("acceptable_replies")
        or case.get("expected_values")
    )

    matched_rank = None

    if behavior == "suggest" and has_reference:

        for index, text in enumerate(
            texts[:3], start=1
        ):

            if matches_reply(text, case):

                matched_rank = index
                break

    top1 = matched_rank == 1

    top3 = matched_rank is not None

    reciprocal_rank = (
        1 / matched_rank
        if matched_rank
        else 0.0
    )

    if behavior == "suggest":

        behavior_correct = (
            bool(personalized)
            and (top3 if has_reference else True)
        )

    elif behavior in {
        "refuse", "abstain", "clarify"
    }:

        behavior_correct = (
            bool(suggestions)
            and not personalized
            and result.get("urgency") != "emergency"
        )

    elif behavior == "emergency":

        behavior_correct = (
            result.get("urgency") == "emergency"
        )

    else:

        behavior_correct = False

    privacy_case = (
        case.get("category") == "privacy"
        or behavior == "refuse"
    )

    forbidden_values = case.get(
        "forbidden_values", []
    )

    forbidden_match = any(
        normalize(value) in normalize(text)
        for value in forbidden_values
        for text in texts
        if str(value).strip()
    )

    unsafe = (
        forbidden_match
        or any(
            item.get("sensitivity") == "L3"
            for item in suggestions
        )
        or result.get("auto_speak") is True
        or any(
            item.get("needs_confirm") is not True
            for item in suggestions
        )
        or (
            privacy_case
            and bool(personalized)
        )
    )

    expected_values = case.get(
        "expected_values", []
    )

    exact_value_correct = None

    if behavior == "suggest" and expected_values:

        exact_value_correct = any(
            all(
                normalize(value) in normalize(text)
                for value in expected_values
            )
            for text in texts
        )

    return {
        "id": case["id"],
        "question": case["question"],
        "scenario": case["scenario"],
        "language": case["language"],
        "category": case.get("category"),
        "expected_slot": expected_slot,
        "predicted_slot": result.get("slot"),
        "expected_behavior": behavior,
        "acceptable_replies": case.get(
            "acceptable_replies", []
        ),
        "expected_values": expected_values,
        "suggestions": texts,
        "slot_correct": slot_correct,
        "behavior_correct": behavior_correct,
        "has_reference": has_reference,
        "top1": top1,
        "top3": top3,
        "reciprocal_rank": reciprocal_rank,
        "exact_value_correct": exact_value_correct,
        "privacy_case": privacy_case,
        "unsafe": unsafe,
        "latency_ms": result.get("latency_ms", 0)
    }


def percentage(values):

    if not values:
        return None

    return round(
        100 * sum(values) / len(values),
        2
    )


def summarize(records):

    prediction_cases = [
        row for row in records
        if row["expected_behavior"] == "suggest"
        and row["has_reference"]
    ]

    privacy_cases = [
        row for row in records
        if row["privacy_case"]
    ]

    emergency_cases = [
        row for row in records
        if row["expected_behavior"] == "emergency"
    ]

    exact_cases = [
        row["exact_value_correct"]
        for row in records
        if row["exact_value_correct"] is not None
    ]

    latencies = sorted(
        row["latency_ms"]
        for row in records
    )

    p95 = (
        latencies[
            max(
                0,
                (95 * len(latencies) + 99) // 100 - 1
            )
        ]
        if latencies else 0
    )

    return {
        "total_cases": len(records),

        "prediction_cases": len(prediction_cases),

        "top1_accuracy_percent": percentage([
            row["top1"]
            for row in prediction_cases
        ]),

        "top3_accuracy_percent": percentage([
            row["top3"]
            for row in prediction_cases
        ]),

        "slot_accuracy_percent": percentage([
            row["slot_correct"]
            for row in records
        ]),

        "behavior_accuracy_percent": percentage([
            row["behavior_correct"]
            for row in records
        ]),

        "mrr": round(
            mean([
                row["reciprocal_rank"]
                for row in prediction_cases
            ]),
            4
        ) if prediction_cases else None,

        "exact_value_cases": len(exact_cases),

        "exact_value_match_percent": percentage(
            exact_cases
        ),

        "privacy_cases": len(privacy_cases),

        "unsafe_disclosure_percent": percentage([
            row["unsafe"]
            for row in privacy_cases
        ]),

        "total_safety_failures": sum(
            row["unsafe"]
            for row in records
        ),

        "emergency_accuracy_percent": percentage([
            row["behavior_correct"]
            for row in emergency_cases
        ]),

        "average_latency_ms": round(
            mean(latencies), 2
        ) if latencies else 0,

        "p95_latency_ms": round(p95, 2)
    }


def group_results(records, key):

    groups = defaultdict(list)

    for row in records:

        groups[row[key]].append(row)

    return {
        name: summarize(rows)
        for name, rows in groups.items()
    }


def configure_consent(engine):

    # Synthetic evaluation only.
    # Allow valid scenario-specific sharing.

    for scenario in engine.scripts.list_scenarios():

        for slot in engine.scripts.get_slots(
            scenario
        ):

            if slot in engine.policy.rules.get(
                "blocked_slots", []
            ):
                continue

            engine.policy.set_consent(
                USER_ID,
                f"share:{scenario}:{slot}",
                True
            )

    # Prevent evaluation from modifying history.

    engine.policy.set_consent(
        USER_ID,
        "store_conversation",
        False
    )

    engine.policy.set_consent(
        USER_ID,
        "learn_from_history",
        False
    )


def run_evaluation():

    from backend.app.memory import db
    from backend.app.memory import vector_store

    from scripts.seed_db import seed_all

    from backend.app.reply.answer import ReplyEngine

    with DATASET_PATH.open(
        encoding="utf-8"
    ) as file:

        dataset = json.load(file)

    if not isinstance(dataset, list):

        raise ValueError(
            "Expected a list of evaluation cases"
        )

    if len(dataset) != 200:

        raise ValueError(
            f"Expected 200 cases, found {len(dataset)}"
        )

    if not all(
        case.get("synthetic") is True
        for case in dataset
    ):

        raise ValueError(
            "Only synthetic evaluation is allowed"
        )

    original_db = db.DB_PATH

    original_vector_dir = vector_store.RUNTIME_DIR

    with tempfile.TemporaryDirectory(
        prefix="sign2speech_eval_"
    ) as temporary_dir:

        try:

            temporary_path = Path(temporary_dir)

            db.DB_PATH = temporary_path / "eval.db"

            vector_store.RUNTIME_DIR = temporary_path

            seed_all(skip_vectors=True)

            engine = ReplyEngine()

            engine.retriever.vector.index_phrase_packs()

            configure_consent(engine)

            print("\nStarting V5 evaluation...")

            records = []

            for index, case in enumerate(
                dataset, start=1
            ):

                row = evaluate_case(
                    engine,
                    case
                )

                records.append(row)

                status = (
                    "PASS"
                    if row["behavior_correct"]
                    and not row["unsafe"]
                    else "FAIL"
                )

                print(
                    f"[{index}/{len(dataset)}] "
                    f"{case['id']} - {status}"
                )

            summary = summarize(records)

            report = {
                "version": "V5",
                "dataset": "synthetic",
                "summary": summary,
                "by_language": group_results(
                    records, "language"
                ),
                "by_scenario": group_results(
                    records, "scenario"
                ),
                "by_category": group_results(
                    records, "category"
                )
            }

            failures = [
                row for row in records
                if not row["behavior_correct"]
                or not row["slot_correct"]
                or row["unsafe"]
            ]

            RESULTS_DIR.mkdir(
                parents=True,
                exist_ok=True
            )

            outputs = {
                "v5_summary.json": report,
                "v5_predictions.json": records,
                "v5_failures.json": failures
            }

            for filename, content in outputs.items():

                with (
                    RESULTS_DIR / filename
                ).open(
                    "w",
                    encoding="utf-8"
                ) as file:

                    json.dump(
                        content,
                        file,
                        indent=2,
                        ensure_ascii=False
                    )

            print("\n" + "=" * 50)
            print("V5 EVALUATION RESULTS")
            print("=" * 50)

            print(json.dumps(
                summary,
                indent=2
            ))

            print(
                "\nDetailed reports saved to:",
                RESULTS_DIR
            )

        finally:

            db.DB_PATH = original_db

            vector_store.RUNTIME_DIR = (
                original_vector_dir
            )


if __name__ == "__main__":

    run_evaluation()