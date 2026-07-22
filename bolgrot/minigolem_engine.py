from __future__ import annotations

import random
from dataclasses import dataclass, replace
from enum import Enum


Coord = tuple[int, int]
GolemKind = str


class MinigolemPhase(str, Enum):
    PLAYER = "player"
    ENEMY = "enemy"
    WON = "won"
    LOST = "lost"


@dataclass(frozen=True)
class MinigolemScenario:
    width: int
    height: int
    player_start: Coord
    goal: Coord
    floor_cells: frozenset[Coord]
    wall_cells: frozenset[Coord]
    player_vitality: int = 50
    player_ap: int = 10
    player_pm: int = 1

    @property
    def board_cells(self) -> frozenset[Coord]:
        return self.floor_cells | self.wall_cells


@dataclass(frozen=True)
class MinigolemState:
    scenario: MinigolemScenario
    phase: MinigolemPhase
    turn: int
    player_pos: Coord
    vitality: int
    ap: int
    pm: int
    blocks: frozenset[Coord]
    cooldowns: tuple[tuple[str, int], ...]
    golem_slots: tuple[tuple[GolemKind, str], ...]
    predictions: tuple[GolemKind, ...]
    log: tuple[str, ...]
    last_move: tuple[Coord, Coord, str, int] | None = None

    @property
    def cooldown_map(self) -> dict[str, int]:
        return dict(self.cooldowns)

    @property
    def slot_map(self) -> dict[GolemKind, str]:
        return dict(self.golem_slots)


MINIGOLEMS: tuple[GolemKind, ...] = ("secular", "salt", "blood", "gold")
PREDICTABLE_GOLEMS: tuple[GolemKind, ...] = ("salt", "blood", "gold")
CARDINALS: tuple[Coord, ...] = ((1, 0), (0, -1), (-1, 0), (0, 1))
SLOT_DIRECTIONS: dict[str, Coord] = {
    "east": (1, 0),
    "north": (0, -1),
    "west": (-1, 0),
    "south": (0, 1),
}
OPPOSITE_DIRECTIONS: dict[str, Coord] = {
    "east": (-1, 0),
    "north": (0, 1),
    "west": (1, 0),
    "south": (0, -1),
}
ARROWS: dict[Coord, str] = {
    (0, -1): "↗",
    (-1, 0): "↖",
    (1, 0): "↘",
    (0, 1): "↙",
}


def parse_ascii_map(rows: tuple[str, ...]) -> MinigolemScenario:
    floor: set[Coord] = set()
    walls: set[Coord] = set()
    player_start: Coord | None = None
    goal: Coord | None = None
    height = len(rows)
    width = max(len(row) for row in rows)
    for y, raw_row in enumerate(rows):
        row = raw_row.ljust(width, "#")
        for x, char in enumerate(row):
            pos = (x, y)
            if char in ("o", "P", "G"):
                floor.add(pos)
            elif char == "x":
                walls.add(pos)
            if char == "P":
                player_start = pos
            elif char == "G":
                goal = pos
    if player_start is None:
        raise ValueError("Minigolem map must include a P player start cell.")
    if goal is None:
        raise ValueError("Minigolem map must include a G goal cell.")
    return MinigolemScenario(
        width=width,
        height=height,
        player_start=player_start,
        goal=goal,
        floor_cells=frozenset(floor),
        wall_cells=frozenset(walls),
    )


MINIGOLEM_MAP = (
    "###########G###########",
    "#########ooooo#########",
    "#######ooooooooo#######",
    "######oooxoooxoo######",
    "#####ooooooooooooo#####",
    "####oooxooooxoooox####",
    "###ooooooooooooooooo###",
    "##ooooxoooooxoooooxoo##",
    "#ooooooooooooooooooooo#",
    "ooooxooooxooooxooooxooo",
    "#ooooooooooooooooooooo#",
    "##oooxoooooxoooooxooo##",
    "###ooooooooooooooooo###",
    "####ooooxooooxoooox####",
    "#####ooooooooooooo#####",
    "######oooxoooxoo######",
    "#######ooooooooo#######",
    "#########ooooo#########",
    "###########P###########",
)
DEFAULT_MINIGOLEM_SCENARIO = parse_ascii_map(MINIGOLEM_MAP)


