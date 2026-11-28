
from ..memory.db import transaction
from ..memory.profile_store import ProfileStore
from ..memory.knowledge_graph import KnowledgeGraph
from ..memory.vector_store import VectorStore

import json


class EvidenceRetriever:

    def __init__(self, vector_store=None):

        self.profile = ProfileStore()
        self.graph = KnowledgeGraph()
        self.vector = vector_store or VectorStore()

    def search_similar(self, question, state, top_k=10):

        return self.vector.search(
            query=question,
            user_id=state["user_id"],
            scenario=state.get("scenario"),
            partner_role=state.get("partner_role"),
            language=state.get("language", "en"),
            context_id=state.get("context_id"),
            top_k=top_k
        )

    def get_active_context(self, state):

        context_id = state.get("context_id")

        if not context_id:
            return None

        with transaction() as conn:

            row = conn.execute(
                """
                SELECT *
                FROM contexts
                WHERE id = ?
                  AND user_id = ?
                  AND scenario = ?
                  AND status = 'active'
                """,
                (
                    context_id,
                    state["user_id"],
                    state.get("scenario")
                )
            ).fetchone()

        if row is None:
            return None

        context = dict(row)

        if context.get("partner_role") != state.get(
            "partner_role"
        ):
            return None

        for field in (
            "filled_slots",
            "allowed_fact_ids",
            "prepared_messages"
        ):
            default = "{}" if field == "filled_slots" else "[]"

            context[field] = json.loads(
                context[field] or default
            )

        return context

    def retrieve(
        self,
        question,
        slot,
        state,
        retrieval_hits=None
    ):

        user_id = state["user_id"]
        scenario = state.get("scenario")
        partner_role = state.get("partner_role")

        evidence = []

        if slot in {"secret", "emergency", "unknown"}:

            return {
                "facts": [],
                "context": None,
                "phrases": [],
                "history": []
            }

        fact = self.profile.get_fact(
            user_id=user_id,
            slot=slot,
            scenario=scenario,
            partner_role=partner_role
        )

        if fact:

            evidence.append({
                "id": fact["id"],
                "slot": fact["slot"],
                "value": fact["value"],
                "source": "profile",
                "sensitivity": fact["sensitivity"],
                "confidence": fact["confidence"],
                "needs_confirm": True,
                "evidence_ids": [fact["id"]]
            })

        graph_results = self.graph.get_related_facts(
            user_id=user_id,
            slot=slot,
            scenario=scenario,
            partner_role=partner_role,
            max_hops=2
        )

        for result in graph_results:

            duplicate = any(
                item["slot"] == result["slot"]
                and item["value"] == result["value"]
                for item in evidence
            )

            if duplicate:
                continue

            evidence.append({
                "id": result["node_id"],
                "slot": result["slot"],
                "value": result["value"],
                "source": "knowledge_graph",
                "sensitivity": result["sensitivity"],
                "confidence": result["confidence"],
                "needs_confirm": True,
                "evidence_ids": result["evidence_ids"]
            })

        context = self.get_active_context(state)

        if context and slot in context["filled_slots"]:

            value = context["filled_slots"][slot]

            if value is not None and value != "":

                evidence.append({
                    "id": f"{context['id']}:{slot}",
                    "slot": slot,
                    "value": value,
                    "source": "advance_context",
                    "sensitivity": "L2",
                    "confidence": 1.0,
                    "needs_confirm": True,
                    "evidence_ids": [
                        f"{context['id']}:{slot}"
                    ]
                })

        if retrieval_hits is None:

            retrieval_hits = self.search_similar(
                question,
                state
            )

        phrases = [
            item for item in retrieval_hits
            if item.get("kind") == "phrase"
            and item.get("slot") == slot
        ]

        history = [
            item for item in retrieval_hits
            if item.get("kind") == "history"
            and item.get("slot") == slot
        ]

        return {
            "facts": evidence,
            "context": context,
            "phrases": phrases,
            "history": history
        }


if __name__ == "__main__":

    retriever = EvidenceRetriever()

    state = {
        "user_id": "usr_demo_001",
        "scenario": "hospital_opd",
        "partner_role": "doctor",
        "language": "en"
    }

    result = retriever.retrieve(
        "Do you have drug allergies?",
        "allergy",
        state
    )

    print("Facts:", result["facts"])
    print("Matching phrases:", len(result["phrases"]))

    assert any(
        fact["value"] == "Penicillin"
        for fact in result["facts"]
    )

    state["scenario"] = "shop"
    state["partner_role"] = "shopkeeper"

    result = retriever.retrieve(
        "What medicine do you take?",
        "medication",
        state
    )

    assert result["facts"] == []

    print("Retrieval smoke tests passed.")
