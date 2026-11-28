import json
import re
import hashlib
import unicodedata
from collections import defaultdict

import chromadb
from rank_bm25 import BM25Okapi

from .db import transaction, RUNTIME_DIR
from .embeddings import get_embedder
from .history_log import HistoryLog


def tokenize(text):

    text = unicodedata.normalize(
        "NFC", text
    ).casefold()

    # Preserve combining marks in Kannada and Hindi.
    tokens = []
    current = []

    for char in text:

        category = unicodedata.category(char)

        if category[0] in {"L", "M", "N"}:
            current.append(char)

        elif current:
            tokens.append("".join(current))
            current = []

    if current:
        tokens.append("".join(current))

    return tokens


def rrf_fuse(*ranked_lists, k=60, top_k=10):

    if k <= 0:
        raise ValueError("RRF k must be positive")

    scores = defaultdict(float)
    documents = {}

    for ranked_list in ranked_lists:

        seen = set()

        for rank, item in enumerate(
            ranked_list, start=1
        ):

            item_id = item["id"]

            if item_id in seen:
                continue

            seen.add(item_id)

            scores[item_id] += 1.0 / (k + rank)

            documents.setdefault(
                item_id, dict(item)
            )

    ordered = sorted(
        scores,
        key=lambda item_id: (
            -scores[item_id], item_id
        )
    )

    return [
        {
            **documents[item_id],
            "rrf_score": scores[item_id]
        }
        for item_id in ordered[:top_k]
    ]


def deserialize_phrase(row):

    phrase = dict(row)

    phrase["required_facts"] = json.loads(
        phrase["required_facts"] or "[]"
    )

    phrase["required_context_slots"] = json.loads(
        phrase["required_context_slots"] or "[]"
    )

    phrase["needs_confirm"] = bool(
        phrase["needs_confirm"]
    )

    phrase["kind"] = "phrase"

    return phrase


