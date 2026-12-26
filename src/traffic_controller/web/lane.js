// The cars of one lane, front to back. Positions are distances along the lane.
// The server decides who leaves and when. This only makes the way there smooth.

export const PITCH = 39; // from the middle of one waiting car to the next

const TOP_SPEED = 170;
const ACCELERATION = 160;
const BRAKING = 260;
const MOST_NEW_CARS = 40; // more than this at once is not traffic, but a gap

export class Lane {
  #departures;
  #isKnown = false;
  #passed = new Set();

  constructor(stop, end, { autoPass = true, keepsEmergencies = false } = {}) {
    this.cars = [];
    this.stop = stop;
    this.end = end;
    this.autoPass = autoPass; // an ambulance leaves by itself on green
    this.keepsEmergencies = keepsEmergencies; // even after they are cancelled
  }

  // `departures` counts every car that ever left. Without it we estimate.
  sync(count, departures) {
    if (count === null) return this.#forget();
    const waiting = this.#waitingCars();
    const left = departures === undefined
      ? Math.max(0, waiting.length - count)
      : departures - this.#departures;
    const arrived = count - waiting.length + left;
    this.#departures = departures;
    if (!this.#isKnown || left < 0 || arrived < 0 || arrived > MOST_NEW_CARS) {
      this.#isKnown = true;
      return this.#restart(count);
    }
    for (let i = 0; i < arrived; i++) this.#join({});
    this.#waitingCars().slice(0, left).forEach((car) => { car.released = true; });
  }

  syncEmergencies(ids, isGreen) {
    for (const id of this.#passed) {
      if (!ids.includes(id)) this.#passed.delete(id);
    }
    const shown = this.cars.map((car) => car.id);
    for (const id of ids) {
      if (!shown.includes(id) && !this.#passed.has(id)) this.#join({ id });
    }
    if (this.keepsEmergencies) return;
    const isGone = (car) => car.id && !car.released && !ids.includes(car.id);
    if (isGreen) {
      this.cars.filter(isGone).forEach((car) => { car.released = true; });
    } else {
      this.cars = this.cars.filter((car) => !isGone(car));
    }
  }

  // Moves everyone and returns the ids of ambulances that drove away.
  step(seconds, isGreen) {
    if (isGreen && this.autoPass) this.#releaseFirstAmbulance();
    let limit = Infinity;
    for (const car of this.cars) {
      const target = Math.min(limit, car.released ? Infinity : this.stop);
      move(car, target, seconds);
      limit = car.position - PITCH;
    }
    return this.#removeCars((car) => car.position >= this.end);
  }

  // Skips the driving: those who left are gone, the others stand in line.
  settle() {
    const passed = this.#removeCars((car) => car.released);
    this.cars.forEach((car, index) => {
      car.position = this.stop - index * PITCH;
      car.speed = 0;
    });
    return passed;
  }

  #waitingCars() {
    return this.cars.filter((car) => !car.released && !car.id);
  }

  #join({ id = null }) {
    const last = this.cars.at(-1)?.position ?? Infinity;
    this.cars.push({
      id, released: false, speed: TOP_SPEED, position: Math.min(0, last - PITCH),
    });
  }

  #restart(count) {
    this.cars = this.cars.filter((car) => car.id);
    for (let i = 0; i < count; i++) this.#join({});
    this.cars.sort((a, b) => Boolean(a.id) - Boolean(b.id));
    this.settle();
  }

  #forget() {
    this.#isKnown = false;
    this.cars = this.cars.filter((car) => car.id);
  }

  #releaseFirstAmbulance() {
    const first = this.cars.find((car) => !car.released);
    if (first?.id) first.released = true;
  }

  #removeCars(isLeaving) {
    const ids = this.cars.filter((car) => car.id && isLeaving(car))
      .map((car) => car.id);
    ids.forEach((id) => this.#passed.add(id));
    this.cars = this.cars.filter((car) => !isLeaving(car));
    return ids;
  }
}

function move(car, target, seconds) {
  const gap = Math.max(0, target - car.position);
  const safeSpeed = Math.sqrt(2 * BRAKING * gap); // can still stop in time
  car.speed = Math.min(
    car.speed + ACCELERATION * seconds, TOP_SPEED, safeSpeed);
  car.position += Math.min(car.speed * seconds, gap);
}
