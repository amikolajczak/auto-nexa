from asyncio import run

from app.domain.enums import Fuel
from app.llm.contracts import ChatTurn, Intent
from app.llm.offline import OfflineCopilotModel

model = OfflineCopilotModel()


def test_classifies_by_keywords_and_keeps_an_ongoing_sell_conversation() -> None:
    assert run(model.classify("Sprzedam Seat Altea", [], "pl")) is Intent.SELL
    assert run(model.classify("Looking to buy petrol", [], "en")) is Intent.BUY
    assert run(model.classify("How long do I have to edit a listing?", [], "en")) is Intent.KNOWLEDGE
    history = [ChatTurn("user", "Selling a Seat"), ChatTurn("assistant", "Model?")]
    assert run(model.classify("Leon", history, "en")) is Intent.SELL
    assert run(model.classify("hello", [], "en")) is Intent.OTHER


def test_extracts_listing_facts_from_the_message() -> None:
    facts = run(model.extract_listing("Sprzedam Seat Altea 2012, 180 tys km, diesel, 19 tys", [], {}, "", "pl"))

    assert (facts.make, facts.model, facts.year, facts.mileage, facts.fuel, facts.price) == (
        "Seat",
        "Altea",
        2012,
        180_000,
        Fuel.DIESEL,
        19_000,
    )


def test_extracts_search_filters() -> None:
    filters = run(model.extract_filters("Kupię do 100 tys od 2020 benzyna", [], "", "pl"))

    assert (filters.fuel, filters.price_max, filters.year_min) == (Fuel.PETROL, 100_000, 2020)


def test_answer_quotes_the_first_passage() -> None:
    answer = run(model.answer("q", "[1] FAQ — Edit\nYou have 30 days.\n\n[2] Terms\nOther.", "en"))

    assert answer == "Based on the docs [1]: You have 30 days."


def test_answer_passes_the_whole_text_to_a_streaming_sink() -> None:
    received: list[str] = []

    async def sink(text: str) -> None:
        received.append(text)

    answer = run(model.answer("q", "[1] FAQ — Edit\nYou have 30 days.", "en", on_text=sink))

    assert received == [answer]
