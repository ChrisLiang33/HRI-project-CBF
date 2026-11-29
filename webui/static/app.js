import { displayToFrame } from "./coords.js";
import { drawOverlay, drawMinimap } from "./overlay.js";
import { headTransform } from "./head.js";

const KEYS = {
  w: "tilt_up", s: "tilt_down", "=": "cell_bigger", "+": "cell_bigger", "-": "cell_smaller",
  n: "new_maze", c: "recalibrate", p: "screenshot", f: "save_frame",
};
const $ = (id) => document.getElementById(id);
let state = null;
let socket = null;

function connect() {
  socket = new WebSocket(`ws://${location.host}/ws`);
  socket.onopen = () => {
    $("conn").textContent = "connected";
    $("log").replaceChildren(); // the server re-sends recent log lines
  };
  socket.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type === "state") render(msg.state);
    if (msg.type === "log") addLog(msg);
  };
  socket.onclose = () => {
    $("conn").textContent = "disconnected, retrying…";
    $("banner").className = "offline";
    $("banner").textContent = "Lost connection to the server. Is python -m webui still running?";
    setTimeout(connect, 1000);
  };
}

function send(msg) {
  if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(msg));
}

function command(name) {
  send({ type: "command", name });
  if (name === "tilt_up" || name === "tilt_down") flashArrow(name === "tilt_up");
}

function render(s) {
  state = s;
  const phase = s.calibration.phase;
  const step = { WAIT_CENTER: "Step 1 of 2: ", WAIT_EDGE: "Step 2 of 2: " }[phase] || "";
  $("banner").textContent = step + s.prompt;
  $("banner").className = phase === "CALIBRATED" ? "done" : "";
  drawOverlay($("overlay"), s);
  drawMinimap($("minimap"), s);
  $("minimap-caption").textContent = s.maze
    ? `${s.maze.cols} × ${s.maze.rows} · cell ${s.maze.cell_px} px · k ${s.k}`
    : "No maze yet — calibrate first";
  $("head-shape").style.transform = headTransform({ pitch: s.pitch }).css;
  $("pitch").textContent = `pitch ${s.pitch}° (${s.backend})`;
}

function addLog(record) {
  const log = $("log");
  const li = document.createElement("li");
  const time = document.createElement("time");
  time.textContent = record.time;
  li.className = record.level;
  li.append(time, record.text);
  log.append(li);
  if (log.children.length > 200) log.firstChild.remove();
  log.scrollTop = log.scrollHeight;
}

// Small arrows next to the head; red if the head is already at its limit.
let arrowTimer;
function flashArrow(up) {
  const atLimit = state && (up ? state.pitch <= -state.pitch_limit : state.pitch >= state.pitch_limit);
  $("arrow").textContent = up ? "▲" : "▼";
  $("arrow").className = atLimit ? "limit" : "";
  clearTimeout(arrowTimer);
  arrowTimer = setTimeout(() => { $("arrow").textContent = ""; }, 500);
}

// Clicks on the video calibrate; convert them from screen to frame pixels first.
$("video-box").onclick = (event) => {
  if (!state) return;
  const r = $("video").getBoundingClientRect();
  const p = displayToFrame(event.clientX - r.left, event.clientY - r.top, r, state.frame);
  if (p) send({ type: "click", x: p.x, y: p.y });
};

// If the video stream drops, try again in a second.
$("video").onerror = () => setTimeout(() => { $("video").src = `/video.mjpg?${Date.now()}`; }, 1000);

new ResizeObserver(() => { if (state) drawOverlay($("overlay"), state); }).observe($("video-box"));

document.querySelectorAll("[data-cmd]").forEach((button) => {
  button.onclick = () => command(button.dataset.cmd);
});

document.onkeydown = (event) => {
  if (event.metaKey || event.ctrlKey || event.altKey) return; // leave browser shortcuts alone
  if (event.target.matches("input, textarea, select")) return;
  const name = KEYS[event.key.toLowerCase()];
  if (name) {
    event.preventDefault();
    command(name);
  }
};

connect();
