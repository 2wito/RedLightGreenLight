// Reads the controller state once a second and updates the page.

import { createIntersection } from "./intersection.js";
import { APPROACHES, MODES, PHASES, REASONS, TURNS } from "./labels.js";

const REFRESH_MS = 1000;
const DECISIONS_SHOWN = 8;

const byId = (id) => document.getElementById(id);
const drawIntersection = createIntersection(byId("map"));
const timeFormat = new Intl.DateTimeFormat("he-IL", { timeStyle: "medium" });
let actionError = "";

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

function showState(state) {
  byId("sign").dataset.mode = state.mode;
  byId("mode").textContent = MODES[state.mode];
  byId("headline").textContent = headline(state);
  byId("detail").textContent = detail(state);
  drawIntersection(state);
  showEmergencies(state.emergencies);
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
      request(`/emergencies/${encodeURIComponent(item.vehicle_id)}`, "DELETE")));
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

function showDemo(demo) {
  byId("demo").hidden = false;
  byId("profile").value = demo.profile;
  byId("sensors").textContent =
    demo.sensors_connected ? "נתק חיישנים" : "חבר חיישנים";
  byId("sensors").dataset.connected = demo.sensors_connected;
}

function showAlert(message) {
  const alert = byId("alert");
  if (alert.textContent !== message) alert.textContent = message;
  alert.hidden = !message;
}

async function refresh() {
  try {
    showState(await request("/state"));
    document.body.classList.remove("offline");
    showAlert(actionError);
  } catch {
    // Old lights must not look like live ones.
    document.body.classList.add("offline");
    showAlert("אין קשר לבקר, והמפה לא מעודכנת. בדקו שהשרת פועל.");
    return;
  }
  try {
    showDecisions(await request(`/decisions?limit=${DECISIONS_SHOWN}`));
  } catch {
    showAlert(actionError || "היסטוריית ההחלטות לא זמינה. הרמזורים ממשיכים לעבוד.");
  }
}

async function keepRefreshing() {
  await refresh();
  setTimeout(keepRefreshing, REFRESH_MS);
}

async function act(action) {
  try {
    await action();
    actionError = "";
  } catch (error) {
    // 404 means the vehicle is already gone, which is what was asked for.
    actionError = error.status === 404 ? "" : "הפעולה לא בוצעה. נסו שוב.";
  }
  await refresh();
}

function changeDemo(sensorsConnected) {
  const body = {
    profile: byId("profile").value,
    sensors_connected: sensorsConnected,
  };
  return act(async () => showDemo(await request("/demo", "PUT", body)));
}

const sensorsConnected = () => byId("sensors").dataset.connected === "true";

byId("emergency-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  act(() => request("/emergencies", "POST", {
    vehicle_id: `page-${Date.now()}`,
    approach: form.get("approach"),
    turn: form.get("turn"),
  }));
});
byId("profile").addEventListener("change", () => changeDemo(sensorsConnected()));
byId("sensors").addEventListener("click", () => changeDemo(!sensorsConnected()));

request("/demo").then(showDemo, () => {}); // 404 when the demo is off
keepRefreshing();
