// One intersection seen from above: roads, moving cars, signals and labels.

import {
  ANGLES, CENTER, COUNT_Y, EDGE, HALF_ROAD, LANE, LANES, SIGNAL_Y, SIZE,
  laneX, rotation, svg,
} from "./geometry.js";
import { APPROACHES, LIGHTS, TURNS } from "./labels.js";
import { createTraffic } from "./traffic.js";

const ARROWS = {
  through: "M0 9V-8M-6 -2L0 -9L6 -2",
  left: "M5 9V-2H-8M-2 -8L-9 -2L-2 4",
  right: "M-5 9V-2H8M2 -8L9 -2L2 4",
};
const LOAD_LEVELS = [
  { below: 10, level: "low", word: "קל" },
  { below: 30, level: "medium", word: "בינוני" },
  { below: Infinity, level: "high", word: "כבד" },
];

// `addButton(approach)` may return a button to show next to the load.
export function createIntersection(container, { addButton, ...options } = {}) {
  const lanes = {};
  const traffic = createTraffic(options);
  const approaches = Object.keys(ANGLES);
  const image = svg("svg", { viewBox: `0 0 ${SIZE} ${SIZE}`, role: "img" }, [
    svg("rect", {
      x: CENTER - HALF_ROAD, y: CENTER - HALF_ROAD,
      width: HALF_ROAD * 2, height: HALF_ROAD * 2, class: "asphalt",
    }),
    ...approaches.map(drawRoad),
    traffic.layer,
    ...approaches.map((approach) => drawSignals(approach, lanes)),
  ]);
  const labels = Object.fromEntries(approaches.map((approach) =>
    [approach, createLabel(approach, addButton?.(approach))]));
  container.append(image, ...Object.values(labels).map((label) => label.node));

  // `street` holds the real queues of the demo, when there is one.
  return (state, street = null, speed = 1) => {
    const moving = {};
    for (const [key, lane] of Object.entries(lanes)) {
      const [approach, turn] = key.split("-");
      const waiting = state.vehicles?.[approach][turn];
      const light = state.lights[approach][turn];
      const isHere = (item) => item.approach === approach && item.turn === turn;
      lane.signal.dataset.light = light;
      lane.count.textContent = waiting ?? "?";
      moving[key] = {
        light,
        queue: street ? street.queues[approach][turn] : waiting ?? null,
        departures: street?.departures[approach][turn],
        stalled: state.alerts.some(isHere),
        emergencies: state.emergencies.filter(isHere)
          .map((item) => item.vehicle_id),
      };
    }
    traffic.update(moving, speed);
    for (const [approach, label] of Object.entries(labels)) {
      label.show(state.loads?.[approach]);
    }
    image.setAttribute("aria-label", describe(state));
  };
}

function drawRoad(approach) {
  const line = (x, style) =>
    svg("path", { d: `M${x} ${EDGE + 4}V${SIZE}`, class: `line ${style}` });
  return svg("g", { transform: rotation(approach) }, [
    svg("rect", {
      x: CENTER - HALF_ROAD, y: EDGE - 1,
      width: HALF_ROAD * 2, height: SIZE - EDGE + 1, class: "asphalt",
    }),
    line(CENTER, "solid"),
    svg("path", { d: `M${CENTER} ${EDGE + 4}h${HALF_ROAD}`, class: "stop" }),
    ...[-2, -1, 1, 2].map((offset) => line(CENTER + offset * LANE, "dashed")),
  ]);
}

function drawSignals(approach, lanes) {
  const arm = svg("g", { transform: rotation(approach) });
  for (const turn of LANES) {
    const x = laneX(turn);
    const signal = svg("g", {
      transform: `translate(${x} ${SIGNAL_Y})`, class: "signal",
    }, [svg("circle", { r: 18 }), svg("path", { d: ARROWS[turn] })]);
    const count = svg("text", {
      x, y: COUNT_Y, class: "count",
      transform: `rotate(${-ANGLES[approach]} ${x} ${COUNT_Y})`,
    });
    arm.append(signal, count);
    lanes[`${approach}-${turn}`] = { signal, count };
  }
  return arm;
}

function createLabel(approach, button) {
  const node = document.createElement("div");
  node.className = "approach";
  node.dataset.side = approach;
  const name = document.createElement("strong");
  name.textContent = APPROACHES[approach];
  const load = document.createElement("span");
  load.className = "load";
  node.append(name, load, ...(button ? [button] : []));
  return {
    node,
    show(value) {
      const isKnown = typeof value === "number";
      const shown = Math.round(value ?? 0);
      const { level, word } = LOAD_LEVELS.find(({ below }) => shown < below);
      node.dataset.level = isKnown ? level : "unknown";
      load.textContent =
        isKnown ? `עומס ${shown}, ${word}` : "עומס לא ידוע";
    },
  };
}

function describe(state) {
  return Object.entries(APPROACHES).map(([approach, name]) => {
    const lanes = Object.entries(TURNS).map(([turn, turnName]) => {
      const waiting = state.vehicles?.[approach][turn] ?? "לא ידוע";
      const light = LIGHTS[state.lights[approach][turn]];
      return `${turnName} ${light}, ממתינים: ${waiting}`;
    });
    return `מ${name}: ${lanes.join("; ")}`;
  }).join(". ");
}
