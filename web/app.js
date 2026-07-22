let state = null;
let showCoords = false;
let manualMode = false;
let manualSpawns = new Map();
let activeDebugTool = null;
let autoTurnRunning = false;

const board = document.querySelector("#board");
const statusEl = document.querySelector("#status");
const undoEl = document.querySelector("#undo");
const stepActionsEl = document.querySelector("#step-actions");
const dash2ActionsEl = document.querySelector("#dash-2-actions");
const passActionEl = document.querySelector("#pass-action");
const strategyEl = document.querySelector("#strategy");
const strategyStepEl = document.querySelector("#strategy-step");
const autoTurnEl = document.querySelector("#auto-turn");
const turnTraceEl = document.querySelector("#turn-trace");
const bolgrotTurnEl = document.querySelector("#bolgrot-turn");
const bolgrotSpawnEl = document.querySelector("#bolgrot-spawn");
const patternActionsEl = document.querySelector("#pattern-actions");
const manualModeEl = document.querySelector("#manual-mode");
const manualConfirmEl = document.querySelector("#manual-confirm");
const manualClearEl = document.querySelector("#manual-clear");
const manualCountEl = document.querySelector("#manual-count");
const copyPatternEl = document.querySelector("#copy-pattern");
const patternOutputEl = document.querySelector("#pattern-output");
const debugToolsEl = document.querySelector("#debug-tools");
const debugHelpEl = document.querySelector("#debug-help");
const logEl = document.querySelector("#log");

document.querySelector("#reset").addEventListener("click", () => {
  clearManualSpawns(false);
  post("/api/reset");
});
undoEl.addEventListener("click", () => {
  clearManualSpawns(false);
  post("/api/undo");
});
document.querySelector("#debug-coords").addEventListener("click", toggleCoords);
document.querySelector("#restore-player").addEventListener("click", () => post("/api/debug-restore-player"));
strategyStepEl.addEventListener("click", () => doStrategyMove());
autoTurnEl.addEventListener("click", () => autoPlayTurn());
bolgrotTurnEl.addEventListener("click", () => post("/api/bolgrot"));
bolgrotSpawnEl.addEventListener("click", () => post("/api/spawn"));
manualModeEl.addEventListener("click", toggleManualMode);
manualConfirmEl.addEventListener("click", confirmManualSpawns);
manualClearEl.addEventListener("click", clearManualSpawns);
copyPatternEl.addEventListener("click", copySelectedPattern);
debugToolsEl.addEventListener("click", handleDebugToolClick);
document.addEventListener("keydown", handleKeyboardShortcut);
passActionEl.addEventListener("click", () => {
  const action = state.legalActions.find((candidate) => candidate.kind === "pass");
  if (action) post("/api/action", action);
});

async function getState() {
  await loadStrategies();
  state = await fetch("/api/state").then((response) => response.json());
  render();
}

async function loadStrategies() {
  const payload = await fetch("/api/strategies").then((response) => response.json());
  strategyEl.innerHTML = "";
  for (const strategy of payload.strategies) {
    const option = document.createElement("option");
    option.value = strategy.id;
    option.textContent = strategy.name;
    strategyEl.appendChild(option);
  }
  strategyEl.value = "turn_search";
}

async function post(url, payload = {}) {
  state = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((response) => response.json());
  render();
}

