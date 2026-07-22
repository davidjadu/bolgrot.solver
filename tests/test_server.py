from bolgrot import server
from bolgrot.engine import Phase, debug_edit, initial_state, player_action, set_manual_spawns, spawn_only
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


def test_second_turn_spawn_preview_after_empty_pass() -> None:
    first_turn = spawn_only(set_manual_spawns(initial_state(DEFAULT_SCENARIO), []))
    second_turn = player_action(first_turn, {"kind": "pass"})
    marked = set_manual_spawns(second_turn, [(18, 13)])
    spawned = spawn_only(marked)

    moves, timeline, solved = server.solve_player_turn(spawned)

    assert timeline[0].fires == frozenset({(18, 13)})
    assert moves
    assert solved.phase in {Phase.PLAYER, Phase.BOLGROT, Phase.LOST}


def test_preview_base_state_uses_visible_timeline_step() -> None:
    first_turn = spawn_only(set_manual_spawns(initial_state(DEFAULT_SCENARIO), [(18, 13)]))
    _, timeline, _ = server.solve_player_turn(first_turn)
    server.PREVIEW_TIMELINE = list(timeline)

    preview_state = server.preview_base_state({"previewIndex": 0})
    fallback_state = server.preview_base_state({"previewIndex": 999})

    assert preview_state == timeline[0]
    assert fallback_state == server.STATE


def test_debug_edit_can_apply_to_preview_step() -> None:
    first_turn = spawn_only(set_manual_spawns(initial_state(DEFAULT_SCENARIO), [(18, 13)]))
    _, timeline, _ = server.solve_player_turn(first_turn)
    server.STATE = timeline[-1]
    server.HISTORY = []
    server.PREVIEW_TIMELINE = list(timeline)

    edited = debug_edit(server.preview_base_state({"previewIndex": 0}), "fire", (19, 13))
    server.STATE = server.mutate(server.STATE, edited)

    assert (19, 13) in server.STATE.fires
    assert server.STATE.player_pos == timeline[0].player_pos


def test_search_without_new_spawns_preserves_current_ap() -> None:
    state = spawn_only(set_manual_spawns(initial_state(DEFAULT_SCENARIO), []))
    moved = player_action(
        state,
        {
            "kind": "move",
            "spell": "step",
            "direction": (0, -1),
            "distance": 1,
            "target": (state.player_pos[0], state.player_pos[1] - 1),
        },
    )

    working = server.state_for_search(moved, [])

    assert moved.ap == DEFAULT_SCENARIO.player_ap - 1
    assert working.ap == moved.ap


def test_search_after_end_turn_restores_ap_for_next_turn() -> None:
    state = spawn_only(set_manual_spawns(initial_state(DEFAULT_SCENARIO), []))
    passed = player_action(state, {"kind": "pass"})

    working = server.state_for_search(passed, [])

    assert passed.ap == 0
    assert passed.phase == Phase.BOLGROT
    assert working.phase == Phase.PLAYER
    assert working.ap == DEFAULT_SCENARIO.player_ap


def test_search_with_new_spawns_starts_fresh_player_turn() -> None:
    state = initial_state(DEFAULT_SCENARIO)

    working = server.state_for_search(state, [(18, 13)])

    assert working.ap == DEFAULT_SCENARIO.player_ap
    assert working.fires == frozenset({(18, 13)})
