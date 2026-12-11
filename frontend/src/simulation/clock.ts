import { useSyncExternalStore } from "react";
const values = new Map<string, number>();
const listeners = new Map<string, Set<() => void>>();
export function publishClock(key: string, value: number, seek = false) {
  const target = Math.max(0, Math.floor(value + 1e-6));
  const previous = values.get(key);
  // A missed render may cross two game seconds. Show the intermediate second
  // on this frame and catch up on the following frames, without slowing actors.
  const seconds =
    seek || previous === undefined
      ? target
      : Math.max(previous, Math.min(target, previous + 1));
  if (previous === seconds) return seconds;
  values.set(key, seconds);
  for (const listener of listeners.get(key) || []) listener();
  if (values.size > 32)
    for (const old of values.keys())
      if (!listeners.has(old)) {
        values.delete(old);
        break;
      }
  return seconds;
}
export function formatClock(seconds: number) {
  const whole = Math.max(0, Math.floor(seconds + 1e-6));
  return `${String(Math.floor(whole / 60)).padStart(2, "0")}:${String(whole % 60).padStart(2, "0")}`;
}
export function useMatchClock(key: string, fallback: number) {
  return useSyncExternalStore(
    (callback) => {
      const group = listeners.get(key) || new Set();
      group.add(callback);
      listeners.set(key, group);
      return () => {
        group.delete(callback);
        if (!group.size) listeners.delete(key);
      };
    },
    () => values.get(key) ?? fallback,
  );
}
