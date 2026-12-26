// Sizes and driving lines of the map. Everything describes the south arm, where
// cars come from below and drive up. The other arms are the same one, rotated.

export const SIZE = 900;
export const CENTER = SIZE / 2;
export const LANE = 44;
export const HALF_ROAD = LANE * 3;
export const EDGE = CENTER + HALF_ROAD; // where the arm meets the junction
export const SIGNAL_Y = EDGE + 30;
export const COUNT_Y = SIZE - 24;
export const STOP = 242; // how far from the edge the first car waits

export const ANGLES = { south: 0, west: 90, north: 180, east: 270 };
export const LANES = ["left", "through", "right"]; // from the middle out

export const DRIVING_LINES = {
  left: "M472 900V582C472 480 420 428 318 428H0",
  through: "M516 900V0",
  right: "M560 900V600Q560 560 600 560H900",
};

export const laneX = (turn) => CENTER + LANE * (LANES.indexOf(turn) + 0.5);
export const rotation = (approach) =>
  `rotate(${ANGLES[approach]} ${CENTER} ${CENTER})`;

export function svg(tag, attributes = {}, children = []) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) {
    node.setAttribute(name, value);
  }
  node.append(...children);
  return node;
}
