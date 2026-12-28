"use client";

import dynamic from "next/dynamic";

const View = dynamic(() => import("./View"), { ssr: false });

const HINTS = {
  "": "Drag to turn.",
  "/": "Pick a city to ship there. Drag to turn.",
  "/ship": "Pick a city to ship there. Drag to turn.",
  "/stock": "Pick a shelf to order more of it.",
  "/directory": "Pick a city to see what is there. Drag to turn.",
};

/** The 3D side of every page. Its frame is there at once, so that nothing moves when the rest has loaded. */
export default function Stage({ path, className }) {
  return (
    <figure
      className={`relative overflow-hidden rounded-3xl border border-slate-200 shadow-sm bg-gradient-to-br from-rose-100 via-white to-cyan-100 ${className}`}
    >
      <View path={path} />
      <figcaption className="absolute bottom-2.5 inset-x-3 text-center font-sec text-xs text-slate-600 pointer-events-none">
        <span className="inline-block rounded-2xl bg-white/85 px-2.5 py-1">{HINTS[path]}</span>
      </figcaption>
    </figure>
  );
}
