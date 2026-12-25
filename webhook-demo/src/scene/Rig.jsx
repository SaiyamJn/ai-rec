"use client";

import { useEffect, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { useReducedMotion } from "framer-motion";
import { MathUtils } from "three";
import { useReady } from "./Station";

/**
 * Lets people drag to turn its children. Vertical swipes still scroll the page.
 * `spin` keeps them turning; `sway` swings them a little, and brings them back to face the viewer after a drag.
 */
export default function Rig({ spin = 0, sway = 0, children }) {
  const groupRef = useRef(null);
  const canvas = useThree((state) => state.gl.domElement);
  const reduced = useReducedMotion();
  const ready = useReady();
  const motion = useRef({ turn: 0, time: 0, draggedFrom: null });

  useEffect(() => {
    if (!ready) return;
    const m = motion.current;
    const down = (e) => {
      m.draggedFrom = e.clientX;
    };
    const move = (e) => {
      if (m.draggedFrom === null) return;
      m.turn += (e.clientX - m.draggedFrom) * 0.008;
      m.draggedFrom = e.clientX;
    };
    const up = () => {
      m.draggedFrom = null;
    };
    canvas.addEventListener("pointerdown", down);
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
    return () => {
      up();
      canvas.removeEventListener("pointerdown", down);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
    };
  }, [canvas, ready]);

  useFrame((_, delta) => {
    const m = motion.current;
    if (m.draggedFrom === null && !reduced) {
      m.time += delta;
      m.turn = sway ? MathUtils.damp(m.turn, 0, 1, delta) : m.turn + spin * delta;
    }
    const { rotation } = groupRef.current;
    rotation.y = MathUtils.damp(rotation.y, m.turn + Math.sin(m.time * 0.45) * sway, 8, delta);
  });

  return <group ref={groupRef}>{children}</group>;
}
