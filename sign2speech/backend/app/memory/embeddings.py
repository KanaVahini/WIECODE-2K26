import os
from functools import lru_cache
import numpy as np


MODEL_NAME = os.getenv(
    "SIGN2SPEECH_EMBEDDING_MODEL",
    "intfloat/multilingual-e5-small"
)

DEVICE = os.getenv(
    "SIGN2SPEECH_EMBEDDING_DEVICE",
    "cpu"
)


class MultilingualEmbeddings:

    def __init__(
        self,
        model_name=MODEL_NAME,
        device=DEVICE
    ):

        from sentence_transformers import SentenceTransformer

        self.model_name = model_name

        self.model = SentenceTransformer(
            model_name,
            device=device,
            trust_remote_code=False
        )

        self.dimension = self.model.get_embedding_dimension()

    def embed_documents(self, texts, batch_size=32):

        if not texts:
            return []

        passages = [
            f"passage: {text.strip()}"
            for text in texts
        ]

        embeddings = self.model.encode(
            passages,
            batch_size=batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False
        )

        return embeddings.astype(
            np.float32
        ).tolist()

    def embed_query(self, text):

        if not text.strip():
            raise ValueError("Query cannot be empty")

        embedding = self.model.encode(
            [f"query: {text.strip()}"],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False
        )

        return embedding[0].astype(
            np.float32
        ).tolist()

    def similarity(self, vector_a, vector_b):

        a = np.asarray(vector_a, dtype=np.float32)
        b = np.asarray(vector_b, dtype=np.float32)

        denominator = (
            np.linalg.norm(a) * np.linalg.norm(b)
        )

        if denominator == 0:
            return 0.0

        return float(np.dot(a, b) / denominator)


@lru_cache(maxsize=1)
def get_embedder():

    return MultilingualEmbeddings()


if __name__ == "__main__":

    print("Loading multilingual embedding model...")

    embedder = get_embedder()

    print("Model:", embedder.model_name)
    print("Embedding dimension:", embedder.dimension)

    query = "Are you allergic to any medicine?"

    documents = [
        "Do you have drug allergies?",
        "What is your bank account type?",
        "ನಿಮಗೆ ಔಷಧಿಗಳ ಅಲರ್ಜಿ ಇದೆಯೇ?",
        "क्या आपको किसी दवा से एलर्जी है?"
    ]

    query_vector = embedder.embed_query(query)

    document_vectors = embedder.embed_documents(
        documents
    )

    results = []

    for text, vector in zip(
        documents, document_vectors
    ):

        score = embedder.similarity(
            query_vector, vector
        )

        results.append((text, score))

    results.sort(
        key=lambda item: item[1],
        reverse=True
    )

    print("\nSemantic similarity results:")

    for text, score in results:
        print(f"{score:.4f} | {text}")

    assert len(query_vector) == embedder.dimension
    assert len(document_vectors) == 4

    assert (
        embedder.similarity(
            query_vector, document_vectors[0]
        )
        >
        embedder.similarity(
            query_vector, document_vectors[1]
        )
    )

    print("\nEmbedding smoke tests passed!")