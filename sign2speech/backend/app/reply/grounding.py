import json
import re
from ..memory.db import transaction
from ..policy.fixed_templates import is_safe_fixed_template
import re

from .candidates import (
    SAFE_REPLIES,
    SENSITIVITY_RANK,
    extract_placeholders
)


class GroundingValidator:

    def validate(self, candidate, evidence):

        text = candidate.get("text", "").strip()

        if not text:
            return False, "empty_candidate"

        if candidate.get("sensitivity") not in {
            "L0", "L1", "L2"
        }:
            return False, "restricted_information"

        if not candidate.get("needs_confirm"):
            return False, "confirmation_required"

        if re.search(r"\{[^{}]+\}", text):
            return False, "unfilled_placeholder"

        if candidate.get("source") == "safe_fallback":

            language = candidate.get("language", "en")
            allowed = SAFE_REPLIES.get(language, {})

            if text != allowed.get(candidate.get("slot")):
                return False, "invalid_fallback"

            return True, "safe_fallback"

        if candidate.get("source") == "safe_fixed_template":

            if candidate.get("sensitivity") != "L0":
                return False, "invalid_fixed_sensitivity"

            if candidate.get("evidence_ids"):
                return False, "unexpected_fixed_evidence"

            if candidate.get("used_values"):
                return False, "unexpected_fixed_values"

            template_id = candidate.get("template_id")

            with transaction() as conn:

                row = conn.execute(
                    """
                    SELECT *
                    FROM phrase_packs
                    WHERE id = ?
                    """,
                    (template_id,)
                ).fetchone()

            if row is None:
                return False, "unknown_fixed_template"

            if (
                row["reply_template"] != text
                or candidate.get("template") != text
                or row["slot"] != candidate.get("slot")
                or row["language"] != candidate.get("language")
                or row["scenario"] != candidate.get("scenario")
                or row["partner_role"] != candidate.get("partner_role")
                or row["sensitivity"] != "L0"
            ):
                return False, "fixed_template_mismatch"

            if json.loads(row["required_facts"] or "[]"):
                return False, "fixed_template_requires_facts"

            if json.loads(row["required_context_slots"] or "[]"):
                return False, "fixed_template_requires_context"

            if not is_safe_fixed_template(
                scenario=row["scenario"],
                slot=row["slot"],
                language=row["language"],
                text=text,
                sensitivity=row["sensitivity"]
            ):
                return False, "fixed_template_not_allowed"

            return True, "verified_fixed_template"
        
        if candidate.get("source") != "grounded_template":
            return False, "unverified_source"

        facts = evidence.get("facts", [])

        available_ids = {
            eid
            for fact in facts
            for eid in fact.get("evidence_ids", [])
        }

        claimed_ids = set(
            candidate.get("evidence_ids", [])
        )

        if not claimed_ids:
            return False, "missing_evidence"

        if not claimed_ids.issubset(available_ids):
            return False, "invalid_evidence_reference"

        template_id = candidate.get("template_id")
        template = candidate.get("template", "")
        used_values = candidate.get("used_values", {})

        if not template_id or not template or not used_values:
            return False, "missing_template_metadata"

        # Verify the template against the stored phrase pack.
        

        with transaction() as conn:

            row = conn.execute(
                """
                SELECT reply_template, slot, language,
                       sensitivity
                FROM phrase_packs
                WHERE id = ?
                """,
                (template_id,)
            ).fetchone()

        if row is None:
            return False, "unknown_template"

        if (
            row["reply_template"] != template
            or row["slot"] != candidate.get("slot")
            or row["language"] != candidate.get("language")
        ):
            return False, "template_mismatch"

        try:

            placeholders = set(
                extract_placeholders(template)
            )

            if placeholders != set(used_values):
                return False, "placeholder_mismatch"

            reconstructed = template.format(
                **used_values
            ).strip()

        except (ValueError, KeyError, TypeError):
            return False, "invalid_template"

        if reconstructed != text:
            return False, "modified_candidate_text"

        required_sensitivity = SENSITIVITY_RANK[
            row["sensitivity"]
        ]

        for slot, value in used_values.items():

            matching = [
                fact
                for fact in facts
                if fact["slot"] == slot
                and fact["value"] == value
                and set(
                    fact.get("evidence_ids", [])
                ).issubset(claimed_ids)
                and fact.get("evidence_ids")
            ]

            if not matching:
                return False, f"unsupported_value:{slot}"

            for fact in matching:

                required_sensitivity = max(
                    required_sensitivity,
                    SENSITIVITY_RANK[
                        fact["sensitivity"]
                    ]
                )

        if (
            SENSITIVITY_RANK[candidate["sensitivity"]]
            < required_sensitivity
        ):
            return False, "sensitivity_downgrade"

        return True, "grounded"

    def filter_candidates(self, candidates, evidence):

        accepted = []
        rejected = []

        for candidate in candidates:

            valid, reason = self.validate(
                candidate,
                evidence
            )

            if valid:

                accepted.append({
                    **candidate,
                    "grounded": True
                })

            else:

                rejected.append({
                    "candidate_id": candidate.get("id"),
                    "reason": reason
                })

        return accepted, rejected


if __name__ == "__main__":

    from .retrieval import EvidenceRetriever
    from .candidates import CandidateGenerator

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

    validator = GroundingValidator()

    accepted, rejected = validator.filter_candidates(
        candidates,
        evidence
    )

    assert any(
        "penicillin" in item["text"].lower()
        for item in accepted
    )

    original = next(
        item for item in accepted
        if item["source"] == "grounded_template"
    )

    fake = {
        **original,
        "text": "I am allergic to Aspirin."
    }

    valid, reason = validator.validate(
        fake,
        evidence
    )

    print("Accepted candidates:", len(accepted))
    print("Rejected candidates:", len(rejected))
    print("Fabricated reply:", valid, reason)

    assert valid is False

    print("Grounding smoke tests passed.")
