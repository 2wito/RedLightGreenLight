import assert from "node:assert/strict";
import { test } from "node:test";

import { Lane, PITCH } from "../../src/traffic_controller/web/lane.js";

const STOP = 242;
const END = 900;

function drive(lane, seconds, isGreen = false) {
  const passed = [];
  for (let time = 0; time < seconds; time += 0.02) {
    passed.push(...lane.step(0.02, isGreen));
    lane.cars.forEach((car, index) => {
      if (index === 0) return;
      const gap = lane.cars[index - 1].position - car.position;
      assert.ok(gap >= PITCH - 1e-6, `cars overlap: ${gap}`);
    });
  }
  return passed;
}

const positions = (lane) => lane.cars.map((car) => Math.round(car.position));

test("cars already waiting are shown in line at once", () => {
  const lane = new Lane(STOP, END);
  lane.sync(3, 10);
  assert.deepEqual(positions(lane), [STOP, STOP - PITCH, STOP - 2 * PITCH]);
});

test("a new car drives in and stops behind the queue", () => {
  const lane = new Lane(STOP, END);
  lane.sync(1, 0);
  lane.sync(2, 0);
  assert.ok(lane.cars[1].position <= 0);
  drive(lane, 10);
  assert.deepEqual(positions(lane), [STOP, STOP - PITCH]);
});

test("only cars that the server released leave", () => {
  const lane = new Lane(STOP, END);
  lane.sync(3, 0);
  drive(lane, 10, true);
  assert.equal(lane.cars.length, 3);
  lane.sync(2, 1);
  drive(lane, 10, true);
  assert.deepEqual(positions(lane), [STOP, STOP - PITCH]);
});

test("a car that came and left between two updates is still seen", () => {
  const lane = new Lane(STOP, END);
  lane.sync(0, 0);
  lane.sync(0, 1);
  assert.equal(lane.cars.length, 1);
  drive(lane, 10);
  assert.equal(lane.cars.length, 0);
});

test("without departures they are worked out from the queue", () => {
  const lane = new Lane(STOP, END);
  lane.sync(4);
  lane.sync(1);
  assert.equal(lane.cars.filter((car) => car.released).length, 3);
});

test("a server restart starts the lane over", () => {
  const lane = new Lane(STOP, END);
  lane.sync(5, 80);
  lane.sync(2, 0);
  assert.deepEqual(positions(lane), [STOP, STOP - PITCH]);
});

test("unknown queue empties the lane, and it recovers", () => {
  const lane = new Lane(STOP, END);
  lane.sync(5, 0);
  lane.sync(null);
  assert.equal(lane.cars.length, 0);
  lane.sync(2, 7);
  assert.deepEqual(positions(lane), [STOP, STOP - PITCH]);
});

test("an ambulance waits for green behind the queue, then passes once", () => {
  const lane = new Lane(STOP, END);
  lane.sync(1, 0);
  lane.syncEmergencies(["a"], false);
  assert.deepEqual(drive(lane, 10, true), []); // a car still blocks it
  lane.sync(0, 1);
  assert.deepEqual(drive(lane, 10, false), []);
  assert.deepEqual(drive(lane, 10, true), ["a"]);
  lane.syncEmergencies(["a"], true);
  assert.equal(lane.cars.length, 0);
});

test("a cancelled ambulance at red disappears, unless it is kept", () => {
  const lane = new Lane(STOP, END);
  const keeping = new Lane(STOP, END, { keepsEmergencies: true });
  for (const each of [lane, keeping]) {
    each.sync(0, 0);
    each.syncEmergencies(["a"], false);
    each.syncEmergencies([], false);
  }
  assert.equal(lane.cars.length, 0);
  assert.equal(keeping.cars.length, 1);
});

test("without auto pass an ambulance leaves only when reported", () => {
  const lane = new Lane(STOP, END, { autoPass: false });
  lane.sync(0);
  lane.syncEmergencies(["a"], true);
  assert.deepEqual(drive(lane, 10, true), []);
  lane.syncEmergencies([], true);
  assert.deepEqual(drive(lane, 10, true), ["a"]);
});

test("settling puts everything where it would end up", () => {
  const lane = new Lane(STOP, END);
  lane.sync(1, 0);
  lane.sync(2, 1);
  assert.deepEqual(lane.settle(), []);
  assert.deepEqual(positions(lane), [STOP, STOP - PITCH]);
});

test("a restart is noticed even when the new queue is longer", () => {
  const lane = new Lane(STOP, END);
  lane.sync(0, 3);
  lane.sync(10, 0);
  assert.equal(lane.cars.filter((car) => car.released).length, 0);
  assert.equal(lane.cars[0].position, STOP);
});
