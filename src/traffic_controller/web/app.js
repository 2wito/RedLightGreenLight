// Reads the controller state again and again and updates the page.

import { createAlerts } from "./alerts.js";
import { showComparison } from "./comparison.js";
import { createDemo } from "./demo.js";
import { createIntersection } from "./intersection.js";
import { APPROACHES, MODES, PHASES, REASONS, TURNS } from "./labels.js";

const REFRESH_MS = 1000;
const FASTEST_REFRESH_MS = 250; // when the demo runs faster than real time
const DECISIONS_SHOWN = 8;

const byId = (id) => document.getElementById(id);
const showAlerts = createAlerts(byId("alerts"));
const timeFormat = new Intl.DateTimeFormat("he-IL", { timeStyle: "medium" });
let actionError = "";
let latestRefresh = 0;
let decisionsReadAt = -Infinity;
let demo = null;
let drawSmart;
let drawFixed;

async function request(path, method = "GET", body) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body && JSON.stringify(body),
    signal: AbortSignal.timeout(5000),
  });
  if (!response.ok) {
    throw Object.assign(new Error(path), { status: response.status });
  }
  return response.status === 204 ? null : response.json();
}

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

function headline({ stage, phase, next_phase: next }) {
  if (stage === "green") return `ירוק: ${PHASES[phase]}`;
  if (stage === "yellow") return `צהוב: ${PHASES[phase]}`;
  return next ? `אדום לכולם, ומיד ${PHASES[next]}` : "אדום לכולם";
}

function detail(state) {
  if (!state.vehicles) {
    return "אין נתונים אמינים מהחיישנים, ולכן הירוק מתחלף בזמנים קבועים.";
  }
  if (state.stage === "yellow" && state.next_phase) {
    return `הבא בתור: ${PHASES[state.next_phase]}`;
  }
  return `${Math.floor(state.stage_seconds)} שניות במצב הזה`;
}

function showState(state, street) {
  byId("sign").dataset.mode = state.mode;
  byId("mode").textContent = MODES[state.mode];
  byId("headline").textContent = headline(state);
  byId("detail").textContent = detail(state);
  byId("smart-light").textContent = headline(state);
  drawSmart(state, street, demo?.speed());
  showAlerts(state.alerts);
  showEmergencies(state.emergencies);
}

function endEmergency(id) {
  return request(`/emergencies/${encodeURIComponent(id)}`, "DELETE");
}

function showEmergencies(emergencies) {
  const list = byId("emergencies");
  const key = JSON.stringify(emergencies);
  if (list.dataset.key === key) return; // keeps the focus on its buttons
  list.dataset.key = key;
  list.replaceChildren(...emergencies.map((item) => {
    const row = element("li", "");
    const button = element("button", "הרכב עבר");
    button.type = "button";
    button.addEventListener("click", () => act(() =>
      endEmergency(item.vehicle_id)));
    row.append(
      element("span", `מ${APPROACHES[item.approach]}, ${TURNS[item.turn]}`),
      button);
    return row;
  }));
}

function showDecisions(decisions) {
  byId("no-decisions").hidden = decisions.length > 0;
  byId("decisions").replaceChildren(...decisions.map((item) => {
    const row = element("li", "");
    const time = element("time", timeFormat.format(new Date(item.decided_at)));
    time.dateTime = item.decided_at;
    row.append(
      time,
      element("strong", PHASES[item.phase]),
      element("span", REASONS[item.reason], "reason"),
      element("span", `${Math.round(item.green_seconds)} שנ׳`, "seconds"));
    return row;
  }));
}

function showFixed(comparison, emergencies) {
  byId("fixed-light").textContent = headline(comparison.fixed);
  // It gets the same ambulance, but its signals do nothing about it.
  drawFixed(
    { ...comparison.fixed, emergencies, alerts: [] },
    comparison.fixed_street, demo.speed());
  showComparison(comparison);
}

function showAlert(message) {
  const alert = byId("alert");
  if (alert.textContent !== message) alert.textContent = message;
  alert.hidden = !message;
}

async function refresh() {
  // A click also refreshes, so an older answer may arrive after a newer one.
  const thisRefresh = ++latestRefresh;
  const isOutdated = () => thisRefresh !== latestRefresh;
  try {
    const [state, comparison] = await Promise.all([
      request("/state"),
      demo ? request("/demo/comparison") : null,
    ]);
    if (isOutdated()) return;
    showState(state, comparison?.smart_street);
    if (comparison) showFixed(comparison, state.emergencies);
    document.body.classList.remove("offline");
    showAlert(actionError);
  } catch {
    if (isOutdated()) return;
    // Old lights must not look like live ones.
    document.body.classList.add("offline");
    showAlert("אין קשר לבקר, והמפה לא מעודכנת. בדקו שהשרת פועל.");
    return;
  }
  if (performance.now() - decisionsReadAt < REFRESH_MS * 0.9) return;
  decisionsReadAt = performance.now();
  try {
    const decisions = await request(`/decisions?limit=${DECISIONS_SHOWN}`);
    if (!isOutdated()) showDecisions(decisions);
  } catch {
    showAlert(actionError || "היסטוריית ההחלטות לא זמינה. הרמזורים ממשיכים לעבוד.");
  }
}

async function keepRefreshing() {
  await refresh();
  const interval = REFRESH_MS / (demo?.speed() ?? 1);
  setTimeout(keepRefreshing, Math.max(interval, FASTEST_REFRESH_MS));
}

function explainFailure(status) {
  if (status === 404) return ""; // already gone, which is what was asked for
  if (status === 429) {
    return "רשימת רכבי החירום מלאה. סמנו רכב שעבר ונסו שוב.";
  }
  return "הפעולה לא בוצעה. נסו שוב.";
}

async function act(action) {
  try {
    await action();
    actionError = "";
  } catch (error) {
    actionError = explainFailure(error.status);
  }
  await refresh();
}

byId("emergency-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  act(() => request("/emergencies", "POST", {
    vehicle_id: `page-${Date.now()}`,
    approach: form.get("approach"),
    turn: form.get("turn"),
  }));
});
// In the demo we see the ambulance leave, so nobody has to report it.
const reportPassed = (id) => act(() => endEmergency(id));

async function start() {
  // 404 when the demo is off, and then there is only one intersection to show.
  const settings = await request("/demo").catch(() => null);
  if (settings) {
    document.body.classList.add("has-demo");
    demo = createDemo(settings, request, act);
    drawFixed = createIntersection(byId("fixed-map"), {
      keepsEmergencies: true,
    });
  }
  drawSmart = createIntersection(byId("map"), {
    autoPass: demo !== null,
    onPassed: demo ? reportPassed : undefined,
    addButton: demo?.addButton,
  });
  keepRefreshing();
}

start();
