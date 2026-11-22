from collections import defaultdict
from uuid import UUID


def reciprocal_rank_fusion(rankings: list[list[UUID]], limit: int) -> list[UUID]:
    """Equal-weight RRF (k=60), with rank-order tie breaks and one vote per list."""
    scores: dict[UUID, float] = defaultdict(float)
    positions = []
    for ranking in rankings:
        ranks = {item: rank for rank, item in enumerate(dict.fromkeys(ranking), 1)}
        positions.append(ranks)
        for item, rank in ranks.items():
            scores[item] += 1.0 / (60 + rank)
    return sorted(
        scores,
        key=lambda item: (
            -scores[item],
            *(ranks.get(item, float("inf")) for ranks in positions),
            item,
        ),
    )[:limit]
