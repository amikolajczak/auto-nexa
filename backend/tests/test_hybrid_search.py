from types import SimpleNamespace
from typing import cast

from app.models.document import DocumentChunk
from app.rag.retrieve import RRF_K, _reciprocal_rank_fusion


def _chunk(chunk_id: int) -> DocumentChunk:
    return cast(DocumentChunk, SimpleNamespace(id=chunk_id, embedding=[1.0, 0.0]))


def test_agreement_between_rankings_beats_a_single_first_place() -> None:
    a, b = _chunk(1), _chunk(2)
    # a is first in the vector ranking only; b is second there and first in the text ranking.
    fused = _reciprocal_rank_fusion([1.0, 0.0], [[a, b], [b]], top_k=2)

    assert [row.chunk.id for row in fused] == [2, 1]
    assert fused[0].score == 1 / (RRF_K + 2) + 1 / (RRF_K + 1)
    assert fused[1].score == 1 / (RRF_K + 1)


def test_chunk_found_by_one_list_only_is_kept_with_its_distance() -> None:
    only_text = cast(DocumentChunk, SimpleNamespace(id=9, embedding=[0.0, 1.0]))

    fused = _reciprocal_rank_fusion([1.0, 0.0], [[_chunk(1)], [only_text]], top_k=2)

    assert {row.chunk.id for row in fused} == {1, 9}
    assert next(row for row in fused if row.chunk.id == 9).distance == 1.0  # orthogonal vectors


def test_ties_are_broken_deterministically() -> None:
    fused = _reciprocal_rank_fusion([1.0, 0.0], [[_chunk(5)], [_chunk(4)]], top_k=2)

    assert [row.chunk.id for row in fused] == [4, 5]