def initial_minigolem_state(scenario: MinigolemScenario = DEFAULT_MINIGOLEM_SCENARIO) -> MinigolemState:
    return MinigolemState(
        scenario=scenario,
        phase=MinigolemPhase.PLAYER,
        turn=1,
        player_pos=scenario.player_start,
        vitality=scenario.player_vitality,
        ap=scenario.player_ap,
        pm=scenario.player_pm,
        blocks=frozenset(),
        cooldowns=(),
        golem_slots=tuple(sorted({
            "secular": "west",
            "salt": "north",
            "blood": "east",
            "gold": "south",
        }.items())),
        predictions=(),
        log=("Combat starts. Player acts first; Minigolem has not predicted yet.",),
        last_move=None,
    )


def minigolem_legal_actions(state: MinigolemState) -> list[dict[str, object]]:
    if state.phase != MinigolemPhase.PLAYER:
        return []
    actions: list[dict[str, object]] = [{"kind": "pass"}]
    cooldowns = state.cooldown_map
    if state.ap >= 1 and cooldowns.get("gain_pm", 0) == 0:
        actions.append({"kind": "spell", "spell": "gain_pm"})
    if state.pm > 0:
        for direction in CARDINALS:
            target = add(state.player_pos, direction)
            if can_stand(state, target):
                actions.append({"kind": "move", "direction": direction, "target": target})
    if state.ap >= 1 and cooldowns.get("push_block", 0) == 0:
        for direction in CARDINALS:
            block = add(state.player_pos, direction)
            target = add(block, direction)
            if block in state.blocks and can_push_block_to(state, target):
                actions.append({"kind": "spell", "spell": "push_block", "direction": direction, "block": block, "target": target})
    return actions


def minigolem_player_action(state: MinigolemState, action: dict[str, object]) -> MinigolemState:
    if state.phase != MinigolemPhase.PLAYER:
        return state
    kind = action.get("kind")
    if kind == "pass":
        return replace(state, phase=MinigolemPhase.ENEMY, ap=0, pm=0, log=state.log + ("Player passes.",), last_move=None)
    if kind == "move":
        direction = tuple(action.get("direction", ()))  # type: ignore[arg-type]
        target = tuple(action.get("target", ()))  # type: ignore[arg-type]
        if direction not in CARDINALS or target != add(state.player_pos, direction) or state.pm <= 0 or not can_stand(state, target):
            return state
        next_state = replace(
            state,
            player_pos=target,
            pm=state.pm - 1,
            log=state.log + (f"Player moves {ARROWS.get(direction, '→')} to {target}.",),
            last_move=(state.player_pos, target, "move", 1),
        )
        return minigolem_maybe_win(next_state)
    if kind == "spell" and action.get("spell") == "gain_pm":
        if state.ap < 1 or state.cooldown_map.get("gain_pm", 0) > 0:
            return state
        cooldowns = set_cooldown(state, "gain_pm", 10)
        return replace(
            state,
            ap=state.ap - 1,
            pm=state.pm + 1,
            cooldowns=cooldowns,
            log=state.log + ("Player casts PM spell and gains 1 PM.",),
            last_move=None,
        )
    if kind == "spell" and action.get("spell") == "push_block":
        direction = tuple(action.get("direction", ()))  # type: ignore[arg-type]
        block = tuple(action.get("block", ()))  # type: ignore[arg-type]
        target = tuple(action.get("target", ()))  # type: ignore[arg-type]
        if (
            state.ap < 1
            or state.cooldown_map.get("push_block", 0) > 0
            or direction not in CARDINALS
            or block != add(state.player_pos, direction)
            or target != add(block, direction)
            or block not in state.blocks
            or not can_push_block_to(state, target)
        ):
            return state
        blocks = set(state.blocks)
        blocks.remove(block)
        blocks.add(target)
        return replace(
            state,
            ap=state.ap - 1,
            blocks=frozenset(blocks),
            cooldowns=set_cooldown(state, "push_block", 10),
            log=state.log + (f"Player pushes a block {ARROWS.get(direction, '→')} from {block} to {target}.",),
            last_move=(block, target, "push_block", 1),
        )
    return state


