from app.rag.ingest import chunk_markdown


def test_chunk_markdown_keeps_headings():
    text = "# Title\n\nHello world.\n\n## Section\n\nMore text here."
    chunks = chunk_markdown(text, max_chars=500)
    assert chunks
    assert any(h == "Title" or h == "Section" for h, _ in chunks)
