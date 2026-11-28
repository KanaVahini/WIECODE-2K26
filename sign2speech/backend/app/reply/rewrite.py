
import re
import unicodedata


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def rewrite_standalone(utterance, turns=None) -> str:

    if isinstance(utterance, dict):
        utterance = utterance.get("text", "")

    question = normalize_text(str(utterance))

    if not question:
        return ""

    turns = turns or []

    question = re.sub(
        r"^(excuse me|one question|please tell me|tell me)"
        r"\s*[:,]?\s+",
        "",
        question,
        flags=re.IGNORECASE
    )

    follow_ups = {
        "how long": "duration",
        "since when": "duration",
        "which one": "clarification",
        "what about that": "clarification",
        "how much": "quantity",
        "what about it": "clarification"
    }

    normalized = question.lower().rstrip("?.!")

    if normalized in follow_ups:

        for turn in reversed(turns[-5:]):

            if not isinstance(turn, dict):
                continue

            previous = (
                turn.get("rewritten_question")
                or turn.get("question")
                or ""
            )

            if previous:
                previous = normalize_text(previous)

                return (
                    f"{question.rstrip('?')}? "
                    f"(Regarding: {previous})"
                )

    return question


if __name__ == "__main__":

    assert rewrite_standalone(
        "Excuse me, Do you have drug allergies?"
    ) == "Do you have drug allergies?"

    result = rewrite_standalone(
        "How long?",
        [
            {
                "question": "What brings you here?"
            }
        ]
    )

    print(result)

    assert "Regarding:" in result

    print("Rewrite smoke tests passed.")
