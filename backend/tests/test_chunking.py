from app.rag.chunking import Chunk, chunk_markdown, embedding_text


def test_sections_become_chunks_with_their_heading() -> None:
    text = "# Title\n\nIntro.\n\n## Section\n\nMore text here."

    assert chunk_markdown(text) == [Chunk("Title", "Intro."), Chunk("Section", "More text here.")]


def test_long_section_splits_on_sentences_without_cutting_words() -> None:
    sentences = [f"Sentence number {i} explains one rule of the service." for i in range(12)]
    text = "## Rules\n\n" + " ".join(sentences)

    chunks = chunk_markdown(text, max_chars=200)

    assert len(chunks) > 1
    assert all(len(chunk.content) <= 200 for chunk in chunks)
    for sentence in sentences:  # every sentence survives intact in some chunk
        assert any(sentence in chunk.content for chunk in chunks)
    # consecutive chunks share a sentence, so content at the boundary is not lost
    first_of_second = chunks[1].content.split(". ")[0] + "."
    assert first_of_second in chunks[0].content


def test_oversized_sentence_falls_back_to_word_boundaries() -> None:
    words = " ".join(f"word{i}" for i in range(100))

    chunks = chunk_markdown(f"## Long\n\n{words}", max_chars=120)

    assert all(len(chunk.content) <= 120 for chunk in chunks)
    tokens = [token for chunk in chunks for token in chunk.content.split()]
    assert set(tokens) == {f"word{i}" for i in range(100)}  # every word intact, none split


def test_embedding_text_carries_document_and_section_context() -> None:
    chunk = Chunk("How long do I have to edit a listing?", "You have 30 days from publication.")

    assert embedding_text("FAQ — sellers", chunk) == (
        "FAQ — sellers > How long do I have to edit a listing?\n\nYou have 30 days from publication."
    )
    assert embedding_text("Terms", Chunk("Terms", "Intro.")) == "Terms\n\nIntro."
