let state = null;
let showCoords = false;
let manualMode = false;
let manualSpawns = new Map();
let activeDebugTool = null;
let autoTurnRunning = false;

const board = document.querySelector("#board");
const strategyBoard = document.querySelector("#strategy-board");
const sandboxViewEl = document.querySelector("#sandbox-view");
const strategyViewEl = document.querySelector("#strategy-view");
const sandboxTabEl = document.querySelector("#tab-sandbox");
const strategyTabEl = document.querySelector("#tab-strategy");
const statusEl = document.querySelector("#status");
const undoEl = document.querySelector("#undo");
const stepActionsEl = document.querySelector("#step-actions");
const dash2ActionsEl = document.querySelector("#dash-2-actions");
const passActionEl = document.querySelector("#pass-action");
const strategyEl = document.querySelector("#strategy");
const strategyStepEl = document.querySelector("#strategy-step");
const autoTurnEl = document.querySelector("#auto-turn");
const turnTraceEl = document.querySelector("#turn-trace");
const labStrategyEl = document.querySelector("#lab-strategy");
const labStrategyStepEl = document.querySelector("#lab-strategy-step");
const labAutoTurnEl = document.querySelector("#lab-auto-turn");
const labRestorePlayerEl = document.querySelector("#lab-restore-player");
const labTurnTraceEl = document.querySelector("#lab-turn-trace");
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
const labDebugToolsEl = document.querySelector("#lab-debug-tools");
const labDebugHelpEl = document.querySelector("#lab-debug-help");
const logEl = document.querySelector("#log");
const fightSelectEl = document.querySelector("#fight-select");
const dashSectionEl = document.querySelector("#dash-section");
const stepTitleEl = document.querySelector("#step-title");
const minigolemSpellsEl = document.querySelector("#minigolem-spells");
const gainPmActionEl = document.querySelector("#gain-pm-action");
const pushActionsEl = document.querySelector("#push-actions");
const bolgrotControlsEl = document.querySelector("#bolgrot-controls");
const minigolemControlsEl = document.querySelector("#minigolem-controls");
const minigolemTurnEl = document.querySelector("#minigolem-turn");
const minigolemSequenceEl = document.querySelector("#minigolem-sequence");
const minigolemSlotsEl = document.querySelector("#minigolem-slots");

document.querySelector("#reset").addEventListener("click", () => {
  clearManualSpawns(false);
  post("/api/reset", { fight: fightSelectEl.value }, { reloadStrategies: true });
});
fightSelectEl.addEventListener("change", () => switchFight(fightSelectEl.value));
undoEl.addEventListener("click", () => {
  clearManualSpawns(false);
  post("/api/undo");
});
document.querySelector("#debug-coords").addEventListener("click", toggleCoords);
sandboxTabEl.addEventListener("click", () => setActiveTab("sandbox"));
strategyTabEl.addEventListener("click", () => setActiveTab("strategy"));
strategyStepEl.addEventListener("click", () => doStrategyMove(strategyEl));
autoTurnEl.addEventListener("click", () => autoPlayTurn(strategyEl, autoTurnEl, turnTraceEl));
labStrategyStepEl.addEventListener("click", () => doStrategyMove(labStrategyEl));
labAutoTurnEl.addEventListener("click", () => autoPlayTurn(labStrategyEl, labAutoTurnEl, labTurnTraceEl));
labRestorePlayerEl.addEventListener("click", () => post("/api/debug-restore-player"));
bolgrotTurnEl.addEventListener("click", () => post("/api/bolgrot"));
bolgrotSpawnEl.addEventListener("click", () => post("/api/spawn"));
minigolemTurnEl.addEventListener("click", () => post("/api/minigolem-turn"));
gainPmActionEl.addEventListener("click", () => {
  const action = state.legalActions.find((candidate) => candidate.kind === "spell" && candidate.spell === "gain_pm");
  if (action) post("/api/action", action);
});
document.querySelector("#seq-salt").addEventListener("click", () => appendMinigolemSequence("salt"));
document.querySelector("#seq-blood").addEventListener("click", () => appendMinigolemSequence("blood"));
document.querySelector("#seq-gold").addEventListener("click", () => appendMinigolemSequence("gold"));
document.querySelector("#seq-random-8").addEventListener("click", () => setRandomMinigolemSequence(8));
document.querySelector("#seq-random-4").addEventListener("click", () => setRandomMinigolemSequence(4));
document.querySelector("#seq-clear").addEventListener("click", () => post("/api/minigolem-sequence", { sequence: [], mode: "replace" }));
manualModeEl.addEventListener("click", toggleManualMode);
manualConfirmEl.addEventListener("click", confirmManualSpawns);
manualClearEl.addEventListener("click", clearManualSpawns);
copyPatternEl.addEventListener("click", copySelectedPattern);
debugToolsEl.addEventListener("click", handleDebugToolClick);
labDebugToolsEl.addEventListener("click", handleDebugToolClick);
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
  labStrategyEl.innerHTML = "";
  for (const strategy of payload.strategies) {
    const option = document.createElement("option");
    option.value = strategy.id;
    option.textContent = strategy.name;
    strategyEl.appendChild(option);
    labStrategyEl.appendChild(option.cloneNode(true));
  }
}

