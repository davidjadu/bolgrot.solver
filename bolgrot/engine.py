from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
Coord = tuple[int, int]


class Phase(str, Enum):
    BOLGROT = "bolgrot"
    PLAYER = "player"
    WON = "won"
    LOST = "lost"


@dataclass(frozen=True)
class Spell:
    id: str
    name: str
    ap_cost: int
    max_uses: int | None
    distances: tuple[int, ...]


@dataclass(frozen=True)
class Scenario:
    width: int
    height: int
    player_start: Coord
    bolgrot_pos: Coord
    spawn_patterns: tuple[tuple[Coord, ...], ...]
    playable_cells: frozenset[Coord] | None = None
    spawn_turns: int = 7
    player_vitality: int = 40
    player_ap: int = 10


@dataclass(frozen=True)
class State:
    scenario: Scenario
    phase: Phase
    turn: int
    player_pos: Coord
    fires: frozenset[Coord]
    pending_spawns: tuple[Coord, ...]
    ap: int
    spell_uses: tuple[tuple[str, int], ...]
    log: tuple[str, ...]
    last_move: tuple[Coord, Coord, str, int] | None = None

    @property
    def spell_use_map(self) -> dict[str, int]:
        return dict(self.spell_uses)


SPELLS: dict[str, Spell] = {
    "step": Spell("step", "Sort 1: adjacent move", 1, None, (1,)),
    "dash": Spell("dash", "Sort 2: one/two-cell move", 2, 2, (1, 2)),
}

CARDINALS: tuple[Coord, ...] = ((1, 0), (0, -1), (-1, 0), (0, 1))
SPAWN_FALLBACK_DIRECTIONS: tuple[Coord, ...] = ((0, -1), (-1, 0), (0, 1), (1, 0))
NEIGHBORS_8: tuple[Coord, ...] = (
    (-1, -1),
    (0, -1),
    (1, -1),
    (-1, 0),
    (1, 0),
    (-1, 1),
    (0, 1),
    (1, 1),
)


def initial_state(scenario: Scenario) -> State:
    return State(
        scenario=scenario,
        phase=Phase.BOLGROT,
        turn=1,
        player_pos=scenario.player_start,
        fires=frozenset(),
        pending_spawns=(),
        ap=0,
        spell_uses=(),
        log=("Combat starts. Bolgrot acts first.",),
        last_move=None,
    )


def in_bounds(scenario: Scenario, pos: Coord) -> bool:
    x, y = pos
    if not (0 <= x < scenario.width and 0 <= y < scenario.height):
        return False
    if scenario.playable_cells is None:
        return True
    return pos in scenario.playable_cells


def add(a: Coord, b: Coord) -> Coord:
    return (a[0] + b[0], a[1] + b[1])


def scale(direction: Coord, amount: int) -> Coord:
    return (direction[0] * amount, direction[1] * amount)


def legal_actions(state: State) -> list[dict[str, object]]:
    if state.phase != Phase.PLAYER:
        return []

    actions: list[dict[str, object]] = [{"kind": "pass"}]
    uses = state.spell_use_map
    for spell in SPELLS.values():
        if state.ap < spell.ap_cost:
            continue
        if spell.max_uses is not None and uses.get(spell.id, 0) >= spell.max_uses:
            continue
        for direction in CARDINALS:
            for distance in spell.distances:
                target = add(state.player_pos, scale(direction, distance))
                if path_is_clear(state.scenario, state.player_pos, direction, distance, state.scenario.bolgrot_pos, state.fires):
                    actions.append(
                        {
                            "kind": "move",
                            "spell": spell.id,
                            "direction": direction,
                            "distance": distance,
                            "target": target,
                        }
                    )
    return actions


def bolgrot_turn(state: State, pattern_index: int | None = None) -> State:
    if state.phase not in (Phase.BOLGROT, Phase.PLAYER):
        return state

    log = list(state.log)
    fires, spawn_log = spawn_pending_fires(state)
    log.extend(spawn_log)

    pending: tuple[Coord, ...] = ()
    if state.turn <= state.scenario.spawn_turns:
        index = pattern_index if pattern_index is not None else (state.turn - 1) % len(state.scenario.spawn_patterns)
        raw_pattern = state.scenario.spawn_patterns[index % len(state.scenario.spawn_patterns)]
        pending, relocation_log = resolve_spawn_marks(state, raw_pattern, fires)
        log.extend(relocation_log)
        log.append(f"Bolgrot marks {len(pending)} fire spawn cells.")
    else:
        log.append("Bolgrot passes.")

    return replace(
        state,
        phase=Phase.PLAYER,
        fires=frozenset(fires),
        pending_spawns=pending,
        ap=state.scenario.player_ap,
        spell_uses=(),
        log=tuple(log),
        last_move=None,
    )


