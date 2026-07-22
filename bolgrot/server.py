from __future__ import annotations

import json
from dataclasses import replace
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .engine import (
    Phase,
    debug_edit,
    initial_state,
    player_action,
    serialize,
    set_manual_spawns,
    spawn_only,
)
from .scenarios import DEFAULT_SCENARIO
from .turn_search import choose_turn_search_action


ROOT = Path(__file__).resolve().parent.parent
WEB_ROOT = ROOT / "web"
STATE = initial_state(DEFAULT_SCENARIO)
HISTORY = []
PREVIEW_TIMELINE = []


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def do_GET(self) -> None:
        if self.path == "/api/state":
            self.send_json(serialize_app_state())
            return
        super().do_GET()

    def do_POST(self) -> None:
        global STATE
        global HISTORY
        global PREVIEW_TIMELINE
        route = urlparse(self.path).path
        body = self.read_json()

        if route == "/api/reset":
            STATE = initial_state(DEFAULT_SCENARIO)
            HISTORY = []
            PREVIEW_TIMELINE = []
            self.send_json(serialize_app_state())
            return
        if route == "/api/undo":
            if HISTORY:
                STATE = HISTORY.pop()
            PREVIEW_TIMELINE = []
            self.send_json(serialize_app_state())
            return
        if route == "/api/debug-edit":
            pos = tuple(body.get("pos", ()))
            if len(pos) == 2:
                base_state = preview_base_state(body)
                STATE = mutate(STATE, debug_edit(base_state, str(body.get("tool", "")), pos))
                PREVIEW_TIMELINE = []
            self.send_json(serialize_app_state())
            return
        if route == "/api/solve-turn":
            selected_spawns = [tuple(pos) for pos in body.get("spawns", [])]
            old_state = STATE
            working_state = state_for_search(STATE, selected_spawns)
            solution, timeline, solved_state = solve_player_turn(working_state)
            STATE = mutate(old_state, solved_state)
            PREVIEW_TIMELINE = list(timeline)
            payload = serialize_app_state()
            payload["solution"] = solution
            payload["timeline"] = [serialize_preview_state(item) for item in timeline]
            self.send_json(payload)
            return
        self.send_error(404)

    def read_json(self) -> dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length))

    def send_json(self, payload: dict[str, object]) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def mutate(old_state, new_state):
    if new_state != old_state:
        HISTORY.append(old_state)
    return new_state


def preview_base_state(body):
    try:
        index = int(body.get("previewIndex", -1))
    except (TypeError, ValueError):
        return STATE
    if 0 <= index < len(PREVIEW_TIMELINE):
        return PREVIEW_TIMELINE[index]
    return STATE


def state_for_search(state, selected_spawns):
    if selected_spawns:
        return spawn_only(set_manual_spawns(state, selected_spawns))
    if state.pending_spawns:
        return spawn_only(state)
    if state.ap == 0 and state.phase in (Phase.BOLGROT, Phase.PLAYER):
        return replace(state, phase=Phase.PLAYER, ap=state.scenario.player_ap, spell_uses=(), last_move=None)
    return state


def solve_player_turn(state):
    moves = []
    timeline = [state]
    current = state
    for _ in range(30):
        if current.phase.value != "player":
            break
        action = choose_turn_search_action(current)
        next_state = player_action(current, action)
        moves.append(describe_solution_step(action, current, next_state))
        timeline.append(next_state)
        if next_state == current:
            break
        current = next_state
    return moves, timeline, current


def describe_solution_step(action, old_state, new_state):
    if action.get("kind") == "pass" or new_state == old_state:
        return {"kind": "pass", "label": "Pass turn"}

    target = tuple(action.get("target", ()))
    distance = int(action.get("distance", 1))
    spell = str(action.get("spell", "move"))
    return {
        "kind": "move",
        "spell": spell,
        "distance": distance,
        "from": old_state.player_pos,
        "to": target,
        "direction": direction_label(old_state.player_pos, target),
        "label": f"{'Dash' if distance > 1 else 'Step'} {direction_label(old_state.player_pos, target)}",
    }


def direction_label(start, target):
    dx = target[0] - start[0]
    dy = target[1] - start[1]
    if dx == 0 and dy < 0:
        return "NE"
    if dx < 0 and dy == 0:
        return "NW"
    if dx > 0 and dy == 0:
        return "SE"
    if dx == 0 and dy > 0:
        return "SW"
    return "to"


def serialize_app_state():
    payload = serialize(STATE)
    payload["fight"] = "bolgrot"
    payload["canUndo"] = bool(HISTORY)
    return payload


def serialize_preview_state(state):
    payload = serialize(state)
    payload["fight"] = "bolgrot"
    payload["canUndo"] = bool(HISTORY)
    return payload


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("Serving Bolgrot simulator at http://127.0.0.1:8000")
    server.serve_forever()


if __name__ == "__main__":
    main()
