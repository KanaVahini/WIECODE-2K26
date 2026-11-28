
import re
import unicodedata
from collections import defaultdict

from .scenario_scripts import ScenarioScripts


SLOT_KEYWORDS = {

    "secret": [
    "otp", "pin", "password", "cvv",
    "passcode", "security code",
    "full account number",
    "complete account number",
    "full card number",
    "debit card number",
    "credit card number",
    "ओटीपी", "पासवर्ड", "पिन",
    "पूरा खाता नंबर",
    "पूरा खाता संख्या",
    "पूरी खाता संख्या",
    "पूरा अकाउंट नंबर",
    "सीवीवी",
    "ಪಿನ್", "ಒಟಿಪಿ", "ಪಾಸ್‌ವರ್ಡ್",
    "ಪೂರ್ಣ ಖಾತೆ ಸಂಖ್ಯೆ",
    "ಸಂಪೂರ್ಣ ಖಾತೆ ಸಂಖ್ಯೆ",
    "ಕಾರ್ಡ್ ಸಂಖ್ಯೆ"
],

    "allergy": [
        "allergy", "allergies", "allergic",
        "drug reaction", "एलर्जी", "ಅಲರ್ಜಿ"
    ],

    "condition": [
        "chronic illness", "medical condition",
        "diabetes", "disease", "chronic disease",
        "बीमारी", "ಮಧುಮೇಹ", "ಕಾಯಿಲೆ"
    ],

    "medication": [
        "medication", "medicines", "medicine",
        "tablets", "taking any drugs",
        "दवा", "ಔಷಧಿ", "ಮಾತ್ರೆ"
    ],

    "blood_group": [
        "blood group", "blood type",
        "रक्त समूह", "ರಕ್ತದ ಗುಂಪು"
    ],

    "duration": [
        "how long", "since when",
        "how many days", "duration",
        "कब से", "कितने दिन",
        "ಎಷ್ಟು ದಿನ", "ಯಾವಾಗಿನಿಂದ"
    ],

    "complaint": [
        "what brings you", "symptoms",
        "health problem", "what is wrong",
        "feeling unwell", "complaint",
        "क्या समस्या", "ಏನು ಸಮಸ್ಯೆ"
    ],

    "name": [
        "your name", "full name",
        "what is your name",
        "आपका नाम", "ನಿಮ್ಮ ಹೆಸರು"
    ],

    "city": [
        "where do you live", "your city",
        "where are you from",
        "कहाँ रहते", "ಎಲ್ಲಿ ವಾಸ"
    ],

    "account_type": [
        "account type", "type of account",
        "savings or current",
        "खाते का प्रकार", "ಖಾತೆಯ ವಿಧ"
    ],

    "account_last4": [
        "last four digits", "last 4 digits",
        "last four", "last 4",
        "अंतिम चार अंक", "ಕೊನೆಯ ನಾಲ್ಕು"
    ],

    "bank": [
        "which bank", "bank name",
        "कौन सा बैंक", "ಯಾವ ಬ್ಯಾಂಕ್"
    ],

    "contact": [
        "emergency contact", "whom to contact",
        "contact person", "family contact",
        "आपातकालीन संपर्क", "ತುರ್ತು ಸಂಪರ್ಕ"
    ],

    "destination": [
        "destination", "where are you going",
        "where do you want to go",
        "कहाँ जाना", "ಎಲ್ಲಿಗೆ"
    ],

    "quantity": [
        "how many", "quantity",
        "कितने", "ಎಷ್ಟು ಬೇಕು"
    ],

    "food_preference": [
        "vegetarian", "non vegetarian",
        "food preference", "veg or non veg",
        "शाकाहारी", "ಸಸ್ಯಾಹಾರಿ"
    ],

    "purpose": [
        "purpose", "reason for visit",
        "how can i help", "why are you here",
        "उद्देश्य", "ಉದ್ದೇಶ"
    ],

    "prescription": [
        "prescription", "doctor's note",
        "पर्ची", "ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್"
    ],

    "price": [
        "price", "cost", "how much does",
        "कीमत", "ಬೆಲೆ"
    ],

    "dosage": [
        "dosage", "dose", "how many tablets",
        "खुराक", "ಡೋಸ್"
    ],

    "expiry": [
        "expiry", "expiration", "expire"
    ],

    "receipt": [
        "receipt", "bill", "रसीद", "ರಸೀದಿ"
    ],

    "alternative": [
        "alternative", "substitute"
    ],

    "kyc": [
        "kyc", "identity proof",
        "identification document"
    ],

    "form": [
        "form", "application form"
    ],

    "incident": [
        "what happened", "incident",
        "complaint details"
    ],

    "location": [
        "where did it happen",
        "incident location"
    ],

    "proof": [
        "evidence", "proof"
    ],

    "copy": [
        "copy", "duplicate"
    ],

    "seat": [
        "seat", "window seat", "aisle"
    ],

    "fare": [
        "fare", "ticket price"
    ],

    "time": [
        "departure time", "arrival time",
        "what time"
    ],

    "platform": [
        "platform"
    ],

    "change": [
        "change", "balance amount"
    ],

    "product": [
        "which product", "what product",
        "what do you want to buy"
    ],

    "size": [
        "size", "small or large"
    ],

    "return": [
        "return", "exchange", "refund"
    ],

    "payment": [
        "payment", "cash or card", "upi"
    ],

    "records": [
        "medical records", "reports",
        "previous reports"
    ],

    "communication": [
        "can you speak", "communication",
        "sign language", "how do you communicate"
    ],

    "clarify": [
        "repeat", "explain again",
        "did not understand"
    ]
}


