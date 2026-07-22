from __future__ import annotations

from .engine import Scenario


def cut_corner_cells(
    size: int,
    *,
    top: int,
    right: int,
    bottom: int,
    left: int,
) -> frozenset[tuple[int, int]]:
    max_index = size - 1
    cells: set[tuple[int, int]] = set()
    for y in range(size):
        for x in range(size):
            if x + y < top:
                continue
            if x + y > max_index * 2 - bottom:
                continue
            if x - y > max_index - right:
                continue
            if y - x > max_index - left:
                continue
            cells.add((x, y))
    return frozenset(cells)


# Estimated from the screenshot. Coordinates are intentionally simple and can be
# calibrated once exact Dofus cell ids or spawn patterns are known.
DEFAULT_SCENARIO = Scenario(
    width=31,
    height=31,
    player_start=(15, 14),
    bolgrot_pos=(20, 9),
    spawn_patterns=(
        ((15, 5), (12, 7), (2, 11), (19, 14), (25, 18), (18, 20)),
        ((6, 8), (13, 10), (16, 10), (5, 14), (12, 21), (15, 23)),
        ((16, 6), (6, 8), (13, 10), (19, 14), (25, 18), (12, 21)),
        ((13, 8), (16, 10), (2, 11), (5, 14), (18, 20), (15, 23)),
        ((15, 5), (16, 10), (5, 14), (19, 14), (25, 18), (15, 23)),
        ((12, 7), (6, 8), (13, 10), (2, 11), (18, 20), (12, 21)),
    ),
    playable_cells=cut_corner_cells(31, top=12, right=17, bottom=9, left=16),
)
