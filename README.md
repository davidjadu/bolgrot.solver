# Bolgrot Combat Simulator

This is a small local web app for practicing / simulating the Bolgrot fire movement puzzle from Dofus.

Important disclaimer: this project was vibe-coded extremely hard. It is not an official tool, not a polished product, and not guaranteed to perfectly reproduce every hidden Dofus priority rule. It is a practical helper built by iterating against observed behavior. If something differs from the real fight, trust the game and fix the simulator.

## Ready-To-Use Player Setup

This section is for players who just want help passing the fight.

### 1. Install Python

You need Python installed. Python 3.11+ is fine.

### 2. Run the app

From the project folder, run:

```powershell
python -m bolgrot.server
```

Then open this in your browser:

```text
http://127.0.0.1:8000
```

### 3. Use the Strategy Lab

Go to the `Strategy Lab` tab.

Basic workflow:

1. Use the debug tools to set the current board.
2. Add fires with the fire tool.
3. Add pending spawns if needed with the pending spawn tool.
4. Move the player/Bolgrot if your position differs.
5. Click `Restore 10 AP` if the player has no AP.
6. Select a strategy, usually `Turn search`.
7. Click `Auto Turn`.
8. Repeat the shown moves in Dofus.
9. After Bolgrot creates/spawns new fires in game, update the simulator and repeat.

The simulator prints a small move trace. Normal arrows are normal steps; blue arrows are two-cell dash moves.

## Controls

- `Reset`: reset the simulator.
- `Go Back`: undo the last simulator action.
- `Show Coords`: display internal cell coordinates.
- `Bolgrot Turn`: normal Bolgrot turn: spawn pending fires, then mark the next pattern.
- `Spawn`: only converts pending spawn cells into fires.
- `Manual`: manually choose pending spawn cells.
- `Copy Pattern`: copies selected spawn cells as Python tuple syntax.
- Debug fire button: add/remove a fire.
- Debug pending spawn button: add/remove pending spawn.
- Debug player button: move the player.
- Debug Bolgrot button: move Bolgrot.

## Developer Setup

There are no runtime dependencies beyond Python. The frontend is plain HTML/CSS/JavaScript served by the Python standard library.

Run:

```powershell
python -m bolgrot.server
```

Run tests:

```powershell
python -m pytest
```

## Project Structure

```text
bolgrot/
  engine.py                 # combat state and mechanics
  scenarios.py              # map, starting positions, spawn patterns
  server.py                 # local HTTP server + JSON API
  strategies/
    base.py                 # Strategy abstract class and registry
    rule_based.py           # simple greedy baseline
    random_strategy.py      # random legal move baseline
    turn_search.py          # full current-turn search

web/
  index.html                # UI structure
  styles.css                # board/control styling
  app.js                    # browser behavior and API calls

tests/
  test_engine.py
  test_server.py
```

## Architecture

The backend keeps one in-memory immutable combat state. Engine functions take a state and return a new state:

```python
new_state = player_action(old_state, action)
```

This makes undo, testing, and strategy search easier.

The frontend does not simulate combat rules. It only:

1. draws the state returned by the backend,
2. sends button/cell-click actions to the backend,
3. redraws from the returned JSON.

## Strategies

Strategies live in separate files under `bolgrot/strategies/`.

Each strategy inherits from:

```python
class Strategy:
    id: str
    name: str

    def choose_action(self, state):
        ...
```

To add a new strategy:

1. Create a new file in `bolgrot/strategies/`.
2. Implement a `Strategy` subclass.
3. Register it with `register_strategy(...)`.
4. Import it from `bolgrot/strategies/__init__.py`.

It will then appear in the frontend strategy dropdown.

## Current Limitations

- This is not official Dofus logic.
- Some priority rules were inferred experimentally.
- Spell 3 is not implemented.
- Everything is local and in-memory; refreshing or restarting can lose current state.
- The UI is vanilla JavaScript.
