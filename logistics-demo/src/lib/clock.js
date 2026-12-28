"use client";

import { useSyncExternalStore } from "react";

let now = 0;

function watch(tell) {
  const tick = () => {
    now = Date.now();
    tell();
  };
  tick();
  const timer = setInterval(tick, 1000);
  return () => clearInterval(timer);
}

/** The time in milliseconds, which moves on every second. */
export const useNow = () =>
  useSyncExternalStore(
    watch,
    () => now,
    () => 0,
  );