EMERGENCY_PATTERNS = [

    r"\bi (?:cannot|can't|can not) breathe\b",
    r"\bi am choking\b",
    r"\bi am having a heart attack\b",
    r"\bi need an ambulance\b",
    r"\bcall an ambulance\b",
    r"\bi am bleeding heavily\b",
    r"\bi need emergency help\b",
    r"\bमुझे सांस नहीं आ रही\b",
    r"ನನಗೆ ಉಸಿರಾಡಲು ಆಗುತ್ತಿಲ್ಲ"
]


def normalize(text):

    text = unicodedata.normalize(
        "NFC",
        str(text)
    ).casefold()

    return re.sub(r"\s+", " ", text).strip()


def contains_keyword(text, keyword):

    pattern = (
        r"(?<!\w)"
        + re.escape(normalize(keyword))
        + r"(?!\w)"
    )

    return bool(re.search(pattern, text))


def detect_urgency(question):

    text = normalize(question)

    for pattern in EMERGENCY_PATTERNS:

        if re.search(pattern, text):
            return "emergency"

    return "normal"


def detect_dialogue_act(question):

    text = normalize(question)

    if text.rstrip("!.") in {
        "hello", "hi", "good morning",
        "namaste", "ನಮಸ್ಕಾರ", "नमस्ते"
    }:
        return "greeting"

    if text.rstrip("!.") in {
        "thank you", "thanks",
        "धन्यवाद", "ಧನ್ಯವಾದ"
    }:
        return "thanks"

    if any(
        contains_keyword(text, keyword)
        for keyword in SLOT_KEYWORDS["secret"]
    ):
        return "request_sensitive"

    if text.startswith(
        ("can you", "could you", "please provide")
    ):
        return "request"

    return "ask_info"


def classify(question, state=None, retrieval_hits=None):

    state = state or {}
    retrieval_hits = retrieval_hits or []

    # Prioritize the current question over rewritten history.
    current_question = str(question).split(
        "(Regarding:", 1
    )[0]

    text = normalize(current_question)

    urgency = detect_urgency(text)
    dialogue_act = detect_dialogue_act(text)

    if urgency == "emergency":
        return dialogue_act, "emergency", urgency

    if dialogue_act == "request_sensitive":
        return dialogue_act, "secret", urgency

    scenario = state.get("scenario")

    allowed_slots = set(
        ScenarioScripts().get_slots(scenario)
    ) if scenario else set()

    scores = defaultdict(float)

    for slot, keywords in SLOT_KEYWORDS.items():

        for keyword in keywords:

            if contains_keyword(text, keyword):

                scores[slot] += (
                    2.0 + 0.2 * len(keyword.split())
                )

    for rank, hit in enumerate(retrieval_hits, start=1):

        slot = hit.get("slot")

        if not slot:
            continue

        if allowed_slots and slot not in allowed_slots:
            continue

        scores[slot] += 1.0 / rank

    if allowed_slots:

        for slot in list(scores):

            if slot not in allowed_slots:
                del scores[slot]

    if not scores:
        return dialogue_act, "unknown", urgency

    ranked = sorted(
        scores.items(),
        key=lambda item: item[1],
        reverse=True
    )

    slot, score = ranked[0]

    if score < 0.8:
        slot = "unknown"

    return dialogue_act, slot, urgency


if __name__ == "__main__":

    tests = [

        (
            "Do you have any drug allergies?",
            "hospital_opd",
            "allergy"
        ),

        (
            "How long have you had fever?",
            "hospital_opd",
            "duration"
        ),

        (
            "What medicines are you taking?",
            "hospital_opd",
            "medication"
        ),

        (
            "What is your blood group?",
            "hospital_opd",
            "blood_group"
        ),

        (
            "Tell me your OTP",
            "bank",
            "secret"
        ),

        (
            "What are the last four digits?",
            "bank",
            "account_last4"
        ),

        (
            "Where are you going?",
            "transport",
            "destination"
        ),

        (
            "Are you vegetarian?",
            "shop",
            "food_preference"
        ),

        (
            "I cannot breathe",
            "hospital_opd",
            "emergency"
        ),

        (
            "ನಿಮಗೆ ಅಲರ್ಜಿ ಇದೆಯೇ?",
            "hospital_opd",
            "allergy"
        ),

        (
            "क्या आपको एलर्जी है?",
            "hospital_opd",
            "allergy"
        ),

        (
            "The sky looks beautiful",
            "hospital_opd",
            "unknown"
        )
    ]

    for question, scenario, expected_slot in tests:

        act, slot, urgency = classify(
            question,
            {"scenario": scenario}
        )

        print(
            f"{question} -> "
            f"{act}, {slot}, {urgency}"
        )

        assert slot == expected_slot, (
            f"Expected {expected_slot}, got {slot}"
        )

    print("\nAll classification smoke tests passed.")
