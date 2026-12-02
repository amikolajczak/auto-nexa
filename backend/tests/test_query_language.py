import pytest

from app.rag.query_language import QueryLanguage, detect_query_language


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("How long do I have to edit a listing?", "en"),
        ("can I change the price", "en"),
        ("Ile mam czasu na edycję ogłoszenia?", "pl"),
        ("czy moge zmienic cene", "pl"),  # Polish without diacritics
        ("Jak wystawić ofertę", "pl"),
    ],
)
def test_detects_supported_languages(text: str, expected: str) -> None:
    assert detect_query_language(text) == QueryLanguage(language=expected)  # type: ignore[arg-type]


@pytest.mark.parametrize("text", ["Audi A4 2015", "VIN?", "ok"])
def test_short_language_neutral_text_gives_no_signal(text: str) -> None:
    assert detect_query_language(text) == QueryLanguage(language=None)


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Wie lange kann ich eine Anzeige bearbeiten?", "de"),
        ("Combien de temps pour modifier une annonce ?", "fr"),
        ("Скільки часу я маю на редагування оголошення?", "uk"),
    ],
)
def test_other_languages_are_reported_as_unsupported(text: str, code: str) -> None:
    assert detect_query_language(text) == QueryLanguage(language=None, unsupported=code)
