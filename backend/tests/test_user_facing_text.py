from app.llm.claude_client import user_facing_text


def test_unwraps_router_json_string():
    raw = (
        '{\n  "intent": "knowledge_rag",\n'
        '  "assistant_message": "Oto FAQ o wystawianiu.",\n'
        '  "listing_draft": null,\n'
        '  "missing_fields": [],\n'
        '  "filters": null\n}'
    )
    assert user_facing_text(raw) == "Oto FAQ o wystawianiu."


def test_plain_text_passthrough():
    assert user_facing_text("Zwykła odpowiedź") == "Zwykła odpowiedź"


def test_dict_answer_preferred():
    assert user_facing_text({"answer": "Z kontekstu", "cited": [1]}) == "Z kontekstu"