def spawn_only(state: State) -> State:
    if state.phase not in (Phase.BOLGROT, Phase.PLAYER):
        return state
    fires, spawn_log = spawn_pending_fires(state)
    if not spawn_log:
        spawn_log = ("No pending fires to spawn.",)
    return replace(
        state,
        phase=Phase.PLAYER,
        fires=frozenset(fires),
        pending_spawns=(),
        ap=state.scenario.player_ap,
        spell_uses=(),
        log=state.log + tuple(spawn_log),
        last_move=None,
    )


def spawn_pending_fires(state: State) -> tuple[set[Coord], tuple[str, ...]]:
    fires = set(state.fires)
    if not state.pending_spawns:
        return fires, ()
    spawned = 0
    skipped = 0
    for pos in state.pending_spawns:
        if pos in fires or pos == state.player_pos or pos == state.scenario.bolgrot_pos:
            skipped += 1
            continue
        fires.add(pos)
        spawned += 1
    log = [f"{spawned} pending fires spawn."]
    if skipped:
        log.append(f"{skipped} blocked pending fire spawns are skipped.")
    return fires, tuple(log)


def resolve_spawn_marks(
    state: State,
    raw_pattern: tuple[Coord, ...],
    current_fires: set[Coord],
) -> tuple[tuple[Coord, ...], tuple[str, ...]]:
    occupied = set(current_fires) | {state.player_pos, state.scenario.bolgrot_pos}
    resolved: list[Coord] = []
    log: list[str] = []
    for pos in raw_pattern:
        if not in_bounds(state.scenario, pos):
            log.append(f"Warning: spawn mark {pos} is outside the playable map and is skipped.")
            continue
        if pos not in occupied and pos not in resolved:
            resolved.append(pos)
            continue
        replacement = first_available_spawn_fallback(state.scenario, pos, occupied | set(resolved))
        if replacement is None:
            log.append(f"Warning: spawn mark {pos} is blocked and all two-cell fallback positions are blocked.")
            continue
        resolved.append(replacement)
        log.append(f"Spawn mark {pos} is blocked; relocated to {replacement}.")
    return tuple(resolved), tuple(log)


def first_available_spawn_fallback(scenario: Scenario, pos: Coord, occupied: set[Coord]) -> Coord | None:
    for direction in SPAWN_FALLBACK_DIRECTIONS:
        candidate = add(pos, scale(direction, 2))
        if in_bounds(scenario, candidate) and candidate not in occupied:
            return candidate
    return None


def set_manual_spawns(state: State, spawns: list[Coord]) -> State:
    if state.phase not in (Phase.BOLGROT, Phase.PLAYER):
        return state
    valid_spawns = tuple(pos for pos in spawns if in_bounds(state.scenario, pos))
    return replace(
        state,
        phase=Phase.PLAYER,
        pending_spawns=valid_spawns,
        ap=state.scenario.player_ap,
        spell_uses=(),
        log=state.log + (f"Bolgrot manually marks {len(valid_spawns)} fire spawn cells.",),
        last_move=None,
    )


def debug_edit(state: State, tool: str, pos: Coord) -> State:
    if not in_bounds(state.scenario, pos):
        return state
    if tool == "fire":
        fires = set(state.fires)
        if pos in fires:
            fires.remove(pos)
        elif pos != state.player_pos and pos != state.scenario.bolgrot_pos:
            fires.add(pos)
        return replace(state, fires=frozenset(fires), last_move=None, log=state.log + (f"Debug toggles fire at {pos}.",))
    if tool == "spawn":
        pending = list(state.pending_spawns)
        if pos in pending:
            pending.remove(pos)
        elif pos != state.player_pos and pos != state.scenario.bolgrot_pos:
            pending.append(pos)
        return replace(state, pending_spawns=tuple(pending), last_move=None, log=state.log + (f"Debug toggles pending spawn at {pos}.",))
    if tool == "player":
        if pos == state.scenario.bolgrot_pos:
            return state
        return replace(state, player_pos=pos, last_move=None, log=state.log + (f"Debug moves player to {pos}.",))
    if tool == "bolgrot":
        if pos == state.player_pos:
            return state
        scenario = replace(state.scenario, bolgrot_pos=pos)
        return replace(state, scenario=scenario, last_move=None, log=state.log + (f"Debug moves Bolgrot to {pos}.",))
    return state


