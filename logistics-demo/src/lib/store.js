"use client";

import { useSyncExternalStore } from "react";

/** A value that components can watch with useValue. With `saveAs` it is still there after a reload. */
export function createStore(first, saveAs) {
  const watchers = new Set();
  let value = first;
  if (saveAs && typeof window !== "undefined") {
    try {
      value = { ...first, ...JSON.parse(localStorage.getItem(saveAs)) };
    } catch {
      localStorage.removeItem(saveAs);
    }
  }
  return {
    first,
    get: () => value,
    set(next) {
      value = typeof next === "function" ? next(value) : next;
      if (saveAs) localStorage.setItem(saveAs, JSON.stringify(value));
      for (const tell of watchers) tell();
    },
    watch(tell) {
      watchers.add(tell);
      return () => watchers.delete(tell);
    },
  };
}

export const useValue = (store) => useSyncExternalStore(store.watch, store.get, () => store.first);
