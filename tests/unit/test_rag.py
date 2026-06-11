import pytest

from app.chains import rag_chain


class DummyClient:
    class Chat:
        class Completions:
            @staticmethod
            def create(model, messages, temperature):
                return {"choices": [{"message": {"content": "This is a test answer."}}]}

        def __init__(self):
            self.completions = self.Completions()

    def __init__(self, api_key):
        self.chat = self.Chat()


class DummyRetriever:
    def get_relevant_documents(self, query):
        return []


def test_get_openai_client_requires_api_key(monkeypatch):
    monkeypatch.setattr(rag_chain, "OPENAI_API_KEY", "")
    with pytest.raises(RuntimeError):
        rag_chain.get_openai_client()


def test_answer_question_returns_rag_response(monkeypatch):
    monkeypatch.setattr(rag_chain, "OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(rag_chain, "get_retriever", lambda k: DummyRetriever())
    monkeypatch.setattr(rag_chain.openai, "OpenAI", DummyClient)

    response = rag_chain.answer_question("What are the parking rates?")

    assert response.answer == "This is a test answer."
    assert response.source_documents == []
