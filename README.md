# Bolgrot Solver

This is a small local web app for solving the Bolgrot fire movement puzzle from Dofus.

Important disclaimer: this project was vibe-coded extremely hard. It is not an official tool, not a polished product, and not guaranteed to perfectly reproduce every hidden Dofus priority rule. It is a practical helper built by iterating against observed behavior. If something differs from the real fight, trust the game and fix the simulator.

## Player Setup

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

### 3. Use the solver

Basic workflow:

1. Click the map cells that Bolgrot marked as spawning spots.
2. Click `Play Search`.
3. The app turns those spots into fires and searches the player turn.
4. Repeat the listed moves in Dofus.
5. After the next Bolgrot turn in game, mark the new spawning spots and repeat.
6. If the board is wrong, use the correction tools below the map.

The solver always uses the built-in `Turn search` strategy. Normal labels are one-cell steps; dash labels are two-cell moves.

## Controls

- `Reset`: reset the simulator.
- `Go Back`: undo the last simulator action.
- `Show Coords`: display internal cell coordinates.
- `Play Search`: converts selected spawning spots into fires, runs the search, and prints the moves to play.
- `Clear Spots`: clears selected spawning spots before searching.
- `Spawn Spot`: correction tool for pending spawn spots.
- `Fire`: correction tool for existing fires.
- `Player`: correction tool for the player position.
- `Bolgrot`: correction tool for Bolgrot position.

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
    turn_search.py          # current-turn search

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

This makes undo, testing, and turn search easier.

The frontend does not simulate combat rules. It only:

1. draws the state returned by the backend,
2. sends button/cell-click actions to the backend,
3. redraws from the returned JSON.

## Strategy Internals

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

The player UI does not expose strategy choices. It always calls `turn_search`.

## Limitations

- This is not official Dofus logic.
- Some priority rules were inferred experimentally.
- Spell 3 is not implemented.
- Everything is local and in-memory; refreshing or restarting resets the state.
- The UI is vanilla JavaScript.
