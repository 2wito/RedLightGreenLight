// Draws the cars of one intersection and keeps them moving.

import {
  ANGLES, DRIVING_LINES, LANES, STOP, rotation, svg,
} from "./geometry.js";
import { Lane } from "./lane.js";

const HIDDEN_BEFORE = -20; // still outside the picture
const LONGEST_STEP = 0.04; // seconds; longer ones make the braking jumpy
const LONG_PAUSE = 1; // the tab was in the background
const COLORS = ["#eef1f2", "#a9b6bd", "#5b9bd0", "#d9b85c", "#8295a8"];

const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

function measureLine(shape) {
  const path = svg("path", { d: shape });
  const length = path.getTotalLength();
  const points = Array.from({ length: Math.ceil(length) + 1 }, (_, distance) =>
    path.getPointAtLength(distance));
  return { length, points };
}

function placeOnLine({ points }, position) {
  const index = Math.min(Math.max(Math.floor(position), 0), points.length - 2);
  const [from, to] = [points[index], points[index + 1]];
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  const rest = position - index; // also continues straight before the start
  const angle = Math.atan2(dx, -dy) * 180 / Math.PI;
  return `translate(${from.x + dx * rest} ${from.y + dy * rest}) rotate(${angle})`;
}

function drawCar() {
  const color = COLORS[Math.floor(Math.random() * COLORS.length)];
  return svg("g", { class: "car" }, [
    svg("rect", {
      x: -10, y: -16, width: 20, height: 32, rx: 6, class: "body", fill: color,
    }),
    svg("path", { d: "M-7.5 -6Q0 -10 7.5 -6L6 0H-6Z", class: "glass" }),
    svg("path", { d: "M-6 8H6L7 12Q0 14 -7 12Z", class: "glass" }),
    svg("path", { d: "M-7 -14.5h4M3 -14.5h4", class: "headlight" }),
  ]);
}

function drawAmbulance() {
  return svg("g", { class: "ambulance" }, [
    svg("rect", { x: -12, y: -18, width: 24, height: 36, rx: 4 }),
    svg("path", { d: "M0 -4V12M-8 4H8", class: "cross" }),
    svg("path", { d: "M-8 -12H8", class: "beacon" }),
  ]);
}

function createLaneView(layer, line, options) {
  const lane = new Lane(STOP, line.length + 20, options);
  const nodes = new Map();
  let isGreen = false;
  let isStalled = false;

  function draw() {
    const visible = lane.cars.filter((car) => car.position > HIDDEN_BEFORE);
    for (const [car, node] of nodes) {
      if (!visible.includes(car)) {
        node.remove();
        nodes.delete(car);
      }
    }
    for (const car of visible) {
      if (!nodes.has(car)) {
        const node = car.id ? drawAmbulance() : drawCar();
        nodes.set(car, node);
        layer.append(node);
      }
      const node = nodes.get(car);
      node.setAttribute("transform", placeOnLine(line, car.position));
      node.classList.toggle("stalled", isStalled && !car.released);
    }
  }

  function advance(seconds) {
    const passed = [];
    for (let left = seconds; left > 0; left -= LONGEST_STEP) {
      passed.push(...lane.step(Math.min(left, LONGEST_STEP), isGreen));
    }
    return passed;
  }

  return {
    update({ queue, departures, light, emergencies, stalled }) {
      isGreen = light === "green";
      isStalled = stalled;
      lane.sync(queue, departures);
      lane.syncEmergencies(emergencies, isGreen);
    },
    show(seconds, isInstant) {
      const passed = advance(seconds);
      if (isInstant) passed.push(...lane.settle());
      draw();
      return passed;
    },
  };
}

// `lanes` is keyed like "north-left". `onPassed` gets ambulances that left.
export function createTraffic({ onPassed = () => {}, ...options } = {}) {
  const views = {};
  let speed = 1;
  const layer = svg("g", {}, Object.keys(ANGLES).map((approach) => {
    const arm = svg("g", { transform: rotation(approach) });
    for (const turn of LANES) {
      const line = measureLine(DRIVING_LINES[turn]);
      views[`${approach}-${turn}`] = createLaneView(arm, line, options);
    }
    return arm;
  }));

  let previous = performance.now();
  function frame(now) {
    const passed = Math.max(0, now - previous) / 1000;
    previous = now;
    const isInstant = reducedMotion.matches || passed > LONG_PAUSE;
    const seconds = Math.min(passed, 0.1) * speed;
    for (const view of Object.values(views)) {
      view.show(seconds, isInstant).forEach(onPassed);
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  return {
    layer,
    update(lanes, newSpeed) {
      speed = newSpeed;
      for (const [key, lane] of Object.entries(lanes)) views[key].update(lane);
    },
  };
}