function render() {
  statusEl.textContent = `Turn ${state.turn} | Phase: ${state.phase} | AP: ${state.player.ap} | Fires: ${state.fires.length} | Pending: ${state.pendingSpawns.length}`;
  renderBoard();
  renderActions();
  renderBolgrotControls();
  renderDebugControls();
  renderLog();
  undoEl.disabled = !state.canUndo;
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
  for (const pos of manualSpawns.values()) addToken("token manual-spawn", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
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
  label.textContent = arrowGlyph(move.from, move.to);
  label.style.left = `${(from.x + to.x) / 2}px`;
  label.style.top = `${(from.y + to.y) / 2}px`;
  board.appendChild(label);
}

function arrowGlyph(from, to) {
  const dx = Math.sign(to[0] - from[0]);
  const dy = Math.sign(to[1] - from[1]);
  if (dx === 0 && dy === -1) return "NE";
  if (dx === -1 && dy === 0) return "NW";
  if (dx === 1 && dy === 0) return "SE";
  if (dx === 0 && dy === 1) return "SW";
  return "?";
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

function renderActions() {
  renderMovePad(stepActionsEl, "step", 1);
  renderMovePad(dash2ActionsEl, "dash", 2);
  passActionEl.disabled = !state.legalActions.some((action) => action.kind === "pass");
  strategyStepEl.disabled = state.phase !== "player" || autoTurnRunning;
  autoTurnEl.disabled = state.phase !== "player" || autoTurnRunning;
  autoTurnEl.textContent = autoTurnRunning ? "Auto Playing..." : "Auto Turn";
}

function renderMovePad(container, spell, distance) {
  container.innerHTML = "";
  const actions = new Map(
    state.legalActions
      .filter((action) => action.kind === "move" && action.spell === spell && action.distance === distance)
      .map((action) => [action.direction.join(","), action]),
  );
  const buttons = [
    { key: "0,-1", className: "pad-up", label: "NE" },
    { key: "-1,0", className: "pad-left", label: "NW" },
    { key: "1,0", className: "pad-right", label: "SE" },
    { key: "0,1", className: "pad-down", label: "SW" },
  ];

  for (const buttonConfig of buttons) {
    const action = actions.get(buttonConfig.key);
    const button = document.createElement("button");
    button.className = buttonConfig.className;
    button.textContent = buttonConfig.label;
    button.title = action ? labelAction(action) : "Unavailable";
    button.disabled = !action;
    if (action) button.addEventListener("click", () => post("/api/action", action));
    container.appendChild(button);
  }
}

function labelAction(action) {
  if (action.kind === "pass") return "Pass turn";
  return `${action.spell} to (${action.target[0]}, ${action.target[1]})`;
}

function renderBolgrotControls() {
  patternActionsEl.innerHTML = "";
  for (let index = 0; index < 6; index += 1) {
    const button = document.createElement("button");
    button.textContent = `${index + 1}`;
    button.title = `Use spawn pattern ${index + 1}`;
    button.addEventListener("click", () => {
      clearManualSpawns();
      post("/api/bolgrot", { patternIndex: index });
    });
    patternActionsEl.appendChild(button);
  }
  manualModeEl.textContent = manualMode ? "Picking" : "Manual";
  manualModeEl.classList.toggle("manual-active", manualMode);
  manualConfirmEl.disabled = manualSpawns.size === 0;
  manualClearEl.disabled = manualSpawns.size === 0;
  copyPatternEl.disabled = manualSpawns.size === 0;
  patternOutputEl.value = formatPattern();
  manualCountEl.textContent = `${manualSpawns.size} selected`;
}

function renderDebugControls() {
  for (const button of document.querySelectorAll(".debug-tools button")) {
    button.classList.toggle("debug-active", button.dataset.tool === activeDebugTool);
  }
  debugHelpEl.textContent = activeDebugTool
    ? `${debugToolLabel(activeDebugTool)} tool active. Click a board cell to apply it.`
    : "Choose a tool, then click a board cell.";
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

async function doStrategyMove() {
  await post("/api/strategy-step", { strategy: strategyEl.value });
}

async function autoPlayTurn() {
  if (autoTurnRunning || state.phase !== "player") return;
  autoTurnRunning = true;
  turnTraceEl.innerHTML = "";
  renderActions();
  try {
    while (state.phase === "player") {
      const before = state;
      await post("/api/strategy-step", { strategy: strategyEl.value });
      appendTurnTrace(before, state);
      if (state.phase !== "player" || statesEquivalent(before, state)) break;
    }
  } finally {
    autoTurnRunning = false;
    renderActions();
  }
}

function appendTurnTrace(before, after) {
  const item = document.createElement("span");
  if (!after.lastMove || statesEquivalent(before, after)) {
    item.className = "pass";
    item.textContent = "pass";
    turnTraceEl.appendChild(item);
    return;
  }
  item.textContent = arrowGlyph(after.lastMove.from, after.lastMove.to);
  if (moveDistance(after.lastMove) > 1) item.classList.add("dash");
  turnTraceEl.appendChild(item);
}

function moveDistance(move) {
  return Math.abs(move.to[0] - move.from[0]) + Math.abs(move.to[1] - move.from[1]);
}

function statesEquivalent(a, b) {
  return JSON.stringify({
    phase: a.phase,
    turn: a.turn,
    player: a.player.pos,
    fires: a.fires,
    pending: a.pendingSpawns,
    ap: a.player.ap,
  }) === JSON.stringify({
    phase: b.phase,
    turn: b.turn,
    player: b.player.pos,
    fires: b.fires,
    pending: b.pendingSpawns,
    ap: b.player.ap,
  });
}

function toggleManualMode() {
  manualMode = !manualMode;
  if (manualMode) activeDebugTool = null;
  renderBolgrotControls();
  renderDebugControls();
}

function handleBoardCellClick(x, y) {
  if (activeDebugTool) {
    post("/api/debug-edit", { tool: activeDebugTool, pos: [x, y] });
    return;
  }
  if (manualMode) toggleManualSpawn(x, y);
}

function toggleManualSpawn(x, y) {
  const key = cellKey(x, y);
  if (manualSpawns.has(key)) {
    manualSpawns.delete(key);
  } else {
    manualSpawns.set(key, [x, y]);
  }
  renderBoard();
  renderBolgrotControls();
}

async function confirmManualSpawns() {
  if (manualSpawns.size === 0) return;
  const spawns = [...manualSpawns.values()];
  manualMode = false;
  clearManualSpawns(false);
  await post("/api/manual-spawns", { spawns });
}

function clearManualSpawns(shouldRender = true) {
  manualSpawns.clear();
  patternOutputEl.value = "";
  if (shouldRender) {
    renderBoard();
    renderBolgrotControls();
  }
}

function cellKey(x, y) {
  return `${x},${y}`;
}

async function copySelectedPattern() {
  const pattern = formatPattern();
  patternOutputEl.value = pattern;
  patternOutputEl.select();
  if (navigator.clipboard) {
    await navigator.clipboard.writeText(pattern);
  }
}

function formatPattern() {
  const cells = [...manualSpawns.values()].sort((a, b) => a[1] - b[1] || a[0] - b[0]);
  if (cells.length === 0) return "";
  return `(${cells.map(([x, y]) => `(${x}, ${y})`).join(", ")})`;
}

function handleDebugToolClick(event) {
  const button = event.target.closest("button[data-tool]");
  if (!button) return;
  activeDebugTool = activeDebugTool === button.dataset.tool ? null : button.dataset.tool;
  if (activeDebugTool) manualMode = false;
  renderBolgrotControls();
  renderDebugControls();
}

function debugToolLabel(tool) {
  return {
    fire: "Fire",
    spawn: "Pending spawn",
    player: "Player",
    bolgrot: "Bolgrot",
  }[tool] || "Debug";
}

function handleKeyboardShortcut(event) {
  if (event.key !== "ArrowLeft") return;
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
  event.preventDefault();
  if (!state?.canUndo) return;
  clearManualSpawns(false);
  post("/api/undo");
}

getState();
