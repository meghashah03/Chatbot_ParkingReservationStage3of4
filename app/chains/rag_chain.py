import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import openai
from dotenv import load_dotenv

from app.retriever.vector_store import Document, get_retriever

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
OPENAI_TEMPERATURE = float(os.getenv("OPENAI_TEMPERATURE", "0.2"))


@dataclass
class RagResponse:
    answer: str
    source_documents: List[Document]
    metadata: Optional[Dict[str, Any]] = None


def get_openai_client() -> openai.OpenAI:
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is required to build the RAG chain")
    return openai.OpenAI(api_key=OPENAI_API_KEY)


def build_prompt(question: str, documents: List[Document]) -> str:
    context = "\n\n".join(doc.page_content for doc in documents)
    return (
        "You are an intelligent parking lot assistant. Use the context below to answer the user's question. "
        "If the answer is not in the context, say you do not have enough information.\n\n"
        f"Context:\n{context}\n\n"
        f"User question: {question}\n\n"
        "Answer:" 
    )


def answer_question(question: str, k: int = 4) -> RagResponse:
    retriever = get_retriever(k=k)
    source_documents = retriever.get_relevant_documents(question)
    prompt = build_prompt(question, source_documents)

    client = get_openai_client()
    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {"role": "system", "content": "You are a parking reservation assistant."},
            {"role": "user", "content": prompt},
        ],
        temperature=OPENAI_TEMPERATURE,
    )

    if isinstance(response, dict):
        answer = response["choices"][0]["message"]["content"].strip()
    else:
        choice = response.choices[0]
        if isinstance(choice, dict):
            answer = choice["message"]["content"].strip()
        else:
            message = getattr(choice, "message", None)
            if isinstance(message, dict):
                answer = message["content"].strip()
            else:
                answer = getattr(message, "content").strip()

    return RagResponse(answer=answer, source_documents=source_documents, metadata={"query": question})


if __name__ == "__main__":
    sample_question = "What are the parking working hours and pricing details?"
    result = answer_question(sample_question)
    print("Answer:", result.answer)
    print("Found documents:", len(result.source_documents))
    for doc in result.source_documents:
        print("---")
        print(doc.page_content[:300])
