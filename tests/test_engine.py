from bolgrot.engine import (
    Phase,
    Scenario,
    State,
    chase_step,
    debug_edit,
    initial_state,
    legal_actions,
    player_action,
    serialize,
    set_manual_spawns,
    spawn_only,
)
from bolgrot.scenarios import DEFAULT_SCENARIO, cut_corner_cells
from bolgrot.turn_search import choose_turn_search_action, score_terminal_state


def test_chase_step_diagonal_when_exact_diagonal() -> None:
    assert chase_step((3, 3), (1, 1)) == (2, 2)


def test_chase_step_major_axis_when_not_diagonal() -> None:
    assert chase_step((3, -7), (0, 0)) == (3, -6)


def test_manual_spawns_sets_pending_valid_cells_only() -> None:
    scenario = Scenario(
        width=3,
        height=3,
        player_start=(1, 1),
        bolgrot_pos=(2, 2),
        playable_cells=frozenset({(1, 1), (1, 0), (0, 1)}),
    )
    state = initial_state(scenario)

    result = set_manual_spawns(state, [(1, 0), (2, 1), (0, 1)])

    assert result.phase == Phase.PLAYER
    assert result.ap == scenario.player_ap
    assert result.pending_spawns == ((1, 0), (0, 1))


def test_spawn_only_converts_pending_spawns_to_fires() -> None:
    state = set_manual_spawns(initial_state(DEFAULT_SCENARIO), [(18, 13)])

    result = spawn_only(state)

    assert result.phase == Phase.PLAYER
    assert result.pending_spawns == ()
    assert result.fires == frozenset({(18, 13)})


def test_spawn_only_skips_player_and_bolgrot_cells() -> None:
    state = set_manual_spawns(
        initial_state(DEFAULT_SCENARIO),
        [DEFAULT_SCENARIO.player_start, DEFAULT_SCENARIO.bolgrot_pos, (18, 13)],
    )

    result = spawn_only(state)

    assert result.fires == frozenset({(18, 13)})


def test_debug_edit_toggles_fire_and_spawn() -> None:
    state = initial_state(DEFAULT_SCENARIO)
    with_fire = debug_edit(state, "fire", (16, 14))
    without_fire = debug_edit(with_fire, "fire", (16, 14))
    with_spawn = debug_edit(state, "spawn", (16, 14))
    without_spawn = debug_edit(with_spawn, "spawn", (16, 14))

    assert (16, 14) in with_fire.fires
    assert (16, 14) not in without_fire.fires
    assert with_spawn.pending_spawns == ((16, 14),)
    assert without_spawn.pending_spawns == ()


def test_debug_edit_moves_player_and_bolgrot() -> None:
    state = initial_state(DEFAULT_SCENARIO)

    moved_player = debug_edit(state, "player", (16, 14))
    moved_bolgrot = debug_edit(state, "bolgrot", (21, 9))

    assert moved_player.player_pos == (16, 14)
    assert moved_bolgrot.scenario.bolgrot_pos == (21, 9)


def test_turn_search_action_returns_legal_action() -> None:
    state = spawn_only(set_manual_spawns(initial_state(DEFAULT_SCENARIO), [(18, 13)]))

    assert choose_turn_search_action(state) in legal_actions(state)


def test_pass_without_fires_stays_ready_for_next_turn_spawns() -> None:
    state = spawn_only(set_manual_spawns(initial_state(DEFAULT_SCENARIO), []))

    passed = player_action(state, {"kind": "pass"})
    marked = set_manual_spawns(passed, [(18, 13)])
    spawned = spawn_only(marked)

    assert passed.phase == Phase.BOLGROT
    assert spawned.phase == Phase.PLAYER
    assert spawned.fires == frozenset({(18, 13)})


def test_turn_search_score_prefers_shorter_sequence_after_fire_count() -> None:
    state = spawn_only(set_manual_spawns(initial_state(DEFAULT_SCENARIO), [(18, 13)]))

    assert score_terminal_state(state, depth=1) > score_terminal_state(state, depth=2)


