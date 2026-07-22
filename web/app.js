let state = null;
let showCoords = false;
let selectedSpawns = new Map();
let activeDebugTool = null;
let solving = false;

const board = document.querySelector("#board");
const statusEl = document.querySelector("#status");
const undoEl = document.querySelector("#undo");
const solveTurnEl = document.querySelector("#solve-turn");
const manualClearEl = document.querySelector("#manual-clear");
const manualCountEl = document.querySelector("#manual-count");
const debugToolsEl = document.querySelector("#debug-tools");
const debugHelpEl = document.querySelector("#debug-help");
const logEl = document.querySelector("#log");
const solutionEl = document.querySelector("#solution");

document.querySelector("#reset").addEventListener("click", () => {
  clearSelectedSpawns(false);
  solutionEl.innerHTML = "";
  post("/api/reset");
});
undoEl.addEventListener("click", () => {
  clearSelectedSpawns(false);
  solutionEl.innerHTML = "";
  post("/api/undo");
});
document.querySelector("#debug-coords").addEventListener("click", toggleCoords);
solveTurnEl.addEventListener("click", solveTurn);
manualClearEl.addEventListener("click", clearSelectedSpawns);
debugToolsEl.addEventListener("click", handleDebugToolClick);
document.addEventListener("keydown", handleKeyboardShortcut);

async function getState() {
  state = await fetch("/api/state").then((response) => response.json());
  render();
}

async function post(url, payload = {}) {
  state = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((response) => response.json());
  render();
  return state;
}

async function solveTurn() {
  if (solving) return;
  solving = true;
  solutionEl.innerHTML = "";
  renderControls();
  try {
    const spawns = [...selectedSpawns.values()];
    clearSelectedSpawns(false);
    const payload = await post("/api/solve-turn", { spawns });
    renderSolution(payload.solution || []);
  } finally {
    solving = false;
    renderControls();
  }
}

function render() {
  statusEl.textContent = `Turn ${state.turn} | ${state.player.ap} AP | Fires: ${state.fires.length} | Spawn spots: ${state.pendingSpawns.length + selectedSpawns.size}`;
  renderBoard();
  renderControls();
  renderDebugControls();
  renderLog();
}