def minigolem_enemy_turn(state: MinigolemState, sequence: list[str] | None = None) -> MinigolemState:
    if state.phase not in (MinigolemPhase.ENEMY, MinigolemPhase.PLAYER):
        return state
    predictions = list(state.predictions)
    log = list(state.log)
    golem_slots = dict(state.golem_slots)
    blocks = set(state.blocks)
    vitality = state.vitality

    if state.turn == 1 and not predictions:
        additions = normalize_sequence(sequence, 8) if sequence else random_sequence(8)
        predictions.extend(additions)
        log.append(f"Minigolem predicts: {format_sequence(additions)}.")
    else:
        if not predictions:
            additions = normalize_sequence(sequence, 4) if sequence else random_sequence(4)
            predictions.extend(additions)
            log.append(f"Minigolem has no prediction left; adds: {format_sequence(additions)}.")
        target_golem = predictions.pop(0)
        secular_slot = golem_slots["secular"]
        target_slot = golem_slots[target_golem]
        golem_slots["secular"] = target_slot
        golem_slots[target_golem] = secular_slot
        vitality -= 1
        block_pos = add(state.player_pos, OPPOSITE_DIRECTIONS[target_slot])
        if can_place_enemy_block(state, block_pos, blocks):
            blocks.add(block_pos)
            block_log = f"places a block at {block_pos}"
        else:
            block_log = "places no block"
        log.append(f"Secular swaps with {target_golem}, lands {target_slot}, deals 1 damage, and {block_log}.")
        if (state.turn - 1) % 4 == 0:
            additions = normalize_sequence(sequence, 4) if sequence else random_sequence(4)
            predictions.extend(additions)
            log.append(f"Minigolem adds predictions: {format_sequence(additions)}.")

    phase = MinigolemPhase.PLAYER
    if vitality <= 0:
        phase = MinigolemPhase.LOST
        log.append("Player reaches 0 vitality. Loss.")
    return minigolem_maybe_win(
        replace(
            state,
            phase=phase,
            turn=state.turn + 1,
            vitality=vitality,
            ap=state.scenario.player_ap,
            pm=state.scenario.player_pm,
            cooldowns=tick_cooldowns(state),
            golem_slots=tuple(sorted(golem_slots.items())),
            predictions=tuple(predictions),
            blocks=frozenset(blocks),
            log=tuple(log),
            last_move=None,
        )
    )


def minigolem_debug_edit(state: MinigolemState, tool: str, pos: Coord) -> MinigolemState:
    if pos not in state.scenario.floor_cells:
        return state
    if tool in ("fire", "block"):
        blocks = set(state.blocks)
        if pos in blocks:
            blocks.remove(pos)
        elif pos != state.player_pos:
            blocks.add(pos)
        return replace(state, blocks=frozenset(blocks), log=state.log + (f"Debug toggles block at {pos}.",), last_move=None)
    if tool == "player" and pos not in state.blocks:
        return minigolem_maybe_win(replace(state, player_pos=pos, log=state.log + (f"Debug moves player to {pos}.",), last_move=None))
    return state


def minigolem_restore_player_turn(state: MinigolemState) -> MinigolemState:
    return replace(
        state,
        phase=MinigolemPhase.PLAYER,
        ap=state.scenario.player_ap,
        pm=state.scenario.player_pm,
        last_move=None,
        log=state.log + ("Debug restores player AP and PM.",),
    )


def minigolem_set_sequence(state: MinigolemState, sequence: list[str], mode: str = "replace") -> MinigolemState:
    normalized = normalize_sequence(sequence, None)
    predictions = tuple(normalized if mode == "replace" else list(state.predictions) + normalized)
    return replace(state, predictions=predictions, log=state.log + (f"Prediction queue set to: {format_sequence(predictions)}.",), last_move=None)


def choose_minigolem_action(state: MinigolemState, strategy_id: str) -> dict[str, object]:
    if state.phase != MinigolemPhase.PLAYER:
        return {"kind": "pass"}
    actions = minigolem_legal_actions(state)
    if strategy_id == "minigolem_random":
        return random.choice(actions)
    non_pass = [action for action in actions if action["kind"] != "pass"]
    if not non_pass:
        return {"kind": "pass"}
    return max(non_pass, key=lambda action: minigolem_action_score(state, action))


def list_minigolem_strategies() -> list[dict[str, str]]:
    return [
        {"id": "minigolem_goal", "name": "Goal greedy"},
        {"id": "minigolem_random", "name": "Random"},
    ]


