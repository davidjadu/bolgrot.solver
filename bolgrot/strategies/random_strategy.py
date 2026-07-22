from __future__ import annotations

import random

from bolgrot.engine import Phase, State, legal_actions, player_action

from .base import Strategy, register_strategy


class RandomStrategy(Strategy):
    id = "random"
    name = "Random"

    def choose_action(self, state: State) -> dict[str, object]:
        actions = [action for action in legal_actions(state) if action["kind"] != "pass"]
        if not actions:
            return {"kind": "pass"}
        safe_actions = [action for action in actions if player_action(state, action).phase != Phase.LOST]
        return random.choice(safe_actions or actions)


register_strategy(RandomStrategy())

