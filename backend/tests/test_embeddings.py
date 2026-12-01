import math

from app.rag.embeddings import _local_embedding


def test_local_embeddings_are_finite_unit_vectors() -> None:
    vectors = [_local_embedding(f"chunk {i}", 1536) for i in range(500)]

    for vec in vectors:
        assert all(math.isfinite(x) for x in vec)
        assert math.isclose(math.fsum(x * x for x in vec), 1.0, rel_tol=1e-4)
    assert _local_embedding("same text", 64) == _local_embedding("same text", 64)