def test_movement_log_includes_visual_direction_arrow() -> None:
    state = spawn_only(set_manual_spawns(initial_state(DEFAULT_SCENARIO), []))
    target = (state.player_pos[0], state.player_pos[1] - 1)

    result = player_action(state, {"kind": "move", "spell": "step", "direction": (0, -1), "distance": 1, "target": target})

    assert "\u2197" in result.log[-1]
    assert serialize(result)["lastMove"] == {"from": state.player_pos, "to": target, "spell": "step", "distance": 1}


def test_non_rectangular_map_blocks_moves_into_cut_cells() -> None:
    scenario = Scenario(
        width=3,
        height=3,
        player_start=(1, 1),
        bolgrot_pos=(2, 2),
        playable_cells=frozenset({(1, 1), (1, 0), (0, 1)}),
    )
    state = State(
        scenario=scenario,
        phase=Phase.PLAYER,
        turn=1,
        player_pos=(1, 1),
        fires=frozenset(),
        pending_spawns=(),
        ap=10,
        spell_uses=(),
        log=(),
    )

    targets = {tuple(action["target"]) for action in legal_actions(state) if action["kind"] == "move"}

    assert (2, 1) not in targets
    assert (1, 2) not in targets
    assert (1, 0) in targets
    assert (0, 1) in targets


def test_dash_cannot_pass_through_fire_but_can_land_on_fire() -> None:
    scenario = Scenario(width=5, height=5, player_start=(1, 2), bolgrot_pos=(4, 4))
    blocked = State(
        scenario=scenario,
        phase=Phase.PLAYER,
        turn=1,
        player_pos=(1, 2),
        fires=frozenset({(2, 2)}),
        pending_spawns=(),
        ap=10,
        spell_uses=(),
        log=(),
    )
    landing = State(
        scenario=scenario,
        phase=Phase.PLAYER,
        turn=1,
        player_pos=(1, 2),
        fires=frozenset({(3, 2)}),
        pending_spawns=(),
        ap=10,
        spell_uses=(),
        log=(),
    )

    assert not any(action.get("target") == (3, 2) for action in legal_actions(blocked))
    assert any(action.get("target") == (3, 2) for action in legal_actions(landing))


def test_pull_priority_matches_observed_equidistant_ties() -> None:
    scenario = Scenario(width=31, height=31, player_start=(17, 16), bolgrot_pos=(30, 30))
    state = State(
        scenario=scenario,
        phase=Phase.PLAYER,
        turn=1,
        player_pos=(17, 16),
        fires=frozenset({
            (15, 14), (16, 13),
            (16, 17), (15, 16),
            (19, 16), (18, 17),
            (18, 13), (19, 14),
        }),
        pending_spawns=(),
        ap=10,
        spell_uses=(),
        log=(),
    )

    result = player_action(state, {"kind": "move", "spell": "step", "direction": (0, -1), "distance": 1, "target": (17, 15)})

    assert (16, 14) in result.fires
    assert (16, 13) in result.fires
    assert (16, 16) in result.fires
    assert (15, 16) in result.fires
    assert (18, 16) in result.fires
    assert (18, 17) in result.fires
    assert (18, 14) in result.fires
    assert (19, 14) in result.fires


def test_default_map_uses_real_cut_corner_sizes() -> None:
    cells = cut_corner_cells(31, top=12, right=17, bottom=9, left=16)

    assert DEFAULT_SCENARIO.width == 31
    assert DEFAULT_SCENARIO.height == 31
    assert DEFAULT_SCENARIO.playable_cells == cells
    assert (0, 0) not in cells
    assert (30, 30) not in cells
    assert (30, 0) not in cells
    assert (0, 30) not in cells
    assert (15, 15) in cells


def test_serialized_board_includes_playable_cell_bounds() -> None:
    board = serialize(initial_state(DEFAULT_SCENARIO))["board"]
    cells = DEFAULT_SCENARIO.playable_cells

    assert board["bounds"] == {
        "minX": min(x for x, _ in cells),
        "maxX": max(x for x, _ in cells),
        "minY": min(y for _, y in cells),
        "maxY": max(y for _, y in cells),
    }
    assert board["isoBounds"] == {
        "minU": min(x - y for x, y in cells),
        "maxU": max(x - y for x, y in cells),
        "minV": min(x + y for x, y in cells),
        "maxV": max(x + y for x, y in cells),
    }
