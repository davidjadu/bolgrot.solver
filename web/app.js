let state = null;
let previewStates = [];
let previewIndex = 0;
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
const previewPrevEl = document.querySelector("#preview-prev");
const previewNextEl = document.querySelector("#preview-next");
const previewStatusEl = document.querySelector("#preview-status");

document.querySelector("#reset").addEventListener("click", () => {
  clearSelectedSpawns(false);
  solutionEl.innerHTML = "";
  clearPreview();
  post("/api/reset");
});
undoEl.addEventListener("click", () => {
  clearSelectedSpawns(false);
  solutionEl.innerHTML = "";
  clearPreview();
  post("/api/undo");
});
solveTurnEl.addEventListener("click", solveTurn);
manualClearEl.addEventListener("click", clearSelectedSpawns);
debugToolsEl.addEventListener("click", handleDebugToolClick);
previewPrevEl.addEventListener("click", () => showPreview(previewIndex - 1));
previewNextEl.addEventListener("click", () => showPreview(previewIndex + 1));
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
    previewStates = payload.timeline || [];
    previewIndex = 0;
    render();
    renderSolution(payload.solution || []);
  } finally {
    solving = false;
    renderControls();
  }
}

function render() {
  const visibleState = currentBoardState();
  statusEl.textContent = `Turn ${visibleState.turn} | ${visibleState.player.ap} AP | Fires: ${visibleState.fires.length} | Spawn spots: ${visibleState.pendingSpawns.length + selectedSpawns.size}`;
  renderBoard();
  renderControls();
  renderDebugControls();
  renderLog();
}

function renderBoard() {
  board.innerHTML = "";
  const boardState = currentBoardState();
  const availableWidth = board.clientWidth || window.innerWidth;
  const availableHeight = board.clientHeight || 720;
  const isoBounds = boardState.board.isoBounds;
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

  for (const [x, y] of boardState.board.cells) {
    const el = document.createElement("div");
    el.className = `cell ${(x + y) % 2 ? "alt" : ""}`;
    el.title = "Map cell";
    el.addEventListener("click", () => handleBoardCellClick(x, y));
    placeCell(el, x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
    board.appendChild(el);
  }

  for (const pos of boardState.pendingSpawns) addToken("token spawn", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  for (const pos of boardState.fires) addToken("token fire", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  for (const pos of selectedSpawns.values()) addToken("token manual-spawn", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  if (boardState.lastMove) addMoveArrow(boardState.lastMove, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  addToken("token player", boardState.player.pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  addToken("token bolgrot", boardState.bolgrot.pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
}

function addToken(className, [x, y], originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const el = document.createElement("div");
  el.className = className;
  const center = cellCenter(x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  el.style.left = `${center.x}px`;
  el.style.top = `${center.y}px`;
  board.appendChild(el);
}

function addMoveArrow(move, originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const from = cellCenter(move.from[0], move.from[1], originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  const to = cellCenter(move.to[0], move.to[1], originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.hypot(dx, dy);
  const angle = Math.atan2(dy, dx);
  const label = document.createElement("div");
  label.className = "move-arrow-label";
  if (move.distance > 1) label.classList.add("dash");
  label.style.left = `${from.x}px`;
  label.style.top = `${from.y}px`;
  label.style.width = `${length}px`;
  label.style.transform = `rotate(${angle}rad)`;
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
  previewPrevEl.disabled = previewStates.length === 0 || previewIndex <= 0;
  previewNextEl.disabled = previewStates.length === 0 || previewIndex >= previewStates.length - 1;
  previewStatusEl.textContent = previewStates.length === 0
    ? "No search yet"
    : `${previewIndex + 1} / ${previewStates.length}`;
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
    const icon = document.createElement("span");
    icon.className = `move-icon ${step.distance > 1 ? "dash" : ""}`;
    icon.textContent = step.kind === "move" ? directionIcon(step.from, step.to) : "X";
    const text = document.createElement("span");
    text.textContent = step.kind === "move" ? (step.distance > 1 ? "Dash" : "Step") : "Pass turn";
    li.append(icon, text);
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

function handleBoardCellClick(x, y) {
  if (activeDebugTool) {
    solutionEl.innerHTML = "";
    clearPreview();
    post("/api/debug-edit", { tool: activeDebugTool, pos: [x, y] });
    return;
  }
  clearPreview();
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

function clearPreview() {
  previewStates = [];
  previewIndex = 0;
  renderControls();
}

function currentBoardState() {
  if (previewStates.length === 0) return state;
  return previewStates[previewIndex] || state;
}

function showPreview(nextIndex) {
  if (previewStates.length === 0) return;
  previewIndex = Math.max(0, Math.min(nextIndex, previewStates.length - 1));
  renderBoard();
  renderControls();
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

function handleKeyboardShortcut(event) {
  if (event.key !== "ArrowLeft") return;
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
  event.preventDefault();
  if (!state?.canUndo) return;
  clearSelectedSpawns(false);
  solutionEl.innerHTML = "";
  clearPreview();
  post("/api/undo");
}

function directionIcon(from, to) {
  const dx = Math.sign(to[0] - from[0]);
  const dy = Math.sign(to[1] - from[1]);
  if (dx === 0 && dy === -1) return "↗";
  if (dx === -1 && dy === 0) return "↖";
  if (dx === 1 && dy === 0) return "↘";
  if (dx === 0 && dy === 1) return "↙";
  return "→";
}

getState();
