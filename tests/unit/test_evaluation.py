import json
import sys
from pathlib import Path
from typing import List

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT_DIR))

from evaluation import EvaluationSample, evaluate_retriever, summarize_metrics


class DummyDoc:
    def __init__(self, content: str):
        self.page_content = content


class DummyRetriever:
    def __init__(self, documents: List[DummyDoc]):
        self.documents = documents

    def get_relevant_documents(self, query: str) -> List[DummyDoc]:
        return self.documents


def test_summarize_metrics_returns_correct_averages():
    results = [
        {"latency_ms": 20.0, "recall_at_k": 1.0, "precision_at_k": 1.0},
        {"latency_ms": 30.0, "recall_at_k": 0.0, "precision_at_k": 0.0},
    ]

    summary = summarize_metrics(results)

    assert summary["total_queries"] == 2
    assert summary["average_latency_ms"] == 25.0
    assert summary["average_recall_at_k"] == 0.5
    assert summary["average_precision_at_k"] == 0.5


def test_evaluate_retriever_matches_expected_tokens():
    sample = EvaluationSample(
        query="How much does parking cost?",
        expected_tokens=["$5 per hour"],
    )
    retriever = DummyRetriever([
        DummyDoc("Parking costs: - $5 per hour - $20 per day"),
        DummyDoc("Working hours are 24/7."),
    ])

    results = evaluate_retriever(retriever, [sample], k=2)

    assert len(results) == 1
    assert results[0]["retrieved_documents"] == 2
    assert results[0]["relevant_documents"] == 1
    assert results[0]["recall_at_k"] == 1.0
    assert results[0]["precision_at_k"] == 0.5
    assert results[0]["latency_ms"] >= 0.0
