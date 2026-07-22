from __future__ import annotations

from dataclasses import dataclass

from bolgrot.engine import Phase, State, legal_actions, player_action

from .base import Strategy, register_strategy


@dataclass(frozen=True)
class Candidate:
    first_action: dict[str, object]
    score: tuple[int, int, int, int, int]


class TurnSearchStrategy(Strategy):
    id = "turn_search"
    name = "Turn search"

    def choose_action(self, state: State) -> dict[str, object]:
        if state.phase != Phase.PLAYER:
            return {"kind": "pass"}

        best: Candidate | None = None
        seen: set[tuple[object, ...]] = set()

        def dfs(current: State, first_action: dict[str, object] | None, depth: int) -> None:
            nonlocal best
            key = state_key(current)
            if key in seen:
                return
            seen.add(key)

            if current.phase != Phase.PLAYER or current.ap <= 0:
                consider(current, first_action, depth)
                return

            for action in ui_actions(current):
                next_state = player_action(current, action)
                if next_state.phase == Phase.LOST:
                    continue
                if action["kind"] == "pass":
                    consider(next_state, first_action or action, depth)
                    continue
                dfs(next_state, first_action or action, depth + 1)

        def consider(candidate_state: State, first_action: dict[str, object] | None, depth: int) -> None:
            nonlocal best
            if first_action is None:
                return
            candidate = Candidate(first_action=first_action, score=score_terminal_state(candidate_state, depth))
            if best is None or candidate.score > best.score:
                best = candidate

        dfs(state, None, 0)
        return best.first_action if best is not None else {"kind": "pass"}


def ui_actions(state: State) -> list[dict[str, object]]:
    actions: list[dict[str, object]] = []
    for action in legal_actions(state):
        if action["kind"] == "pass":
            actions.append(action)
        elif action["spell"] == "step" or (action["spell"] == "dash" and action["distance"] == 2):
            actions.append(action)
    return actions


def score_terminal_state(state: State, depth: int) -> tuple[int, int, int, int, int]:
    return (
        -len(state.fires),
        -depth,
        closest_fire_distance(state),
        mobility(state),
        state.ap,
    )


def closest_fire_distance(state: State) -> int:
    if not state.fires:
        return 10_000
    px, py = state.player_pos
    return min(abs(px - fx) + abs(py - fy) for fx, fy in state.fires)


def mobility(state: State) -> int:
    return sum(1 for action in ui_actions(state) if action["kind"] != "pass")


def state_key(state: State) -> tuple[object, ...]:
    return (
        state.player_pos,
        tuple(sorted(state.fires)),
        tuple(state.pending_spawns),
        state.ap,
        tuple(sorted(state.spell_uses)),
    )


register_strategy(TurnSearchStrategy())
