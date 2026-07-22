from __future__ import annotations

import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .engine import (
    bolgrot_turn,
    debug_edit,
    debug_restore_player_turn,
    initial_state,
    player_action,
    serialize,
    set_manual_spawns,
    spawn_only,
)
from .scenarios import DEFAULT_SCENARIO
from .solver import choose_rule_based_action, choose_strategy_action, find_plan_bfs, list_strategies


ROOT = Path(__file__).resolve().parent.parent
WEB_ROOT = ROOT / "web"
STATE = initial_state(DEFAULT_SCENARIO)
HISTORY = []


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def do_GET(self) -> None:
        if self.path == "/api/state":
            self.send_json(serialize_app_state())
            return
        if self.path == "/api/strategies":
            self.send_json({"strategies": list_active_strategies()})
            return
        super().do_GET()

    def do_POST(self) -> None:
        global STATE
        global HISTORY
        route = urlparse(self.path).path
        body = self.read_json()

        if route == "/api/reset":
            STATE = initial_state(DEFAULT_SCENARIO)
            HISTORY = []
            self.send_json(serialize_app_state())
            return
        if route == "/api/undo":
            if HISTORY:
                STATE = HISTORY.pop()
            self.send_json(serialize_app_state())
            return
        if route == "/api/bolgrot":
            STATE = mutate(STATE, bolgrot_turn(STATE, body.get("patternIndex")))
            self.send_json(serialize_app_state())
            return
        if route == "/api/spawn":
            STATE = mutate(STATE, spawn_only(STATE))
            self.send_json(serialize_app_state())
            return
        if route == "/api/manual-spawns":
            spawns = [tuple(pos) for pos in body.get("spawns", [])]
            STATE = mutate(STATE, set_manual_spawns(STATE, spawns))
            self.send_json(serialize_app_state())
            return
        if route == "/api/debug-edit":
            pos = tuple(body.get("pos", ()))
            if len(pos) == 2:
                STATE = mutate(STATE, debug_edit(STATE, str(body.get("tool", "")), pos))
            self.send_json(serialize_app_state())
            return
        if route == "/api/debug-restore-player":
            STATE = mutate(STATE, debug_restore_player_turn(STATE))
            self.send_json(serialize_app_state())
            return
        if route == "/api/action":
            STATE = mutate(STATE, player_action(STATE, body))
            self.send_json(serialize_app_state())
            return
        if route == "/api/rule-step":
            old_state = STATE
            if STATE.phase.value == "bolgrot":
                STATE = bolgrot_turn(STATE)
            elif STATE.phase.value == "player":
                STATE = player_action(STATE, choose_rule_based_action(STATE))
            STATE = mutate(old_state, STATE)
            self.send_json(serialize_app_state())
            return
        if route == "/api/strategy-step":
            if STATE.phase.value == "player":
                STATE = mutate(STATE, player_action(STATE, choose_strategy_action(STATE, str(body.get("strategy", "rule")))))
            self.send_json(serialize_app_state())
            return
        if route == "/api/plan":
            result = find_plan_bfs(STATE, max_depth=int(body.get("maxDepth", 8)))
            self.send_json(
                {
                    "status": result.status,
                    "statesExplored": result.states_explored,
                    "actions": list(result.actions),
                }
            )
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


def serialize_app_state():
    payload = serialize(STATE)
    payload["fight"] = "bolgrot"
    payload["canUndo"] = bool(HISTORY)
    return payload


def list_active_strategies():
    return list_strategies()


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("Serving Bolgrot simulator at http://127.0.0.1:8000")
    server.serve_forever()


if __name__ == "__main__":
    main()
