from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .engine import Phase, State, bolgrot_turn, legal_actions, player_action
from .strategies import STRATEGIES, Strategy, choose_strategy_action, list_strategies
from .strategies.rule_based import score_state


@dataclass(frozen=True)
class SolverResult:
    actions: tuple[dict[str, object], ...]
    states_explored: int
    status: str


def choose_rule_based_action(state: State) -> dict[str, object]:
    return STRATEGIES["rule"].choose_action(state)


def run_rule_based(state: State, max_steps: int = 200) -> SolverResult:
    actions: list[dict[str, object]] = []
    current = state
    explored = 0
    while current.phase not in (Phase.WON, Phase.LOST) and explored < max_steps:
        explored += 1
        if current.phase == Phase.BOLGROT:
            current = bolgrot_turn(current)
            continue
        action = choose_rule_based_action(current)
        actions.append(action)
        current = player_action(current, action)
    return SolverResult(tuple(actions), explored, current.phase.value)


def find_plan_bfs(state: State, max_depth: int = 8, max_nodes: int = 20_000) -> SolverResult:
    """Small exhaustive planner useful as a stronger deterministic baseline."""
    root = normalize_turn(state)
    queue = deque([(root, tuple())])
    seen = {state_key(root)}
    explored = 0

    while queue and explored < max_nodes:
        current, actions = queue.popleft()
        explored += 1
        if current.phase == Phase.WON:
            return SolverResult(actions, explored, "won")
        if current.phase == Phase.LOST or len(actions) >= max_depth:
            continue

        for action in legal_actions(current):
            next_state = normalize_turn(player_action(current, action))
            key = state_key(next_state)
            if key in seen:
                continue
            seen.add(key)
            queue.append((next_state, actions + (action,)))

    return SolverResult(tuple(), explored, "not_found")


def normalize_turn(state: State) -> State:
    current = state
    while current.phase == Phase.BOLGROT:
        current = bolgrot_turn(current)
    return current


def state_key(state: State) -> tuple[object, ...]:
    return (
        state.phase.value,
        state.turn,
        state.player_pos,
        tuple(sorted(state.fires)),
        tuple(state.pending_spawns),
        state.ap,
        tuple(sorted(state.spell_uses)),
    )
