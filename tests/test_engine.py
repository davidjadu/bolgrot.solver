from dataclasses import replace

from bolgrot.engine import (
    Phase,
    Scenario,
    State,
    bolgrot_turn,
    chase_step,
    debug_edit,
    debug_restore_player_turn,
    initial_state,
    legal_actions,
    player_action,
    serialize,
    set_manual_spawns,
    spawn_only,
)
from bolgrot.scenarios import DEFAULT_SCENARIO, cut_corner_cells
from bolgrot.solver import choose_strategy_action, list_strategies
from bolgrot.strategies.turn_search import score_terminal_state
from bolgrot.minigolem_engine import (
    MinigolemPhase,
    initial_minigolem_state,
    minigolem_enemy_turn,
    minigolem_legal_actions,
    minigolem_player_action,
    minigolem_set_sequence,
    parse_ascii_map,
)


def test_chase_step_diagonal_when_exact_diagonal() -> None:
    assert chase_step((3, 3), (1, 1)) == (2, 2)


def test_chase_step_major_axis_when_not_diagonal() -> None:
    assert chase_step((3, -7), (0, 0)) == (3, -6)


def test_bolgrot_marks_then_spawns() -> None:
    state = initial_state(DEFAULT_SCENARIO)
    after_mark = bolgrot_turn(state)
    assert after_mark.phase == Phase.PLAYER
    assert len(after_mark.pending_spawns) == len(DEFAULT_SCENARIO.spawn_patterns[0])

    next_turn = player_action(after_mark, {"kind": "pass"})
    after_spawn = bolgrot_turn(next_turn)
    assert len(after_spawn.fires) == len(after_mark.pending_spawns)


def test_blocked_spawn_on_player_is_skipped_without_loss() -> None:
    scenario = DEFAULT_SCENARIO
    state = State(
        scenario=scenario,
        phase=Phase.BOLGROT,
        turn=2,
        player_pos=(3, 3),
        fires=frozenset(),
        pending_spawns=((3, 3), (4, 4)),
        ap=0,
        spell_uses=(),
        log=(),
    )
    result = bolgrot_turn(state)
    assert result.phase == Phase.PLAYER
    assert (3, 3) not in result.fires
    assert (4, 4) in result.fires


def test_blocked_spawn_on_existing_fire_is_skipped() -> None:
    scenario = DEFAULT_SCENARIO
    state = State(
        scenario=scenario,
        phase=Phase.BOLGROT,
        turn=2,
        player_pos=scenario.player_start,
        fires=frozenset({(3, 3)}),
        pending_spawns=((3, 3), (4, 4)),
        ap=0,
        spell_uses=(),
        log=(),
    )
    result = bolgrot_turn(state)
    assert result.phase == Phase.PLAYER
    assert result.fires == frozenset({(3, 3), (4, 4)})


def test_debug_edit_toggles_fire_and_spawn() -> None:
    state = initial_state(DEFAULT_SCENARIO)
    with_fire = debug_edit(state, "fire", (16, 14))
    assert (16, 14) in with_fire.fires
    without_fire = debug_edit(with_fire, "fire", (16, 14))
    assert (16, 14) not in without_fire.fires
    with_spawn = debug_edit(state, "spawn", (16, 14))
    assert with_spawn.pending_spawns == ((16, 14),)
    without_spawn = debug_edit(with_spawn, "spawn", (16, 14))
    assert without_spawn.pending_spawns == ()


def test_debug_edit_moves_player_and_bolgrot() -> None:
    state = initial_state(DEFAULT_SCENARIO)
    moved_player = debug_edit(state, "player", (16, 14))
    assert moved_player.player_pos == (16, 14)
    moved_bolgrot = debug_edit(state, "bolgrot", (21, 9))
    assert moved_bolgrot.scenario.bolgrot_pos == (21, 9)


def test_debug_restore_player_turn_sets_phase_and_ap() -> None:
    state = initial_state(DEFAULT_SCENARIO)
    restored = debug_restore_player_turn(state)
    assert restored.phase == Phase.PLAYER
    assert restored.ap == DEFAULT_SCENARIO.player_ap
    assert restored.spell_uses == ()


def test_bolgrot_relocates_blocked_spawn_mark_by_two_cells() -> None:
    scenario = Scenario(
        width=20,
        height=20,
        player_start=(0, 0),
        bolgrot_pos=(19, 19),
        spawn_patterns=(((15, 12),),),
    )
    state = State(
        scenario=scenario,
        phase=Phase.BOLGROT,
        turn=1,
        player_pos=(0, 0),
        fires=frozenset({(15, 12)}),
        pending_spawns=(),
        ap=0,
        spell_uses=(),
        log=(),
    )
    result = bolgrot_turn(state)
    assert result.pending_spawns == ((15, 10),)
    assert "relocated to (15, 10)" in result.log[-2]


