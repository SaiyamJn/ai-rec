"use client";

import { createContext, use, useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { useReducedMotion } from "framer-motion";
import { MathUtils } from "three";

const ReadyContext = createContext(true);

/** Whether the station around this component is on stage, and has finished unfolding. */
export const useReady = () => use(ReadyContext);

const COMES = 1.6; // per second
const GOES = 5;
const WAIT = -0.35; // a new station lets the previous one fold up first

/** One set of things on the stage. It unfolds from the middle when `active`, and folds up again when not. */
export default function Station({ active, children }) {
  const ref = useRef(null);
  const progress = useRef(WAIT);
  const reduced = useReducedMotion();
  const [unfolded, setUnfolded] = useState(false);
  useFrame((_, delta) => {
    const step = reduced ? Infinity : delta * (active ? COMES : GOES);
    progress.current = MathUtils.clamp(progress.current + (active ? step : -step), WAIT, 1);
    const size = MathUtils.smoothstep(progress.current, 0, 1);
    ref.current.visible = size > 0;
    ref.current.scale.setScalar(Math.max(size, 0.001));
    setUnfolded(size > 0.95);
  });
  return (
    <ReadyContext value={active && unfolded}>
      <group ref={ref} visible={false}>
        {children}
      </group>
    </ReadyContext>
  );
}
