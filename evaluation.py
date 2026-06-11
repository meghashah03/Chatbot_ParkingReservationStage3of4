import json
import os
from dataclasses import dataclass
from time import perf_counter
from typing import Dict, List

EVALUATION_REPORT_PATH = os.path.join(os.path.dirname(__file__), "evaluation_report.json")


@dataclass
class EvaluationSample:
    query: str
    expected_tokens: List[str]


SAMPLES = [
    EvaluationSample(
        query="What are the parking working hours?",
        expected_tokens=["working hours", "24/7"],
    ),
    EvaluationSample(
        query="How much does parking cost per hour?",
        expected_tokens=["$5", "per hour"],
    ),
    EvaluationSample(
        query="What services are available at the parking lot?",
        expected_tokens=["CCTV surveillance", "EV charging", "Security guards"],
    ),
    EvaluationSample(
        query="How long can I reserve a parking spot?",
        expected_tokens=["maximum of 48 hours", "48 hours"],
    ),
]


def _matches_expected(text: str, expected_tokens: List[str]) -> bool:
    lowered = text.lower()
    return all(token.lower() in lowered for token in expected_tokens)


def evaluate_retriever(retriever, samples: List[EvaluationSample], k: int = 4) -> List[Dict]:
    results = []
    for sample in samples:
        start = perf_counter()
        docs = retriever.get_relevant_documents(sample.query)
        elapsed_ms = (perf_counter() - start) * 1000

        relevant_docs = [doc for doc in docs if _matches_expected(doc.page_content, sample.expected_tokens)]
        recall_at_k = 1.0 if relevant_docs else 0.0
        precision_at_k = len(relevant_docs) / len(docs) if docs else 0.0

        results.append(
            {
                "query": sample.query,
                "expected_tokens": sample.expected_tokens,
                "retrieved_documents": len(docs),
                "relevant_documents": len(relevant_docs),
                "recall_at_k": recall_at_k,
                "precision_at_k": round(precision_at_k, 3),
                "latency_ms": round(elapsed_ms, 2),
                "top_documents": [doc.page_content for doc in docs[:3]],
            }
        )
    return results


def summarize_metrics(results: List[Dict]) -> Dict:
    total = len(results)
    if total == 0:
        return {
            "total_queries": 0,
            "average_latency_ms": 0.0,
            "average_recall_at_k": 0.0,
            "average_precision_at_k": 0.0,
        }

    return {
        "total_queries": total,
        "average_latency_ms": round(sum(item["latency_ms"] for item in results) / total, 2),
        "average_recall_at_k": round(sum(item["recall_at_k"] for item in results) / total, 3),
        "average_precision_at_k": round(sum(item["precision_at_k"] for item in results) / total, 3),
    }


def generate_report(results: List[Dict], path: str = EVALUATION_REPORT_PATH) -> None:
    payload = {
        "summary": summarize_metrics(results),
        "details": results,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def main() -> None:
    try:
        from app.retriever.vector_store import create_vector_store, get_retriever
    except ImportError as exc:
        print(
            "Unable to import the vector store dependencies. "
            "Please ensure your environment has the required LangChain/Pinecone packages installed."
        )
        raise exc

    print("Bootstrapping the vector store for evaluation...")
    create_vector_store()
    retriever = get_retriever(k=4)

    print("Running retrieval evaluation...")
    results = evaluate_retriever(retriever, SAMPLES, k=4)
    report = summarize_metrics(results)

    print("Evaluation summary:")
    print(json.dumps(report, indent=2))
    generate_report(results)
    print(f"Saved evaluation report to {EVALUATION_REPORT_PATH}")


if __name__ == "__main__":
    main()