function renderBoard() {
  board.innerHTML = "";
  const availableWidth = board.clientWidth || window.innerWidth;
  const availableHeight = board.clientHeight || 720;
  const isoBounds = state.board.isoBounds;
  const isoWidth = isoBounds.maxU - isoBounds.minU + 1;
  const isoHeight = isoBounds.maxV - isoBounds.minV + 1;
  const horizontalFit = ((availableWidth - 48) * 2) / (isoWidth + 2);
  const verticalFit = ((availableHeight - 64) * 4) / (isoHeight + 2);
  const tileW = Math.max(24, Math.min(horizontalFit, verticalFit, 46));
  const tileH = tileW * 0.5;
  board.style.setProperty("--tile-w", `${tileW}px`);
  board.style.setProperty("--tile-h", `${tileH}px`);

  const contentWidth = isoWidth * (tileW / 2) + tileW;
  const originX = Math.max(24, (availableWidth - contentWidth) / 2);
  const originY = 48;
  const stepX = tileW / 2;
  const stepY = tileH / 2;
  board.style.minHeight = `${originY * 2 + isoHeight * stepY + tileH}px`;

  for (const [x, y] of state.board.cells) {
    const el = document.createElement("div");
    el.className = `cell ${(x + y) % 2 ? "alt" : ""}`;
    el.title = `Cell ${x},${y}`;
    el.addEventListener("click", () => handleBoardCellClick(x, y));
    placeCell(el, x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
    board.appendChild(el);
    if (showCoords) addCoordLabel(x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  }

  for (const pos of state.pendingSpawns) addToken("token spawn", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  for (const pos of state.fires) addToken("token fire", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  for (const pos of selectedSpawns.values()) addToken("token manual-spawn", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  if (state.lastMove) addMoveArrow(state.lastMove, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  addToken("token player", state.player.pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  addToken("token bolgrot", state.bolgrot.pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
}

function addToken(className, [x, y], originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const el = document.createElement("div");
  el.className = className;
  const center = cellCenter(x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  el.style.left = `${center.x}px`;
  el.style.top = `${center.y}px`;
  board.appendChild(el);
}

function addCoordLabel(x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const el = document.createElement("div");
  el.className = "coord-label";
  el.textContent = `${x},${y}`;
  const center = cellCenter(x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  el.style.left = `${center.x}px`;
  el.style.top = `${center.y}px`;
  board.appendChild(el);
}

function addMoveArrow(move, originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const from = cellCenter(move.from[0], move.from[1], originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  const to = cellCenter(move.to[0], move.to[1], originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  const label = document.createElement("div");
  label.className = "move-arrow-label";
  if (move.distance > 1) label.classList.add("dash");
  label.textContent = directionLabel(move.from, move.to);
  label.style.left = `${(from.x + to.x) / 2}px`;
  label.style.top = `${(from.y + to.y) / 2}px`;
  board.appendChild(label);
}

function placeCell(el, x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const center = cellCenter(x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  el.style.left = `${center.x - tileW / 2}px`;
  el.style.top = `${center.y - tileH / 2}px`;
}

function cellCenter(x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const localU = x - y - isoBounds.minU;
  const localV = x + y - isoBounds.minV;
  return {
    x: originX + localU * stepX + tileW / 2,
    y: originY + localV * stepY + tileH / 2,
  };
}

function renderControls() {
  solveTurnEl.disabled = solving;
  solveTurnEl.textContent = solving ? "Searching..." : "Play Search";
  undoEl.disabled = !state.canUndo || solving;
  manualClearEl.disabled = selectedSpawns.size === 0 || solving;
  manualCountEl.textContent = `${selectedSpawns.size} selected`;
}

function renderDebugControls() {
  for (const button of document.querySelectorAll(".debug-tools button")) {
    button.classList.toggle("debug-active", button.dataset.tool === activeDebugTool);
  }
  debugHelpEl.textContent = activeDebugTool
    ? `${debugToolLabel(activeDebugTool)} correction active. Click a board cell.`
    : "Use this only if the board does not match your game.";
}

function renderSolution(solution) {
  solutionEl.innerHTML = "";
  if (solution.length === 0) {
    const li = document.createElement("li");
    li.textContent = "No move found.";
    solutionEl.appendChild(li);
    return;
  }
  for (const [index, step] of solution.entries()) {
    const li = document.createElement("li");
    li.value = index + 1;
    li.textContent = step.label;
    solutionEl.appendChild(li);
  }
}

function renderLog() {
  logEl.innerHTML = "";
  for (const item of [...state.log].reverse()) {
    const li = document.createElement("li");
    li.textContent = item;
    logEl.appendChild(li);
  }
}

function toggleCoords() {
  showCoords = !showCoords;
  document.querySelector("#debug-coords").textContent = showCoords ? "Hide Coords" : "Show Coords";
  renderBoard();
}

function handleBoardCellClick(x, y) {
  if (activeDebugTool) {
    solutionEl.innerHTML = "";
    post("/api/debug-edit", { tool: activeDebugTool, pos: [x, y] });
    return;
  }
  toggleSelectedSpawn(x, y);
}

function toggleSelectedSpawn(x, y) {
  const key = cellKey(x, y);
  if (selectedSpawns.has(key)) {
    selectedSpawns.delete(key);
  } else {
    selectedSpawns.set(key, [x, y]);
  }
  renderBoard();
  renderControls();
}

function clearSelectedSpawns(shouldRender = true) {
  selectedSpawns.clear();
  if (shouldRender) {
    renderBoard();
    renderControls();
  }
}

function cellKey(x, y) {
  return `${x},${y}`;
}

function handleDebugToolClick(event) {
  const button = event.target.closest("button[data-tool]");
  if (!button) return;
  activeDebugTool = activeDebugTool === button.dataset.tool ? null : button.dataset.tool;
  renderDebugControls();
}

function debugToolLabel(tool) {
  return {
    fire: "Fire",
    spawn: "Spawn spot",
    player: "Player",
    bolgrot: "Bolgrot",
  }[tool] || "Correction";
}

function directionLabel(from, to) {
  const dx = Math.sign(to[0] - from[0]);
  const dy = Math.sign(to[1] - from[1]);
  if (dx === 0 && dy === -1) return "NE";
  if (dx === -1 && dy === 0) return "NW";
  if (dx === 1 && dy === 0) return "SE";
  if (dx === 0 && dy === 1) return "SW";
  return "?";
}

function handleKeyboardShortcut(event) {
  if (event.key !== "ArrowLeft") return;
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
  event.preventDefault();
  if (!state?.canUndo) return;
  clearSelectedSpawns(false);
  solutionEl.innerHTML = "";
  post("/api/undo");
}

getState();
