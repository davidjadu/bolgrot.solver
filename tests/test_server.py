from bolgrot import server
from bolgrot.engine import bolgrot_turn, initial_state
from bolgrot.scenarios import DEFAULT_SCENARIO


def test_mutate_records_history_when_state_changes() -> None:
    server.HISTORY = []
    old_state = initial_state(DEFAULT_SCENARIO)
    new_state = bolgrot_turn(old_state)

    result = server.mutate(old_state, new_state)

    assert result == new_state
    assert server.HISTORY == [old_state]


def test_mutate_does_not_record_history_when_state_is_unchanged() -> None:
    server.HISTORY = []
    state = initial_state(DEFAULT_SCENARIO)

    result = server.mutate(state, state)

    assert result == state
    assert server.HISTORY == []

