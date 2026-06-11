import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import numpy as np
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

try:
    import pinecone
except Exception:
    pinecone = None

load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_ENV = os.getenv("PINECONE_ENV")
PINECONE_INDEX = os.getenv("PINECONE_INDEX", "parking-rag")
PINECONE_NAMESPACE = os.getenv("PINECONE_NAMESPACE", "parking-static")
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
DEFAULT_DOCUMENT_PATH = os.path.join(BASE_DIR, "data", "documents", "parking_info.txt")
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")


@dataclass
class Document:
    page_content: str
    metadata: Dict[str, Any]


def _is_pinecone_configured() -> bool:
    return bool(PINECONE_API_KEY and PINECONE_ENV)


def _can_use_pinecone() -> bool:
    return pinecone is not None and _is_pinecone_configured()


def get_embedding_model() -> SentenceTransformer:
    return SentenceTransformer(EMBEDDING_MODEL_NAME)


def init_pinecone() -> None:
    if not _is_pinecone_configured():
        raise RuntimeError("Missing Pinecone credentials. Set PINECONE_API_KEY and PINECONE_ENV.")
    pinecone.init(api_key=PINECONE_API_KEY, environment=PINECONE_ENV)


def load_documents(file_path: str = DEFAULT_DOCUMENT_PATH) -> List[Document]:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Vector store source file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as handle:
        text = handle.read().strip()

    if not text:
        return []

    chunks: List[str] = []
    current_lines: List[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            if current_lines:
                chunks.append(" ".join(current_lines))
                current_lines = []
            continue
        current_lines.append(stripped)

    if current_lines:
        chunks.append(" ".join(current_lines))

    return [Document(page_content=chunk, metadata={"source": os.path.basename(file_path)}) for chunk in chunks]


def _embed_texts(model: SentenceTransformer, texts: List[str]) -> List[List[float]]:
    vectors = model.encode(texts, convert_to_numpy=True)
    return [vector.astype(float).tolist() for vector in vectors]


class PineconeRetriever:
    def __init__(self, index, embedding_model: SentenceTransformer, k: int, namespace: str):
        self.index = index
        self.embedding_model = embedding_model
        self.k = k
        self.namespace = namespace

    def get_relevant_documents(self, query: str) -> List[Document]:
        query_vector = _embed_texts(self.embedding_model, [query])[0]
        response = self.index.query(
            vector=query_vector,
            top_k=self.k,
            namespace=self.namespace,
            include_metadata=True,
        )
        documents: List[Document] = []
        for match in response.get("matches", []):
            metadata = match.get("metadata", {})
            text = metadata.get("text") or metadata.get("page_content") or ""
            documents.append(Document(page_content=text, metadata=metadata))
        return documents


def ensure_index(index_name: str = PINECONE_INDEX, vector_dim: Optional[int] = None) -> None:
    init_pinecone()
    existing_indexes = pinecone.list_indexes()
    if index_name not in existing_indexes:
        if vector_dim is None:
            raise ValueError("vector_dim is required when creating a new Pinecone index.")
        pinecone.create_index(name=index_name, dimension=vector_dim, metric="cosine")


def create_vector_store(
    file_path: str = DEFAULT_DOCUMENT_PATH,
    index_name: str = PINECONE_INDEX,
    namespace: str = PINECONE_NAMESPACE,
) -> None:
    documents = load_documents(file_path)
    if not documents:
        return

    embedding_model = get_embedding_model()
    if _can_use_pinecone():
        vectors = _embed_texts(embedding_model, [doc.page_content for doc in documents])
        ensure_index(index_name=index_name, vector_dim=embedding_model.get_sentence_embedding_dimension())
        index = pinecone.Index(index_name)

        upsert_data = [
            (str(i), vectors[i], {"text": documents[i].page_content, **documents[i].metadata})
            for i in range(len(documents))
        ]
        index.upsert(vectors=upsert_data, namespace=namespace)
    else:
        print("Pinecone is not available; vector store creation will use in-memory retrieval.")


def get_retriever(
    index_name: str = PINECONE_INDEX,
    namespace: str = PINECONE_NAMESPACE,
    k: int = 4,
) -> Any:
    embedding_model = get_embedding_model()
    if _can_use_pinecone():
        init_pinecone()
        index = pinecone.Index(index_name)
        return PineconeRetriever(index=index, embedding_model=embedding_model, k=k, namespace=namespace)

    documents = load_documents()
    return InMemoryRetriever(documents=documents, embedding_model=embedding_model, k=k)


class InMemoryRetriever:
    def __init__(self, documents: List[Document], embedding_model: SentenceTransformer, k: int):
        self.documents = documents
        self.embedding_model = embedding_model
        self.k = k
        self.document_vectors = _embed_texts(embedding_model, [doc.page_content for doc in documents])

    def get_relevant_documents(self, query: str) -> List[Document]:
        query_vector = _embed_texts(self.embedding_model, [query])[0]
        similarities = [float(np.dot(query_vector, vec) / (np.linalg.norm(query_vector) * np.linalg.norm(vec) + 1e-9)) for vec in self.document_vectors]
        ranked = sorted(enumerate(similarities), key=lambda item: item[1], reverse=True)
        return [self.documents[i] for i, _ in ranked[: self.k]]


if __name__ == "__main__":
    create_vector_store()
    print(f"Vector store initialized in Pinecone index '{PINECONE_INDEX}' namespace '{PINECONE_NAMESPACE}'.")
