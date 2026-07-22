from __future__ import annotations

from abc import ABC, abstractmethod

from bolgrot.engine import State


class Strategy(ABC):
    id: str
    name: str

    @abstractmethod
    def choose_action(self, state: State) -> dict[str, object]:
        raise NotImplementedError

    def metadata(self) -> dict[str, str]:
        return {"id": self.id, "name": self.name}


STRATEGIES: dict[str, Strategy] = {}


def register_strategy(strategy: Strategy) -> Strategy:
    STRATEGIES[strategy.id] = strategy
    return strategy


def list_strategies() -> list[dict[str, str]]:
    return [strategy.metadata() for strategy in STRATEGIES.values()]


def choose_strategy_action(state: State, strategy_id: str) -> dict[str, object]:
    strategy = STRATEGIES.get(strategy_id, STRATEGIES["rule"])
    return strategy.choose_action(state)

