# Bolgrot Solver

A very small local helper for the Bolgrot fire movement puzzle from Dofus.

This is not an official tool. It is not guaranteed to match every hidden game rule. In my own testing, the suggested moves have led to a win every time, but that is not a guarantee. Use it at your own risk, and if the game differs from the app, trust the game.

## Player Setup

### 1. Install Python

Use Python 3.11 or newer.

### 2. Run The App

From this folder:

```powershell
python -m bolgrot.server
```

Open:

```text
http://127.0.0.1:8000
```

### 3. Use It In The Fight

1. Click each map cell that Bolgrot marked as a spawning spot.
2. Click `Play Search`.
3. The app turns those spots into fires and shows the moves to play.
4. Use `Back` and `Next` to preview the board after each move.
5. Repeat the shown moves in Dofus.
6. On the next turn, mark the new spawning spots and run the search again.
7. If the board is wrong, use `Corrections` to fix fires, spawn spots, the player, or Bolgrot.

Important: this helper can be wrong. I do not guarantee a win.

## Controls

- `Reset`: start over.
- `Go Back`: undo the last app action.
- `Play Search`: spawn selected spots and calculate the turn.
- `Clear Spots`: clear selected spawning spots before searching.
- `Back` / `Next`: preview the calculated move sequence.
- `Corrections`: fix the board if it no longer matches the game.

## Developer Notes

There are no runtime dependencies beyond Python. The frontend is plain HTML/CSS/JavaScript served by the Python standard library.

Run tests:

```powershell
python -m pytest
```

Project layout:

```text
bolgrot/
  engine.py                 # combat state and mechanics
  scenarios.py              # map and starting positions
  server.py                 # local HTTP server and JSON API
  turn_search.py            # fixed search used by the app

web/
  index.html
  styles.css
  app.js

tests/
  test_engine.py
  test_server.py
```
