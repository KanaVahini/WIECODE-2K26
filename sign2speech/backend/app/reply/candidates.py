
import json
import string

from ..policy.fixed_templates import is_safe_fixed_template
from uuid import uuid4

from ..memory.db import transaction


SENSITIVITY_RANK = {
    "L0": 0,
    "L1": 1,
    "L2": 2,
    "L3": 3
}


SAFE_REPLIES = {

    "en": {
        "clarify": "Could you please explain again?",
        "unknown": "Let me answer using sign language.",
        "secret": "I cannot share confidential information.",
        "greeting": "Hello!",
        "thanks": "You are welcome."
    },

    "hi": {
        "clarify": "कृपया फिर से समझाएँ।",
        "unknown": "मैं सांकेतिक भाषा में जवाब दूँगी।",
        "secret": "मैं गोपनीय जानकारी साझा नहीं कर सकती।",
        "greeting": "नमस्ते!",
        "thanks": "आपका स्वागत है।"
    },

    "kn": {
        "clarify": "ದಯವಿಟ್ಟು ಮತ್ತೆ ವಿವರಿಸಿ.",
        "unknown": "ನಾನು ಸಂಕೇತ ಭಾಷೆಯಲ್ಲಿ ಉತ್ತರಿಸುತ್ತೇನೆ.",
        "secret": "ನಾನು ಗೌಪ್ಯ ಮಾಹಿತಿಯನ್ನು ಹಂಚಿಕೊಳ್ಳಲು ಸಾಧ್ಯವಿಲ್ಲ.",
        "greeting": "ನಮಸ್ಕಾರ!",
        "thanks": "ಪರವಾಗಿಲ್ಲ."
    }
}


def make_candidate(
    text,
    slot,
    language="en",
    source="template",
    evidence_ids=None,
    sensitivity="L0",
    confidence=0.5,
    **extra
):

    return {
        "id": str(uuid4()),
        "text": text,
        "slot": slot,
        "language": language,
        "source": source,
        "evidence_ids": evidence_ids or [],
        "sensitivity": sensitivity,
        "confidence": confidence,
        "needs_confirm": True,
        **extra
    }


def safe_candidate(kind, language="en"):

    language = language if language in SAFE_REPLIES else "en"

    return make_candidate(
        text=SAFE_REPLIES[language][kind],
        slot=kind,
        language=language,
        source="safe_fallback",
        confidence=1.0
    )


def extract_placeholders(template):

    fields = []

    for _, field, format_spec, conversion in (
        string.Formatter().parse(template)
    ):

        if field is None:
            continue

        if (
            not field.isidentifier()
            or format_spec
            or conversion
        ):
            raise ValueError("Unsupported template field")

        fields.append(field)

    return fields