def debug_restore_player_turn(state: State) -> State:
    return replace(
        state,
        phase=Phase.PLAYER,
        ap=state.scenario.player_ap,
        spell_uses=(),
        last_move=None,
        log=state.log + ("Debug restores player turn AP.",),
    )


def player_action(state: State, action: dict[str, object]) -> State:
    if state.phase != Phase.PLAYER:
        return state
    if action.get("kind") == "pass":
        next_state = replace(
            state,
            phase=Phase.BOLGROT,
            turn=state.turn + 1,
            ap=0,
            log=state.log + ("Player passes.",),
            last_move=None,
        )
        return maybe_win(next_state)

    if action.get("kind") != "move":
        return state

    spell_id = str(action["spell"])
    target = tuple(action["target"])  # type: ignore[arg-type]
    spell = SPELLS[spell_id]
    uses = state.spell_use_map
    if state.ap < spell.ap_cost:
        return state
    if spell.max_uses is not None and uses.get(spell.id, 0) >= spell.max_uses:
        return state
    action_path = infer_action_path(state.player_pos, target, action)
    if action_path is None:
        return state
    action_direction, action_distance = action_path
    if add(state.player_pos, scale(action_direction, action_distance)) != target:
        return state
    if not path_is_clear(state.scenario, state.player_pos, action_direction, action_distance, state.scenario.bolgrot_pos, state.fires):
        return state

    fires = set(state.fires)
    log = list(state.log)
    move_arrow = direction_arrow(action_direction)
    if target in fires:
        push_result = push_after_kill(state.scenario, target, fires, state.scenario.bolgrot_pos)
        if push_result is None:
            return lose(state, f"Fire killed at {target}, but the push caused a blocking collision.")
        pushed, pushed_count = push_result
        fires = pushed
        log.append(f"Player moves {move_arrow} to {target} and kills a fire, pushing {pushed_count} nearby fires first.")
    else:
        log.append(f"Player moves {move_arrow} to {target}.")

    moved_fires = chase_player(state.scenario, fires, target)
    if target in moved_fires:
        return lose(
            replace(state, player_pos=target, fires=frozenset(moved_fires), log=tuple(log)),
            f"A fire reaches the player at {target}.",
        )

    new_uses = dict(uses)
    new_uses[spell_id] = new_uses.get(spell_id, 0) + 1
    next_state = replace(
        state,
        player_pos=target,
        fires=frozenset(moved_fires),
        ap=state.ap - spell.ap_cost,
        spell_uses=tuple(sorted(new_uses.items())),
        log=tuple(log),
        last_move=(state.player_pos, target, spell_id, action_distance),
    )
    return maybe_win(next_state)


def push_after_kill(scenario: Scenario, killed: Coord, fires: set[Coord], bolgrot_pos: Coord) -> tuple[set[Coord], int] | None:
    fires.remove(killed)
    pushed = set(fires)
    pushed_count = 0
    for fire in sorted(fires, key=lambda pos: priority_key(pos, killed)):
        if max(abs(fire[0] - killed[0]), abs(fire[1] - killed[1])) != 1:
            continue
        direction = (sign(fire[0] - killed[0]), sign(fire[1] - killed[1]))
        target = add(fire, direction)
        if not in_bounds(scenario, target) or target == bolgrot_pos or target in pushed:
            return None
        pushed.remove(fire)
        pushed.add(target)
        pushed_count += 1
    return pushed, pushed_count


def path_is_playable(scenario: Scenario, start: Coord, direction: Coord, distance: int) -> bool:
    for step in range(1, distance + 1):
        if not in_bounds(scenario, add(start, scale(direction, step))):
            return False
    return True


