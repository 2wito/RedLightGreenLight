// The controls of the demo: traffic, accident, sensors, speed and extra cars.

import { APPROACHES } from "./labels.js";

const MAX_SPEED = 10;

const byId = (id) => document.getElementById(id);

function createButton() {
  const button = document.createElement("button");
  button.type = "button";
  button.dir = "ltr"; // keeps the sign before the number
  return button;
}

export function createDemo(settings, request, act) {
  let current = settings;
  let lastChange = Promise.resolve();

  function show() {
    byId("profile").value = current.profile;
    byId("blocked").value = current.blocked_approach ?? "";
    byId("sensors").textContent =
      current.sensors_connected ? "נתק חיישנים" : "חבר חיישנים";
    byId("speeds").querySelectorAll("button").forEach((button, index) => {
      button.setAttribute("aria-pressed", index + 1 === current.speed);
    });
  }

  // One at a time and always the full latest state, so quick clicks add up.
  function send() {
    lastChange = lastChange.catch(() => {}).then(async () => {
      try {
        await request("/demo", "PUT", current);
      } catch (error) {
        current = await request("/demo");
        show();
        throw error;
      }
    });
    return lastChange;
  }

  function change(patch) {
    current = { ...current, ...patch };
    show();
    act(send);
  }

  async function addVehicles(approach) {
    const count = Number(byId("amount").value);
    const { added } =
      await request("/demo/vehicles", "POST", { approach, count });
    byId("added").textContent = added < count
      ? `הכיוון כמעט מלא: נוספו ${added} מתוך ${count} רכבים מ${APPROACHES[approach]}.`
      : `נוספו ${added} רכבים מ${APPROACHES[approach]}, בשני הצמתים.`;
  }

  function addButton(approach) {
    const button = createButton();
    const showAmount = () => {
      const amount = byId("amount").value;
      button.textContent = `+${amount}`;
      button.setAttribute(
        "aria-label", `הוסף ${amount} רכבים מ${APPROACHES[approach]}`);
    };
    showAmount();
    byId("amount").addEventListener("change", showAmount);
    button.addEventListener("click", () => act(() => addVehicles(approach)));
    return button;
  }

  byId("speeds").append(...Array.from({ length: MAX_SPEED }, (_, index) => {
    const button = createButton();
    button.textContent = `×${index + 1}`;
    button.addEventListener("click", () => change({ speed: index + 1 }));
    return button;
  }));
  byId("profile").addEventListener("change", (event) =>
    change({ profile: event.target.value }));
  byId("blocked").addEventListener("change", (event) =>
    change({ blocked_approach: event.target.value || null }));
  byId("sensors").addEventListener("click", () =>
    change({ sensors_connected: !current.sensors_connected }));
  show();

  return { addButton, speed: () => current.speed };
}
