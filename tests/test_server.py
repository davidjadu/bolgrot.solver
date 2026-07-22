from bolgrot import server
from bolgrot.engine import Phase, debug_edit, initial_state, set_manual_spawns, spawn_only
from bolgrot.scenarios import DEFAULT_SCENARIO


def test_mutate_records_history_when_state_changes() -> None:
    server.HISTORY = []
    old_state = initial_state(DEFAULT_SCENARIO)
    new_state = debug_edit(old_state, "fire", (18, 13))

    result = server.mutate(old_state, new_state)

    assert result == new_state
    assert server.HISTORY == [old_state]


def test_mutate_does_not_record_history_when_state_is_unchanged() -> None:
    server.HISTORY = []
    state = initial_state(DEFAULT_SCENARIO)

    result = server.mutate(state, state)

    assert result == state
    assert server.HISTORY == []


def test_solve_player_turn_returns_turn_search_moves() -> None:
    state = initial_state(DEFAULT_SCENARIO)
    marked = set_manual_spawns(state, [(15, 14)])
    spawned = spawn_only(marked)

    moves, timeline, solved = server.solve_player_turn(spawned)

    assert moves
    assert len(timeline) == len(moves) + 1
    assert moves[0]["kind"] in {"move", "pass"}
    assert solved.phase in {Phase.PLAYER, Phase.BOLGROT, Phase.WON, Phase.LOST}