def path_is_clear(
    scenario: Scenario,
    start: Coord,
    direction: Coord,
    distance: int,
    blocked: Coord,
    fires: frozenset[Coord],
) -> bool:
    for step in range(1, distance + 1):
        pos = add(start, scale(direction, step))
        if not in_bounds(scenario, pos) or pos == blocked:
            return False
        if step < distance and pos in fires:
            return False
    return True


def infer_action_path(start: Coord, target: Coord, action: dict[str, object]) -> tuple[Coord, int] | None:
    if "direction" in action and "distance" in action:
        return tuple(action["direction"]), int(action["distance"])  # type: ignore[arg-type, return-value]
    dx = target[0] - start[0]
    dy = target[1] - start[1]
    if dx != 0 and dy != 0:
        return None
    distance = abs(dx) + abs(dy)
    if distance == 0:
        return None
    return (sign(dx), sign(dy)), distance


def chase_player(scenario: Scenario, fires: set[Coord], player_pos: Coord) -> set[Coord]:
    stationary = set(fires)
    moved: set[Coord] = set()
    for fire in sorted(fires, key=lambda pos: priority_key(pos, player_pos)):
        stationary.discard(fire)
        target = chase_step(fire, player_pos)
        if not in_bounds(scenario, target) or target in moved or target in stationary:
            moved.add(fire)
        else:
            moved.add(target)
    return moved


def chase_step(fire: Coord, player_pos: Coord) -> Coord:
    dx = player_pos[0] - fire[0]
    dy = player_pos[1] - fire[1]
    if dx == 0 and dy == 0:
        return fire
    if abs(dx) == abs(dy) and dx != 0:
        return (fire[0] + sign(dx), fire[1] + sign(dy))
    if abs(dx) >= abs(dy):
        return (fire[0] + sign(dx), fire[1])
    return (fire[0], fire[1] + sign(dy))


def priority_key(pos: Coord, target: Coord) -> tuple[int, int, int]:
    dx = pos[0] - target[0]
    distance = abs(dx) + abs(pos[1] - target[1])
    # Dofus applies inside-out priority; equal-distance ties are mirrored:
    # right-side fires scan from top to bottom, left-side fires from bottom to top.
    y_tiebreak = pos[1] if dx >= 0 else -pos[1]
    return (distance, y_tiebreak, pos[0])


def maybe_win(state: State) -> State:
    if state.phase == Phase.BOLGROT and state.turn > state.scenario.spawn_turns + 1 and not state.fires and not state.pending_spawns:
        return replace(state, phase=Phase.WON, log=state.log + ("No fires remain after Bolgrot's active turns. Win.",))
    return state


def lose(state: State, reason: str) -> State:
    return replace(state, phase=Phase.LOST, log=state.log + (reason,))


def sign(value: int) -> int:
    if value < 0:
        return -1
    if value > 0:
        return 1
    return 0


def direction_arrow(direction: Coord) -> str:
    return {
        (0, -1): "↗",
        (-1, 0): "↖",
        (1, 0): "↘",
        (0, 1): "↙",
    }.get(direction, "→")


def serialize(state: State) -> dict[str, object]:
    cells = state.scenario.playable_cells
    if cells is None:
        cells = frozenset((x, y) for y in range(state.scenario.height) for x in range(state.scenario.width))
    min_x = min(x for x, _ in cells)
    max_x = max(x for x, _ in cells)
    min_y = min(y for _, y in cells)
    max_y = max(y for _, y in cells)
    min_u = min(x - y for x, y in cells)
    max_u = max(x - y for x, y in cells)
    min_v = min(x + y for x, y in cells)
    max_v = max(x + y for x, y in cells)
    return {
        "phase": state.phase.value,
        "turn": state.turn,
        "player": {"pos": state.player_pos, "ap": state.ap, "vitality": state.scenario.player_vitality},
        "bolgrot": {"pos": state.scenario.bolgrot_pos},
        "fires": sorted(state.fires),
        "pendingSpawns": list(state.pending_spawns),
        "spellUses": dict(state.spell_uses),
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
            "bounds": {"minX": min_x, "maxX": max_x, "minY": min_y, "maxY": max_y},
            "isoBounds": {"minU": min_u, "maxU": max_u, "minV": min_v, "maxV": max_v},
        },
        "legalActions": legal_actions(state),
    }