def test_bolgrot_relocation_uses_priority_order_and_warns_when_blocked() -> None:
    scenario = Scenario(
        width=20,
        height=20,
        player_start=(0, 0),
        bolgrot_pos=(19, 19),
        spawn_patterns=(((15, 12), (10, 10)),),
    )
    state = State(
        scenario=scenario,
        phase=Phase.BOLGROT,
        turn=1,
        player_pos=(0, 0),
        fires=frozenset({(15, 12), (15, 10), (13, 12), (15, 14), (17, 12), (10, 10), (10, 8)}),
        pending_spawns=(),
        ap=0,
        spell_uses=(),
        log=(),
    )
    result = bolgrot_turn(state)
    assert (8, 10) in result.pending_spawns
    assert any("all two-cell fallback positions are blocked" in item for item in result.log)


def test_bolgrot_marks_after_spawning_current_pending_fires() -> None:
    scenario = Scenario(
        width=20,
        height=20,
        player_start=(0, 0),
        bolgrot_pos=(19, 19),
        spawn_patterns=(((10, 10), (12, 10)),),
    )
    state = initial_state(scenario)
    first_mark = bolgrot_turn(state, 0)
    passed = player_action(first_mark, {"kind": "pass"})
    second_mark = bolgrot_turn(passed, 0)
    assert second_mark.fires == frozenset({(10, 10), (12, 10)})
    assert second_mark.pending_spawns == ((10, 8), (12, 8))


def test_manual_spawns_sets_pending_valid_cells_only() -> None:
    scenario = Scenario(
        width=3,
        height=3,
        player_start=(1, 1),
        bolgrot_pos=(2, 2),
        spawn_patterns=((),),
        playable_cells=frozenset({(1, 1), (1, 0), (0, 1)}),
    )
    state = State(
        scenario=scenario,
        phase=Phase.BOLGROT,
        turn=1,
        player_pos=(1, 1),
        fires=frozenset(),
        pending_spawns=(),
        ap=0,
        spell_uses=(),
        log=(),
    )
    result = set_manual_spawns(state, [(1, 0), (2, 1), (0, 1)])
    assert result.phase == Phase.PLAYER
    assert result.ap == scenario.player_ap
    assert result.pending_spawns == ((1, 0), (0, 1))


def test_spawn_only_does_not_mark_new_pending_pattern() -> None:
    initial = initial_state(DEFAULT_SCENARIO)
    state = set_manual_spawns(initial, [initial.player_pos, (18, 13)])
    result = spawn_only(state)
    assert result.phase == Phase.PLAYER
    assert result.pending_spawns == ()
    assert result.fires == frozenset({(18, 13)})


def test_strategy_registry_exposes_rule_and_random() -> None:
    strategies = {strategy["id"]: strategy["name"] for strategy in list_strategies()}
    assert strategies["rule"] == "Rule-based"
    assert strategies["random"] == "Random"
    assert strategies["turn_search"] == "Turn search"


def test_strategy_action_returns_legal_action() -> None:
    state = bolgrot_turn(initial_state(DEFAULT_SCENARIO))
    legal = legal_actions(state)
    assert choose_strategy_action(state, "rule") in legal
    assert choose_strategy_action(state, "random") in legal
    assert choose_strategy_action(state, "turn_search") in legal


def test_turn_search_score_prefers_shorter_sequence_after_fire_count() -> None:
    state = bolgrot_turn(initial_state(DEFAULT_SCENARIO))
    assert score_terminal_state(state, depth=1) > score_terminal_state(state, depth=2)


def test_movement_log_includes_visual_direction_arrow() -> None:
    state = bolgrot_turn(initial_state(DEFAULT_SCENARIO))
    target = (state.player_pos[0], state.player_pos[1] - 1)
    result = player_action(state, {"kind": "move", "spell": "step", "direction": (0, -1), "distance": 1, "target": target})
    assert "↗" in result.log[-1]
    assert serialize(result)["lastMove"] == {"from": state.player_pos, "to": target, "spell": "step", "distance": 1}


def test_last_move_clears_on_pass_and_bolgrot_actions() -> None:
    state = bolgrot_turn(initial_state(DEFAULT_SCENARIO))
    target = (state.player_pos[0], state.player_pos[1] - 1)
    moved = player_action(state, {"kind": "move", "spell": "step", "direction": (0, -1), "distance": 1, "target": target})
    passed = player_action(moved, {"kind": "pass"})
    assert passed.last_move is None
    marked = bolgrot_turn(moved)
    assert marked.last_move is None