class VectorStore:

    def __init__(self):

        self.embedder = get_embedder()

        path = RUNTIME_DIR / "chroma"

        path.mkdir(
            parents=True,
            exist_ok=True
        )

        self.client = chromadb.PersistentClient(
            path=str(path)
        )

        model_hash = hashlib.sha256(
            self.embedder.model_name.encode()
        ).hexdigest()[:12]

        self.collection = (
            self.client.get_or_create_collection(
                name=f"sign2speech_{model_hash}",
                metadata={"hnsw:space": "cosine"}
            )
        )

    def _get_phrases(
        self,
        scenario=None,
        partner_role=None
    ):

        query = """
            SELECT * FROM phrase_packs
            WHERE 1 = 1
        """

        params = []

        if scenario:

            query += " AND scenario = ?"
            params.append(scenario)

        if partner_role:

            query += """
                AND (
                    partner_role = ?
                    OR partner_role IS NULL
                )
            """

            params.append(partner_role)

        with transaction() as conn:

            rows = conn.execute(
                query, params
            ).fetchall()

        return [
            deserialize_phrase(row)
            for row in rows
        ]

    def _index_id(self, record):

        if record["kind"] == "phrase":
            return f"phrase:{record['id']}"

        return (
            f"history:{record['user_id']}:"
            f"{record['id']}"
        )

    def _fingerprint(self, record):

        return hashlib.sha256(
            record["question"].encode("utf-8")
        ).hexdigest()

    def index_records(self, records, batch_size=64):

        indexed = 0

        for start in range(
            0, len(records), batch_size
        ):

            batch = records[
                start:start + batch_size
            ]

            batch = [
                record for record in batch
                if record.get("question", "").strip()
            ]

            if not batch:
                continue

            ids = [
                self._index_id(record)
                for record in batch
            ]

            existing = self.collection.get(
                ids=ids,
                include=["metadatas"]
            )

            fingerprints = {
                item_id: metadata.get("fingerprint")
                for item_id, metadata in zip(
                    existing["ids"],
                    existing["metadatas"]
                )
            }

            pending = [
                record for record in batch
                if fingerprints.get(
                    self._index_id(record)
                ) != self._fingerprint(record)
            ]

            if not pending:
                continue

            texts = [
                record["question"]
                for record in pending
            ]

            vectors = self.embedder.embed_documents(
                texts
            )

            self.collection.upsert(
                ids=[
                    self._index_id(record)
                    for record in pending
                ],
                embeddings=vectors,
                documents=texts,
                metadatas=[
                    {
                        "kind": record["kind"],
                        "record_id": record["id"],
                        "user_id": record.get(
                            "user_id", "shared"
                        ),
                        "scenario": record.get(
                            "scenario"
                        ) or "",
                        "language": record.get(
                            "language", "en"
                        ),
                        "fingerprint": self._fingerprint(
                            record
                        )
                    }
                    for record in pending
                ]
            )

            indexed += len(pending)

        return indexed

    def index_phrase_packs(self):

        records = self._get_phrases()

        return self.index_records(records)

    def index_user_history(
        self,
        user_id,
        scenario,
        partner_role=None,
        context_id=None
    ):

        history = HistoryLog()

        records = history.retrieval_records(
            user_id=user_id,
            scenario=scenario,
            partner_role=partner_role,
            context_id=context_id
        )

        # Only index explicitly eligible, low-sensitivity
        # historical questions in the persistent vector DB.
        records = [
            {
                **record,
                "kind": "history"
            }
            for record in records
            if record["sensitivity"] == "L0"
            and not record["context_id"]
        ]

        return self.index_records(records)

    def dense_search(
        self,
        query,
        records,
        top_k=20
    ):

        if not records or not query.strip():
            return []

        mapping = {
            self._index_id(record): record
            for record in records
        }

        result = self.collection.query(
            query_embeddings=[
                self.embedder.embed_query(query)
            ],
            n_results=min(top_k, len(mapping)),
            where={
                "record_id": {
                    "$in": [
                        record["id"]
                        for record in records
                    ]
                }
            },
            include=["distances"]
        )

        output = []

        for item_id, distance in zip(
            result["ids"][0],
            result["distances"][0]
        ):

            if item_id not in mapping:
                continue

            output.append({
                **mapping[item_id],
                "id": item_id,
                "record_id": mapping[item_id]["id"],
                "dense_score": 1.0 - float(distance)
            })

        return output

    def sparse_search(
        self,
        query,
        records,
        top_k=20
    ):

        if not records:
            return []

        corpus = [
            tokenize(record["question"])
            for record in records
        ]

        query_tokens = tokenize(query)

        if not query_tokens or not any(corpus):
            return []

        bm25 = BM25Okapi(corpus)

        scores = bm25.get_scores(query_tokens)

        matching = [
            index
            for index, tokens in enumerate(corpus)
            if set(query_tokens).intersection(tokens)
        ]

        ordered = sorted(
            matching,
            key=lambda index: scores[index],
            reverse=True
        )

        return [
            {
                **records[index],
                "id": self._index_id(records[index]),
                "record_id": records[index]["id"],
                "bm25_score": float(scores[index])
            }
            for index in ordered[:top_k]
        ]

    def search(
        self,
        query,
        user_id,
        scenario,
        partner_role=None,
        language=None,
        context_id=None,
        top_k=10
    ):

        if not query.strip():
            return []

        phrases = self._get_phrases(
            scenario=scenario,
            partner_role=partner_role
        )

        history = HistoryLog().retrieval_records(
            user_id=user_id,
            scenario=scenario,
            partner_role=partner_role,
            context_id=context_id
        )

        # Historical replies are not treated as
        # authoritative personal facts.
        history = [
            {
                "id": record["id"],
                "user_id": record["user_id"],
                "question": record["question"],
                "scenario": record["scenario"],
                "partner_role": record["partner_role"],
                "language": record["language"],
                "slot": record["slot"],
                "dialogue_act": record["dialogue_act"],
                "evidence_ids": record["evidence_ids"],
                "sensitivity": record["sensitivity"],
                "weight": record["weight"],
                "kind": "history"
            }
            for record in history
            if record["sensitivity"] == "L0"
            and not record["context_id"]
        ]

        records = phrases + history

        if not records:
            return []

        self.index_records(records)

        dense = self.dense_search(
            query, records, top_k=20
        )

        sparse = self.sparse_search(
            query, records, top_k=20
        )

        fused = rrf_fuse(
            dense,
            sparse,
            k=60,
            top_k=max(top_k, 20)
        )

        # Prefer the requested language slightly,
        # while retaining multilingual matches.
        for record in fused:

            record["retrieval_score"] = (
                record["rrf_score"]
                + (
                    0.002
                    if language
                    and record.get("language") == language
                    else 0
                )
            )

        fused.sort(
            key=lambda record: (
                -record["retrieval_score"]
            )
        )

        return fused[:top_k]

    def delete_user_index(self, user_id):

        self.collection.delete(
            where={"user_id": user_id}
        )

    def stats(self):

        return {
            "indexed_documents": self.collection.count(),
            "model": self.embedder.model_name,
            "dimension": self.embedder.dimension
        }


if __name__ == "__main__":

    test_a = [
        {"id": "a"},
        {"id": "b"}
    ]

    test_b = [
        {"id": "b"},
        {"id": "c"}
    ]

    fused = rrf_fuse(test_a, test_b)

    assert fused[0]["id"] == "b"

    print("RRF smoke test passed!")

    store = VectorStore()

    print(json.dumps(
        store.stats(),
        indent=2
    ))

    print("\nVector store initialized successfully!")