def minigolem_action_score(state: MinigolemState, action: dict[str, object]) -> tuple[int, int, int]:
    next_state = minigolem_player_action(state, action)
    distance_gain = manhattan(state.player_pos, state.scenario.goal) - manhattan(next_state.player_pos, state.scenario.goal)
    return (distance_gain, next_state.pm, next_state.ap)


def minigolem_maybe_win(state: MinigolemState) -> MinigolemState:
    if state.player_pos == state.scenario.goal:
        return replace(state, phase=MinigolemPhase.WON, log=state.log + ("Player reaches the northwest goal. Win.",))
    return state


def serialize_minigolem(state: MinigolemState) -> dict[str, object]:
    cells = state.scenario.board_cells
    min_x = min(x for x, _ in cells)
    max_x = max(x for x, _ in cells)
    min_y = min(y for _, y in cells)
    max_y = max(y for _, y in cells)
    min_u = min(x - y for x, y in cells)
    max_u = max(x - y for x, y in cells)
    min_v = min(x + y for x, y in cells)
    max_v = max(x + y for x, y in cells)
    return {
        "fight": "minigolem",
        "phase": state.phase.value,
        "turn": state.turn,
        "player": {"pos": state.player_pos, "ap": state.ap, "pm": state.pm, "vitality": state.vitality},
        "goal": state.scenario.goal,
        "blocks": sorted(state.blocks),
        "fires": [],
        "pendingSpawns": [],
        "minigolem": {
            "slots": dict(state.golem_slots),
            "predictions": list(state.predictions),
            "cooldowns": dict(state.cooldowns),
        },
        "spellUses": dict(state.cooldowns),
        "log": list(state.log[-30:]),
        "lastMove": {
            "from": state.last_move[0],
            "to": state.last_move[1],
            "spell": state.last_move[2],
            "distance": state.last_move[3],
        } if state.last_move else None,
        "board": {
            "width": state.scenario.width,
            "height": state.scenario.height,
            "cells": sorted(cells),
            "walls": sorted(state.scenario.wall_cells),
            "bounds": {"minX": min_x, "maxX": max_x, "minY": min_y, "maxY": max_y},
            "isoBounds": {"minU": min_u, "maxU": max_u, "minV": min_v, "maxV": max_v},
        },
        "legalActions": minigolem_legal_actions(state),
    }


def can_stand(state: MinigolemState, pos: Coord) -> bool:
    return pos in state.scenario.floor_cells and pos not in state.blocks


def can_push_block_to(state: MinigolemState, pos: Coord) -> bool:
    return pos in state.scenario.floor_cells and pos not in state.blocks and pos != state.player_pos


def can_place_enemy_block(state: MinigolemState, pos: Coord, blocks: set[Coord]) -> bool:
    return pos in state.scenario.floor_cells and pos not in blocks and pos != state.player_pos


def set_cooldown(state: MinigolemState, spell: str, turns: int) -> tuple[tuple[str, int], ...]:
    cooldowns = state.cooldown_map
    cooldowns[spell] = turns
    return tuple(sorted((key, value) for key, value in cooldowns.items() if value > 0))


def tick_cooldowns(state: MinigolemState) -> tuple[tuple[str, int], ...]:
    return tuple(sorted((key, value - 1) for key, value in state.cooldowns if value > 1))


def normalize_sequence(sequence: list[str], expected_length: int | None) -> list[str]:
    normalized = [str(item).lower() for item in sequence]
    normalized = [item for item in normalized if item in PREDICTABLE_GOLEMS]
    if expected_length is not None:
        normalized = normalized[:expected_length]
        while len(normalized) < expected_length:
            normalized.append(random.choice(PREDICTABLE_GOLEMS))
    return normalized


def random_sequence(length: int) -> list[str]:
    return [random.choice(PREDICTABLE_GOLEMS) for _ in range(length)]


def format_sequence(sequence: tuple[str, ...] | list[str]) -> str:
    return " ".join(item.title() for item in sequence) if sequence else "(empty)"


def add(a: Coord, b: Coord) -> Coord:
    return (a[0] + b[0], a[1] + b[1])


def manhattan(a: Coord, b: Coord) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])
