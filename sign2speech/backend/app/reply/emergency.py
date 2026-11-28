
from .candidates import make_candidate


EMERGENCY_MESSAGES = {

    "en": [
        "Please call emergency services.",
        "I need urgent assistance.",
        "Please stay with me."
    ],

    "hi": [
        "कृपया आपातकालीन सेवाओं को बुलाएँ।",
        "मुझे तुरंत सहायता चाहिए।",
        "कृपया मेरे साथ रहें।"
    ],

    "kn": [
        "ದಯವಿಟ್ಟು ತುರ್ತು ಸೇವೆಗಳಿಗೆ ಕರೆ ಮಾಡಿ.",
        "ನನಗೆ ತಕ್ಷಣ ಸಹಾಯ ಬೇಕು.",
        "ದಯವಿಟ್ಟು ನನ್ನ ಜೊತೆ ಇರಿ."
    ]
}


def emergency_script(state):

    language = state.get("language", "en")

    if language not in EMERGENCY_MESSAGES:
        language = "en"

    suggestions = []

    for index, message in enumerate(
        EMERGENCY_MESSAGES[language]
    ):

        candidate = make_candidate(
            text=message,
            slot="emergency",
            language=language,
            source="emergency_script",
            sensitivity="L0",
            confidence=1.0
        )

        candidate.update({
            "grounded": True,
            "policy_allowed": True,
            "score": 1.0 - index * 0.05,
            "urgency": "emergency",
            "needs_confirm": True
        })

        suggestions.append(candidate)

    return suggestions


if __name__ == "__main__":

    suggestions = emergency_script({
        "language": "en"
    })

    assert len(suggestions) == 3

    assert all(
        item["needs_confirm"]
        for item in suggestions
    )

    for item in suggestions:
        print(item["text"])

    print("Emergency smoke tests passed.")
