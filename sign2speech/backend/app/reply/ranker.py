
from ..memory.embeddings import get_embedder
from ..memory.persona_store import PersonaStore


RANKING_WEIGHTS = {
    "semantic": 0.35,
    "context": 0.25,
    "history": 0.20,
    "persona": 0.10,
    "brevity": 0.10
}


def clamp(value):

    return max(0.0, min(1.0, float(value)))


class ReplyRanker:

    def __init__(self, embedder=None):

        self.embedder = embedder or get_embedder()
        self.persona = PersonaStore()

    def history_score(self, candidate, evidence):

        records = evidence.get("history", [])

        relevant = [
            record
            for record in records
            if record.get("slot") == candidate.get("slot")
            and record.get("source") != "synthetic"
        ]

        if not relevant:
            return 0.5

        weights = [
            clamp(record.get("weight", 1.0) / 2.0)
            for record in relevant
        ]

        return sum(weights) / len(weights)

    def persona_score(self, candidate, guidance):

        text = candidate["text"]

        words = len(text.split())

        target = guidance.get("target_words", 12)

        length_score = clamp(
            1.0 - abs(words - target) / max(target, 1)
        )

        language_score = float(
            candidate.get("language")
            == guidance.get("language")
        )

        return (
            0.5 * length_score
            + 0.5 * language_score
        )

    def brevity_score(self, candidate):

        words = len(candidate["text"].split())

        if words <= 12:
            return 1.0

        return clamp(12.0 / words)

    def context_score(self, candidate, slot, state):

        score = 0.0

        if candidate.get("slot") == slot:
            score += 0.5

        if candidate.get("language") == state.get(
            "language", "en"
        ):
            score += 0.2

        if candidate.get("evidence_ids"):
            score += 0.2

        if candidate.get("context_match"):
            score += 0.1

        return clamp(score)

    def rank(
        self,
        question,
        candidates,
        evidence,
        slot,
        state
    ):

        candidates = [
            item for item in candidates
            if item.get("grounded") is True
        ]

        if not candidates:
            return []

        guidance = self.persona.get_style_guidance(
            state["user_id"]
        )

        query_vector = self.embedder.embed_query(
            question
        )

        texts = [
            item["text"]
            for item in candidates
        ]

        vectors = self.embedder.embed_documents(
            texts
        )

        ranked = []

        for candidate, vector in zip(
            candidates,
            vectors
        ):

            semantic = clamp(
                self.embedder.similarity(
                    query_vector,
                    vector
                )
            )

            components = {

                "semantic": semantic,

                "context": self.context_score(
                    candidate,
                    slot,
                    state
                ),

                "history": self.history_score(
                    candidate,
                    evidence
                ),

                "persona": self.persona_score(
                    candidate,
                    guidance
                ),

                "brevity": self.brevity_score(
                    candidate
                )
            }

            score = sum(
                RANKING_WEIGHTS[key] * value
                for key, value in components.items()
            )

            confidence = clamp(
                candidate.get("confidence", 0.5)
            )

            score *= 0.8 + 0.2 * confidence

            if candidate.get("source") == "safe_fallback":
                score *= 0.6

            ranked.append({
                **candidate,
                "score": round(score, 4),
                "score_breakdown": {
                    key: round(value, 4)
                    for key, value in components.items()
                }
            })

        ranked.sort(
            key=lambda item: item["score"],
            reverse=True
        )

        return ranked


if __name__ == "__main__":

    from .retrieval import EvidenceRetriever
    from .candidates import CandidateGenerator
    from .grounding import GroundingValidator

    question = "Do you have drug allergies?"

    state = {
        "user_id": "usr_demo_001",
        "scenario": "hospital_opd",
        "partner_role": "doctor",
        "language": "en"
    }

    slot = "allergy"

    evidence = EvidenceRetriever().retrieve(
        question,
        slot,
        state
    )

    candidates = CandidateGenerator().generate(
        slot,
        evidence,
        state
    )

    accepted, rejected = (
        GroundingValidator().filter_candidates(
            candidates,
            evidence
        )
    )

    ranked = ReplyRanker().rank(
        question,
        accepted,
        evidence,
        slot,
        state
    )

    print("\nRanked replies:")

    for index, candidate in enumerate(
        ranked[:5],
        start=1
    ):

        print(
            index,
            candidate["text"],
            "Score:",
            candidate["score"]
        )

    assert ranked

    assert "penicillin" in ranked[0]["text"].lower()

    print("\nRanking smoke tests passed.")