class CandidateGenerator:

    def get_templates(self, slot, state):

        with transaction() as conn:

            rows = conn.execute(
                """
                SELECT *
                FROM phrase_packs
                WHERE scenario = ?
                  AND slot = ?
                  AND language = ?
                  AND (
                      partner_role = ?
                      OR partner_role IS NULL
                  )
                ORDER BY id
                """,
                (
                    state.get("scenario"),
                    slot,
                    state.get("language", "en"),
                    state.get("partner_role")
                )
            ).fetchall()

        templates = []

        for row in rows:

            item = dict(row)

            for field in (
                "required_facts",
                "required_context_slots"
            ):
                item[field] = json.loads(
                    item[field] or "[]"
                )

            templates.append(item)

        return templates

    def build_value_map(self, evidence):

        grouped = {}

        for fact in evidence.get("facts", []):

            if fact.get("sensitivity") == "L3":
                continue

            grouped.setdefault(
                fact["slot"], []
            ).append(fact)

        values = {}

        for slot, records in grouped.items():

            distinct = {
                json.dumps(
                    record["value"],
                    ensure_ascii=False,
                    sort_keys=True
                )
                for record in records
            }

            # Never guess between conflicting values.
            if len(distinct) != 1:
                continue

            values[slot] = max(
                records,
                key=lambda record: record.get(
                    "confidence", 0
                )
            )

        return values

    def generate(self, slot, evidence, state):

        language = state.get("language", "en")

        if slot == "secret":
            return [safe_candidate("secret", language)]

        if slot == "unknown":

            return [
                safe_candidate("clarify", language),
                safe_candidate("unknown", language)
            ]

        value_map = self.build_value_map(evidence)

        templates = self.get_templates(
            slot,
            state
        )

        retrieved_ids = {
            item.get("record_id", item.get("id"))
            for item in evidence.get("phrases", [])
        }

        candidates = []
        seen = set()

        for template in templates:

            raw = template["reply_template"]

            try:
                placeholders = extract_placeholders(raw)
            except ValueError:
                continue

            required = set(
                template.get("required_facts", [])
                + template.get("required_context_slots", [])
                + placeholders
            )

            if any(
                key not in value_map
                for key in required
            ):
                continue

            required_context = template.get(
                "required_context_slots", []
            )

            if any(
                value_map[key]["source"] != "advance_context"
                for key in required_context
            ):
                continue

            # Only reviewed fixed templates are allowed.
            if not placeholders:

                if required:
                    continue

                if not is_safe_fixed_template(
                    scenario=state.get("scenario"),
                    slot=slot,
                    language=language,
                    text=raw,
                    sensitivity=template.get("sensitivity")
                ):
                    continue

                text = raw.strip()

                if not text or text.casefold() in seen:
                    continue

                seen.add(text.casefold())

                candidates.append(
                    make_candidate(
                        text=text,
                        slot=slot,
                        language=language,
                        source="safe_fixed_template",
                        evidence_ids=[],
                        sensitivity="L0",
                        confidence=1.0,
                        template_id=template["id"],
                        template=raw,
                        used_values={},
                        scenario=state.get("scenario"),
                        partner_role=state.get("partner_role"),
                        retrieved=(
                            template["id"] in retrieved_ids
                        ),
                        context_match=False
                    )
                )

                continue

            values = {
                key: value_map[key]["value"]
                for key in placeholders
            }

            try:
                text = raw.format(**values)
            except (KeyError, ValueError, TypeError):
                continue

            text = text.strip()

            if not text or text.casefold() in seen:
                continue

            used = [
                value_map[key]
                for key in required
            ]

            evidence_ids = sorted({
                eid
                for fact in used
                for eid in fact["evidence_ids"]
            })

            sensitivity = max(
                [template.get("sensitivity", "L0")]
                + [
                    fact["sensitivity"]
                    for fact in used
                ],
                key=lambda level: SENSITIVITY_RANK[level]
            )

            if sensitivity == "L3":
                continue

            confidence = min(
                fact.get("confidence", 0.5)
                for fact in used
            )

            seen.add(text.casefold())

            candidates.append(
                make_candidate(
                    text=text,
                    slot=slot,
                    language=language,
                    source="grounded_template",
                    evidence_ids=evidence_ids,
                    sensitivity=sensitivity,
                    confidence=confidence,
                    template_id=template["id"],
                    template=raw,
                    used_values=values,
                    retrieved=(
                        template["id"] in retrieved_ids
                    ),
                    context_match=any(
                        fact["source"] == "advance_context"
                        for fact in used
                    )
                )
            )

        candidates.append(
            safe_candidate("clarify", language)
        )

        candidates.append(
            safe_candidate("unknown", language)
        )

        return candidates


if __name__ == "__main__":

    from .retrieval import EvidenceRetriever

    state = {
        "user_id": "usr_demo_001",
        "scenario": "hospital_opd",
        "partner_role": "doctor",
        "language": "en"
    }

    evidence = EvidenceRetriever().retrieve(
        "Do you have drug allergies?",
        "allergy",
        state
    )

    candidates = CandidateGenerator().generate(
        "allergy",
        evidence,
        state
    )

    for candidate in candidates:
        print(candidate["text"])

    assert any(
        "penicillin" in item["text"].lower()
        for item in candidates
    )

    print("Candidate generation smoke tests passed.")