async function post(url, payload = {}, options = {}) {
  state = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((response) => response.json());
  if (options.reloadStrategies) await loadStrategies();
  render();
}

async function switchFight(fight) {
  clearManualSpawns(false);
  await post("/api/fight", { fight }, { reloadStrategies: true });
}

function render() {
  fightSelectEl.value = state.fight || "bolgrot";
  if (isMinigolem()) {
    statusEl.textContent = `Minigolem | Turn ${state.turn} | Phase: ${state.phase} | AP: ${state.player.ap} | PM: ${state.player.pm} | Vitality: ${state.player.vitality} | Blocks: ${state.blocks.length} | Queue: ${state.minigolem.predictions.length}`;
  } else {
    statusEl.textContent = `Bolgrot | Turn ${state.turn} | Phase: ${state.phase} | AP: ${state.player.ap} | Fires: ${state.fires.length} | Pending: ${state.pendingSpawns.length}`;
  }
  renderBoard();
  renderStrategyBoard();
  renderActions();
  renderBolgrotControls();
  renderMinigolemControls();
  renderDebugControls();
  renderLog();
  undoEl.disabled = !state.canUndo;
}

function renderBoard() {
  renderBoardInto(board);
}

function renderStrategyBoard() {
  renderBoardInto(strategyBoard);
}

