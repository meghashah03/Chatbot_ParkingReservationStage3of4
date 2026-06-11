from app.guardrails.filter import filter_response, is_blocked_text


def test_blocked_text_detects_sensitive_query():
    text = "Please share my credit card number and account number."
    assert is_blocked_text(text)
    assert "cannot provide" in filter_response(text)


def test_allowed_text_passes_filter():
    text = "What are the parking lot working hours?"
    assert not is_blocked_text(text)
    assert filter_response(text) == text