def test_non_rectangular_map_blocks_moves_into_cut_cells() -> None:
    scenario = Scenario(
        width=3,
        height=3,
        player_start=(1, 1),
        bolgrot_pos=(2, 2),
        spawn_patterns=((),),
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


def test_dash_cannot_pass_through_bolgrot() -> None:
    scenario = Scenario(
        width=5,
        height=5,
        player_start=(1, 2),
        bolgrot_pos=(2, 2),
        spawn_patterns=((),),
    )
    state = State(
        scenario=scenario,
        phase=Phase.PLAYER,
        turn=1,
        player_pos=(1, 2),
        fires=frozenset(),
        pending_spawns=(),
        ap=10,
        spell_uses=(),
        log=(),
    )
    actions = legal_actions(state)
    assert not any(action.get("target") == (3, 2) for action in actions)
    result = player_action(state, {"kind": "move", "spell": "dash", "direction": (1, 0), "distance": 2, "target": (3, 2)})
    assert result == state


def test_dash_cannot_pass_through_fire_but_can_land_on_fire() -> None:
    scenario = Scenario(
        width=5,
        height=5,
        player_start=(1, 2),
        bolgrot_pos=(4, 4),
        spawn_patterns=((),),
    )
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
    actions = legal_actions(blocked)
    assert not any(action.get("target") == (3, 2) for action in actions)
    result = player_action(blocked, {"kind": "move", "spell": "dash", "direction": (1, 0), "distance": 2, "target": (3, 2)})
    assert result == blocked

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
    actions = legal_actions(landing)
    assert any(action.get("target") == (3, 2) for action in actions)


def test_pull_priority_matches_observed_equidistant_ties() -> None:
    scenario = Scenario(
        width=31,
        height=31,
        player_start=(17, 16),
        bolgrot_pos=(30, 30),
        spawn_patterns=((),),
    )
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


def test_kill_push_then_pull_can_return_fire_to_original_cell() -> None:
    scenario = Scenario(
        width=17,
        height=15,
        player_start=(0, 0),
        bolgrot_pos=(14, 6),
        spawn_patterns=((),),
    )
    state = State(
        scenario=scenario,
        phase=Phase.PLAYER,
        turn=1,
        player_pos=(0, 0),
        fires=frozenset({(0, 1), (1, 1)}),
        pending_spawns=(),
        ap=10,
        spell_uses=(),
        log=(),
    )
    result = player_action(state, {"kind": "move", "spell": "step", "target": (0, 1)})
    assert result.phase == Phase.PLAYER
    assert result.player_pos == (0, 1)
    assert result.fires == frozenset({(1, 1)})


def test_killing_fire_with_blocked_push_loses() -> None:
    scenario = Scenario(
        width=17,
        height=15,
        player_start=(4, 5),
        bolgrot_pos=(14, 6),
        spawn_patterns=((),),
    )
    state = State(
        scenario=scenario,
        phase=Phase.PLAYER,
        turn=1,
        player_pos=(4, 5),
        fires=frozenset({(5, 5), (6, 5), (7, 5)}),
        pending_spawns=(),
        ap=10,
        spell_uses=(),
        log=(),
    )
    result = player_action(state, {"kind": "move", "spell": "step", "target": (5, 5)})
    assert result.phase == Phase.LOST


def test_minigolem_ascii_map_marks_floor_walls_start_and_goal() -> None:
    scenario = parse_ascii_map((
        "##G##",
        "#oxo#",
        "##P##",
    ))
    assert scenario.player_start == (2, 2)
    assert scenario.goal == (2, 0)
    assert (2, 1) in scenario.wall_cells
    assert (1, 1) in scenario.floor_cells


def test_minigolem_first_enemy_turn_predicts_without_damage_or_swap() -> None:
    state = initial_minigolem_state()
    passed = minigolem_player_action(state, {"kind": "pass"})
    result = minigolem_enemy_turn(passed, ["salt", "blood", "gold", "salt", "blood", "gold", "salt", "blood"])
    assert result.phase == MinigolemPhase.PLAYER
    assert result.turn == 2
    assert result.vitality == state.vitality
    assert result.predictions[:3] == ("salt", "blood", "gold")


def test_minigolem_second_enemy_turn_swaps_damages_and_places_block() -> None:
    scenario = parse_ascii_map((
        "ooGoo",
        "ooooo",
        "ooPoo",
        "ooooo",
        "ooooo",
    ))
    state = initial_minigolem_state(scenario)
    predicted = minigolem_enemy_turn(minigolem_player_action(state, {"kind": "pass"}), ["blood"] * 8)
    passed = minigolem_player_action(predicted, {"kind": "pass"})
    result = minigolem_enemy_turn(passed)
    assert result.vitality == state.vitality - 1
    assert dict(result.golem_slots)["secular"] == "east"
    assert (state.player_pos[0] - 1, state.player_pos[1]) in result.blocks


def test_minigolem_can_gain_pm_and_push_block() -> None:
    state = initial_minigolem_state()
    gained = minigolem_player_action(state, {"kind": "spell", "spell": "gain_pm"})
    assert gained.pm == state.pm + 1
    assert gained.ap == state.ap - 1
    blocked = minigolem_set_sequence(gained, [])
    block_pos = (blocked.player_pos[0], blocked.player_pos[1] - 1)
    target = (blocked.player_pos[0], blocked.player_pos[1] - 2)
    if block_pos not in blocked.scenario.floor_cells or target not in blocked.scenario.floor_cells:
        return
    blocked = replace(blocked, blocks=frozenset({block_pos}), cooldowns=())
    assert any(action.get("spell") == "push_block" for action in minigolem_legal_actions(blocked))
    pushed = minigolem_player_action(blocked, {"kind": "spell", "spell": "push_block", "direction": (0, -1), "block": block_pos, "target": target})
    assert block_pos not in pushed.blocks
    assert target in pushed.blocks