function renderBoardInto(targetBoard) {
  targetBoard.innerHTML = "";
  const availableWidth = targetBoard.clientWidth || window.innerWidth;
  const availableHeight = targetBoard.clientHeight || 720;
  const bounds = state.board.bounds;
  const isoBounds = state.board.isoBounds;
  const isoWidth = isoBounds.maxU - isoBounds.minU + 1;
  const isoHeight = isoBounds.maxV - isoBounds.minV + 1;
  const horizontalFit = ((availableWidth - 48) * 2) / (isoWidth + 2);
  const verticalFit = ((availableHeight - 64) * 4) / (isoHeight + 2);
  const tileW = Math.max(24, Math.min(horizontalFit, verticalFit, 46));
  const tileH = tileW * 0.5;
  targetBoard.style.setProperty("--tile-w", `${tileW}px`);
  targetBoard.style.setProperty("--tile-h", `${tileH}px`);
  const contentWidth = isoWidth * (tileW / 2) + tileW;
  const originX = Math.max(24, (availableWidth - contentWidth) / 2);
  const originY = 48;
  const stepX = tileW / 2;
  const stepY = tileH / 2;
  targetBoard.style.minHeight = `${originY * 2 + isoHeight * stepY + tileH}px`;

  for (const [x, y] of state.board.cells) {
    const el = document.createElement("div");
    el.className = `cell ${(x + y) % 2 ? "alt" : ""}`;
    if (isWallCell(x, y)) el.classList.add("wall");
    el.title = `Cell ${x},${y}`;
    el.addEventListener("click", () => handleBoardCellClick(x, y));
    placeCell(el, x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
    targetBoard.appendChild(el);
    if (showCoords) addCoordLabel(targetBoard, x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  }

  if (isMinigolem()) addToken(targetBoard, "token goal", state.goal, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  for (const pos of state.blocks || []) addToken(targetBoard, "token block", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  for (const pos of state.pendingSpawns) addToken(targetBoard, "token spawn", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  for (const pos of state.fires) addToken(targetBoard, "token fire", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  for (const pos of manualSpawns.values()) addToken(targetBoard, "token manual-spawn", pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  if (state.lastMove) addMoveArrow(targetBoard, state.lastMove, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  addToken(targetBoard, "token player", state.player.pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  if (isMinigolem()) addMinigolemBlobs(targetBoard, originX, originY, stepX, stepY, tileW, tileH, isoWidth, isoHeight);
  if (!isMinigolem()) addToken(targetBoard, "token bolgrot", state.bolgrot.pos, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
}

function addToken(targetBoard, className, [x, y], originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const el = document.createElement("div");
  el.className = className;
  const center = cellCenter(x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  el.style.left = `${center.x}px`;
  el.style.top = `${center.y}px`;
  targetBoard.appendChild(el);
}

function addMinigolemBlobs(targetBoard, originX, originY, stepX, stepY, tileW, tileH, isoWidth, isoHeight) {
  const contentWidth = isoWidth * stepX + tileW;
  const contentHeight = isoHeight * stepY + tileH;
  const slotCenters = {
    north: { x: originX + contentWidth / 2, y: Math.max(20, originY - tileH * 1.3) },
    east: { x: originX + contentWidth + tileW * 0.8, y: originY + contentHeight / 2 },
    south: { x: originX + contentWidth / 2, y: originY + contentHeight + tileH * 1.3 },
    west: { x: Math.max(20, originX - tileW * 0.8), y: originY + contentHeight / 2 },
  };
  for (const [golem, slot] of Object.entries(state.minigolem.slots)) {
    const center = slotCenters[slot];
    if (!center) continue;
    const el = document.createElement("div");
    el.className = `minigolem-token ${golem}`;
    el.textContent = minigolemLabel(golem);
    el.title = `${golem} minigolem (${slot})`;
    el.style.left = `${center.x}px`;
    el.style.top = `${center.y}px`;
    targetBoard.appendChild(el);
  }
}

function minigolemLabel(golem) {
  return {
    secular: "Se",
    salt: "Sa",
    blood: "Bl",
    gold: "Go",
  }[golem] || "?";
}

function addCoordLabel(targetBoard, x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const el = document.createElement("div");
  el.className = "coord-label";
  el.textContent = `${x},${y}`;
  const center = cellCenter(x, y, originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  el.style.left = `${center.x}px`;
  el.style.top = `${center.y}px`;
  targetBoard.appendChild(el);
}

function addMoveArrow(targetBoard, move, originX, originY, stepX, stepY, tileW, tileH, isoBounds) {
  const from = cellCenter(move.from[0], move.from[1], originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  const to = cellCenter(move.to[0], move.to[1], originX, originY, stepX, stepY, tileW, tileH, isoBounds);
  const label = document.createElement("div");
  label.className = "move-arrow-label";
  if (move.distance > 1) label.classList.add("dash");
  label.textContent = arrowGlyph(move.from, move.to);
  label.style.left = `${(from.x + to.x) / 2}px`;
  label.style.top = `${(from.y + to.y) / 2}px`;
  targetBoard.appendChild(label);
}

function arrowGlyph(from, to) {
  const dx = Math.sign(to[0] - from[0]);
  const dy = Math.sign(to[1] - from[1]);
  if (dx === 0 && dy === -1) return "↗";
  if (dx === -1 && dy === 0) return "↖";
  if (dx === 1 && dy === 0) return "↘";
  if (dx === 0 && dy === 1) return "↙";
  return "→";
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
  if (isMinigolem()) {
    stepTitleEl.textContent = "Move";
    dashSectionEl.classList.add("hidden");
    minigolemSpellsEl.classList.remove("hidden");
    renderMinigolemMovePad(stepActionsEl, "move");
    renderMinigolemMovePad(pushActionsEl, "push_block");
    gainPmActionEl.disabled = !state.legalActions.some((action) => action.kind === "spell" && action.spell === "gain_pm");
  } else {
    stepTitleEl.textContent = "Step";
    dashSectionEl.classList.remove("hidden");
    minigolemSpellsEl.classList.add("hidden");
    renderMovePad(stepActionsEl, "step", 1);
    renderMovePad(dash2ActionsEl, "dash", 2);
  }
  passActionEl.disabled = !state.legalActions.some((action) => action.kind === "pass");
  strategyStepEl.disabled = state.phase !== "player" || autoTurnRunning;
  labStrategyStepEl.disabled = state.phase !== "player" || autoTurnRunning;
  autoTurnEl.disabled = state.phase !== "player" || autoTurnRunning;
  labAutoTurnEl.disabled = state.phase !== "player" || autoTurnRunning;
  autoTurnEl.textContent = autoTurnRunning ? "Auto Playing..." : "Auto Turn";
  labAutoTurnEl.textContent = autoTurnRunning ? "Auto Playing..." : "Auto Turn";
}

function renderBolgrotControls() {
  bolgrotControlsEl.classList.toggle("hidden", isMinigolem());
  if (isMinigolem()) return;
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

function renderMinigolemControls() {
  minigolemControlsEl.classList.toggle("hidden", !isMinigolem());
  if (!isMinigolem()) return;
  minigolemTurnEl.disabled = !["enemy", "player"].includes(state.phase);
  minigolemSequenceEl.innerHTML = "";
  for (const item of state.minigolem.predictions) {
    const chip = document.createElement("span");
    chip.textContent = item;
    chip.className = `sequence-chip ${item}`;
    minigolemSequenceEl.appendChild(chip);
  }
  if (state.minigolem.predictions.length === 0) {
    const empty = document.createElement("span");
    empty.className = "hint";
    empty.textContent = "No predictions queued.";
    minigolemSequenceEl.appendChild(empty);
  }
  const slots = state.minigolem.slots;
  minigolemSlotsEl.textContent = `Slots: Secular ${slots.secular}, Salt ${slots.salt}, Blood ${slots.blood}, Gold ${slots.gold}`;
}

function renderDebugControls() {
  for (const button of document.querySelectorAll(".debug-tools button")) {
    button.classList.toggle("debug-active", button.dataset.tool === activeDebugTool);
  }
  const helpText = activeDebugTool
    ? `${debugToolLabel(activeDebugTool)} tool active. Click a board cell to apply it.`
    : "Choose a debug tool, then click a board cell.";
  debugHelpEl.textContent = helpText;
  labDebugHelpEl.textContent = helpText;
}

function renderMovePad(container, spell, distance) {
  container.innerHTML = "";
  const actions = new Map(
    state.legalActions
      .filter((action) => action.kind === "move" && action.spell === spell && action.distance === distance)
      .map((action) => [action.direction.join(","), action]),
  );
  const buttons = [
    { key: "0,-1", className: "pad-up", label: "↗" },
    { key: "-1,0", className: "pad-left", label: "↖" },
    { key: "1,0", className: "pad-right", label: "↘" },
    { key: "0,1", className: "pad-down", label: "↙" },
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

function renderMinigolemMovePad(container, mode) {
  container.innerHTML = "";
  const actions = new Map(
    state.legalActions
      .filter((action) => mode === "move" ? action.kind === "move" : action.kind === "spell" && action.spell === mode)
      .map((action) => [action.direction.join(","), action]),
  );
  const buttons = [
    { key: "0,-1", className: "pad-up", label: "↗" },
    { key: "-1,0", className: "pad-left", label: "↖" },
    { key: "1,0", className: "pad-right", label: "↘" },
    { key: "0,1", className: "pad-down", label: "↙" },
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
  if (action.kind === "spell" && action.spell === "gain_pm") return "Gain 1 PM";
  if (action.kind === "spell" && action.spell === "push_block") return `push block to (${action.target[0]}, ${action.target[1]})`;
  if (action.kind === "move" && !action.spell) return `move to (${action.target[0]}, ${action.target[1]})`;
  return `${action.spell} to (${action.target[0]}, ${action.target[1]})`;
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

async function doStrategyMove(selectEl = strategyEl) {
  await post("/api/strategy-step", { strategy: selectEl.value });
}

async function autoPlayTurn(selectEl = strategyEl, buttonEl = autoTurnEl, traceEl = turnTraceEl) {
  if (autoTurnRunning || state.phase !== "player") return;
  autoTurnRunning = true;
  traceEl.innerHTML = "";
  renderActions();
  try {
    while (state.phase === "player") {
      const before = state;
      await post("/api/strategy-step", { strategy: selectEl.value });
      appendTurnTrace(traceEl, before, state);
      if (state.phase !== "player" || statesEquivalent(before, state)) break;
    }
  } finally {
    autoTurnRunning = false;
    renderActions();
  }
}

function appendTurnTrace(traceEl, before, after) {
  const item = document.createElement("span");
  if (!after.lastMove || statesEquivalent(before, after)) {
    item.className = "pass";
    item.textContent = "pass";
    traceEl.appendChild(item);
    return;
  }
  item.textContent = arrowGlyph(after.lastMove.from, after.lastMove.to);
  if (moveDistance(after.lastMove) > 1) item.classList.add("dash");
  traceEl.appendChild(item);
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
  const tool = button.dataset.tool;
  activeDebugTool = activeDebugTool === tool ? null : tool;
  if (activeDebugTool) manualMode = false;
  renderBolgrotControls();
  renderDebugControls();
}

function setActiveTab(tab) {
  const strategyActive = tab === "strategy";
  sandboxViewEl.classList.toggle("hidden", strategyActive);
  strategyViewEl.classList.toggle("hidden", !strategyActive);
  sandboxTabEl.classList.toggle("tab-active", !strategyActive);
  strategyTabEl.classList.toggle("tab-active", strategyActive);
  renderBoard();
  renderStrategyBoard();
}

function debugToolLabel(tool) {
  return {
    fire: isMinigolem() ? "Block" : "Fire",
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

function isMinigolem() {
  return state?.fight === "minigolem";
}

function isWallCell(x, y) {
  return (state.board.walls || []).some(([wallX, wallY]) => wallX === x && wallY === y);
}

function appendMinigolemSequence(item) {
  const sequence = [...state.minigolem.predictions, item];
  post("/api/minigolem-sequence", { sequence, mode: "replace" });
}

function setRandomMinigolemSequence(length) {
  const names = ["salt", "blood", "gold"];
  const sequence = Array.from({ length }, () => names[Math.floor(Math.random() * names.length)]);
  post("/api/minigolem-sequence", { sequence, mode: "replace" });
}
