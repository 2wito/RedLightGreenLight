// Draws the intersection from above. One arm is drawn, then rotated for each
// side. In the unrotated arm vehicles come from the south and drive up.

import { APPROACHES, LIGHTS, TURNS } from "./labels.js";

const SIZE = 900;
const CENTER = SIZE / 2;
const LANE = 44;
const HALF_ROAD = LANE * 3;
const EDGE = CENTER + HALF_ROAD; // where the arm meets the junction
const SIGNAL_Y = EDGE + 30;
const FIRST_CAR_Y = EDGE + 60;
const CAR_PITCH = 39;
const MAX_CARS = 5; // more than this is told by the number alone
const COUNT_Y = SIZE - 24;

const ANGLES = { south: 0, west: 90, north: 180, east: 270 };
const NAME_POSITIONS = {
  north: [645, 48], south: [255, 868], east: [835, 632], west: [65, 282],
};
const LANES = ["left", "through", "right"]; // from the middle of the road out
const ARROWS = {
  through: "M0 9V-8M-6 -2L0 -9L6 -2",
  left: "M5 9V-2H-8M-2 -8L-9 -2L-2 4",
  right: "M-5 9V-2H8M2 -8L9 -2L2 4",
};

function svg(tag, attributes = {}, children = []) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) {
    node.setAttribute(name, value);
  }
  node.append(...children);
  return node;
}

export function createIntersection(container) {
  const lanes = {};
  const arms = Object.entries(ANGLES).map(([approach, angle]) =>
    drawArm(approach, angle, lanes));
  const names = Object.entries(NAME_POSITIONS).map(([approach, [x, y]]) =>
    svg("text", { x, y, class: "approach-name" }, [APPROACHES[approach]]));
  const junction = svg("rect", {
    x: CENTER - HALF_ROAD, y: CENTER - HALF_ROAD,
    width: HALF_ROAD * 2, height: HALF_ROAD * 2, class: "asphalt",
  });
  const image = svg("svg", {
    viewBox: `0 0 ${SIZE} ${SIZE}`, role: "img",
  }, [junction, ...arms, ...names]);
  container.append(image);

  return (state) => {
    for (const [key, lane] of Object.entries(lanes)) {
      const [approach, turn] = key.split("-");
      updateLane(lane, state, approach, turn);
    }
    image.setAttribute("aria-label", describe(state));
  };
}

function drawArm(approach, angle, lanes) {
  const arm = svg("g", { transform: `rotate(${angle} ${CENTER} ${CENTER})` });
  arm.append(
    svg("rect", {
      x: CENTER - HALF_ROAD, y: EDGE - 1,
      width: HALF_ROAD * 2, height: SIZE - EDGE + 1, class: "asphalt",
    }),
    roadLine(CENTER, "solid"),
    svg("path", { d: `M${CENTER} ${EDGE + 4}h${HALF_ROAD}`, class: "stop" }),
  );
  for (const offset of [-2, -1, 1, 2]) {
    arm.append(roadLine(CENTER + offset * LANE, "dashed"));
  }
  LANES.forEach((turn, index) => {
    const x = CENTER + LANE * (index + 0.5);
    lanes[`${approach}-${turn}`] = drawLane(arm, x, angle, turn);
  });
  return arm;
}

function roadLine(x, style) {
  return svg("path", { d: `M${x} ${EDGE + 4}V${SIZE}`, class: `line ${style}` });
}

function drawLane(arm, x, angle, turn) {
  const signal = svg("g", {
    transform: `translate(${x} ${SIGNAL_Y})`, class: "signal",
  }, [svg("circle", { r: 18 }), svg("path", { d: ARROWS[turn] })]);
  const cars = Array.from({ length: MAX_CARS }, (_, index) =>
    svg("rect", {
      x: x - 10, y: FIRST_CAR_Y + index * CAR_PITCH,
      width: 20, height: 32, rx: 6, class: "car",
    }));
  const ambulance = svg("g", {
    transform: `translate(${x} ${FIRST_CAR_Y})`, class: "ambulance",
  }, [
    svg("rect", { x: -12, y: -2, width: 24, height: 36, rx: 4 }),
    svg("path", { d: "M0 9V25M-8 17H8" }),
  ]);
  const count = svg("text", {
    x, y: COUNT_Y, class: "count",
    transform: `rotate(${-angle} ${x} ${COUNT_Y})`,
  });
  arm.append(signal, ...cars, ambulance, count);
  return { signal, cars, ambulance, count };
}

function updateLane(lane, state, approach, turn) {
  const waiting = state.vehicles?.[approach][turn];
  const hasEmergency = state.emergencies.some(
    (item) => item.approach === approach && item.turn === turn);
  const isStalled = state.alerts.some(
    (item) => item.approach === approach && item.turn === turn);
  lane.signal.dataset.light = state.lights[approach][turn];
  lane.count.textContent = waiting ?? "?";
  lane.ambulance.classList.toggle("shown", hasEmergency);
  lane.cars.forEach((car, index) => {
    const isBehindAmbulance = hasEmergency && index === 0;
    car.classList.toggle("stalled", isStalled);
    car.classList.toggle(
      "shown", index < (waiting ?? 0) && !isBehindAmbulance);
  });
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
