import type { SpatialFrame } from "../types";

type Point = [number, number];
export type Pose = {
  players: Record<string, Point>;
  ball: Point;
  states: Record<string, string>;
  clockSeconds: number;
};
const STEP = 1 / 60;
const mix = (a: number, b: number, t: number) => a + (b - a) * t;

/** Consumes only authoritative snapshots. No client RNG, decisions or scoring. */
export class ReplayBuffer {
  frames: SpatialFrame[] = [];
  time = 0;
  private accumulator = 0;
  private pose: Pose | null = null;
  private recovering = false;
  private startup = 0;
  private started = false;
  constructor(private readonly delaySeconds = 0) {}

  push(incoming: SpatialFrame[]) {
    if (!incoming.length) return;
    const latest = this.frames.at(-1)?.t ?? -1;
    if (!this.frames.length) this.time = incoming[0].t;
    else if (incoming[0].t > this.time + 0.15) {
      this.time = incoming[0].t;
      this.recovering = true;
    }
    this.frames.push(...incoming.filter((f) => f.t > latest));
    // Retain a short bounded window, including one frame before the playhead.
    while (this.frames.length > 2 && this.frames[1].t < this.time - 0.2)
      this.frames.shift();
  }

  sample(time: number): Pose | null {
    if (!this.frames.length) return null;
    let index = this.frames.findIndex((f) => f.t >= time);
    if (index < 0) index = this.frames.length - 1;
    const b = this.frames[index],
      a = this.frames[Math.max(0, index - 1)];
    const alpha = Math.max(0, Math.min(1, (time - a.t) / (b.t - a.t || 1)));
    const players: Record<string, Point> = {},
      states: Record<string, string> = {};
    for (const [id, end] of Object.entries(b.actors)) {
      const start = a.actors[id] || end;
      players[id] = [
        mix(start[0], end[0], alpha),
        mix(start[1], end[1], alpha),
      ];
      states[id] = alpha < 1 ? start[4] : end[4];
    }
    return {
      clockSeconds: mix(
        a.clock_seconds ?? (a.period === "shootout" ? a.minute * 60 : a.t * 30),
        b.clock_seconds ?? (b.period === "shootout" ? b.minute * 60 : b.t * 30),
        alpha,
      ),
      players,
      states,
      ball: [
        mix(a.ball[0], b.ball[0], alpha),
        mix(a.ball[1], b.ball[1], alpha),
      ],
    };
  }

  advance(delta: number, rate: number, instant = false): Pose | null {
    const end = this.frames.at(-1)?.t;
    if (end === undefined) return null;
    if (instant) {
      this.time = end;
      this.accumulator = 0;
      this.pose = this.sample(end);
      return this.pose;
    }
    // A small live buffer absorbs network/ticker jitter instead of stopping at
    // the end of every packet. No extrapolation or future results are needed.
    if (!this.started) {
      if (end - this.time > 0) this.startup += Math.max(0, delta);
      if (this.startup < this.delaySeconds || end === this.time) {
        this.pose = this.sample(this.time);
        return this.pose;
      }
      this.started = true;
    }
    this.accumulator += Math.min(0.1, Math.max(0, delta)) * rate;
    while (this.accumulator >= STEP) {
      this.time = Math.min(end, this.time + STEP);
      this.accumulator -= STEP;
    }
    if (this.time + this.accumulator >= end) {
      this.time = end;
      this.accumulator = 0;
    }
    const next = this.sample(Math.min(end, this.time + this.accumulator));
    if (next && this.pose && this.recovering) {
      // A lost network window never teleports an already visible player or ball.
      let close = true;
      const approach = (a: Point, b: Point, max: number): Point => {
        const d = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (d > max + 0.02) close = false;
        const k = Math.min(1, max / (d || 1));
        return [mix(a[0], b[0], k), mix(a[1], b[1], k)];
      };
      for (const id in next.players)
        if (this.pose.players[id])
          next.players[id] = approach(
            this.pose.players[id],
            next.players[id],
            9.5 * delta * rate,
          );
      next.ball = approach(this.pose.ball, next.ball, 32 * delta * rate);
      this.recovering = !close;
    }
    this.pose = next;
    return next;
  }
}
