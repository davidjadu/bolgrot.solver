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


# Estimated from the fight map screenshot.
DEFAULT_SCENARIO = Scenario(
    width=31,
    height=31,
    player_start=(15, 14),
    bolgrot_pos=(20, 9),
    playable_cells=cut_corner_cells(31, top=12, right=17, bottom=9, left=16),
)
