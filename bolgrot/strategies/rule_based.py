from __future__ import annotations

from bolgrot.engine import Phase, State, legal_actions, player_action

from .base import Strategy, register_strategy


class RuleBasedStrategy(Strategy):
    id = "rule"
    name = "Rule-based"

    def choose_action(self, state: State) -> dict[str, object]:
        """Greedy baseline: prefer safe fire kills, then maximize distance from fires."""
        best_action: dict[str, object] = {"kind": "pass"}
        best_score = score_state(state)
        for action in legal_actions(state):
            if action["kind"] == "pass":
                continue
            next_state = player_action(state, action)
            if next_state.phase == Phase.LOST:
                continue
            killed_bonus = 20 if len(next_state.fires) < len(state.fires) else 0
            score = score_state(next_state) + killed_bonus + int(next_state.ap)
            if score > best_score:
                best_score = score
                best_action = action
        return best_action


def score_state(state: State) -> int:
    if state.phase == Phase.LOST:
        return -10_000
    if state.phase == Phase.WON:
        return 10_000
    if not state.fires:
        return 100 + state.ap
    px, py = state.player_pos
    closest = min(abs(px - fx) + abs(py - fy) for fx, fy in state.fires)
    return closest * 10 - len(state.fires) * 2


register_strategy(RuleBasedStrategy())

