"use client";

import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { useReducedMotion } from "framer-motion";
import { MathUtils, Vector3 } from "three";

const LABEL =
  "absolute left-0 top-0 max-w-[220px] truncate pointer-events-none select-none rounded-full px-2.5 py-1 font-third text-xs font-bold shadow-sm";
const LABEL_LOOK = { plain: "bg-white/95 text-slate-900", strong: "z-10 bg-neutral-900 text-white" };

/** Boxes taken by labels in the current frame, per canvas, so that later labels can move out of the way. */
const taken = new WeakMap();

function placeLabel(box, frame, { x, y, width, height }) {
  let state = taken.get(box);
  if (state?.frame !== frame) taken.set(box, (state = { frame, rects: [] }));
  const left = MathUtils.clamp(x - width / 2, 4, Math.max(box.clientWidth - width - 4, 4));
  let top = MathUtils.clamp(y - height / 2, 4, Math.max(box.clientHeight - height - 4, 4));
  for (let tries = 0; tries < 6; tries++) {
    const hit = state.rects.find(
      (r) => left < r.left + r.width && left + width > r.left && top < r.top + r.height && top + height > r.top,
    );
    if (!hit) break;
    const above = hit.top - height - 2;
    top = above > 4 ? above : hit.top + hit.height + 2;
  }
  state.rects.push({ left, top, width, height });
  return [left, top];
}

/** Text pinned to a point in the scene, clear of other labels. On a ball it shows while the point is on the near side. */
export function Label({ position, text, strong = false, ball }) {
  const anchorRef = useRef(null);
  const label = useRef({ element: null, width: 0, height: 0 });
  const box = useThree((state) => state.gl.domElement.parentElement);
  const { point, middle } = useMemo(() => ({ point: new Vector3(), middle: new Vector3() }), []);

  useLayoutEffect(() => {
    const element = document.createElement("span");
    element.style.visibility = "hidden"; // until it has a position
    box.append(element);
    label.current.element = element;
    return () => element.remove();
  }, [box]);

  useLayoutEffect(() => {
    const { element } = label.current;
    element.textContent = text;
    element.className = `${LABEL} ${LABEL_LOOK[strong ? "strong" : "plain"]}`;
    label.current.width = element.offsetWidth;
    label.current.height = element.offsetHeight;
  }, [box, text, strong]);

  useFrame(({ camera, size, gl }) => {
    const { element, width, height } = label.current;
    anchorRef.current.getWorldPosition(point);
    if (ball) {
      ball.current.getWorldPosition(middle);
      const outwards = middle.subVectors(point, middle).normalize();
      const near = outwards.dot(camera.position) > outwards.dot(point);
      element.style.visibility = near ? "visible" : "hidden";
      if (!near) return;
    } else {
      element.style.visibility = "visible";
    }
    point.project(camera);
    const x = ((point.x + 1) / 2) * size.width;
    const y = ((1 - point.y) / 2) * size.height;
    const [left, top] = placeLabel(box, gl.info.render.frame, { x, y, width, height });
    element.style.transform = `translate(${left.toFixed(1)}px, ${top.toFixed(1)}px)`;
  });

  return <group ref={anchorRef} position={position} />;
}

/** Hover state and event handlers that make a group clickable. Dragging the scene does not count as a click. */
export function usePick(onPick) {
  const [over, setOver] = useState(false);
  const hovered = Boolean(onPick) && over;
  useEffect(() => {
    if (!hovered) return;
    document.body.style.cursor = "pointer";
    return () => {
      document.body.style.cursor = "";
    };
  }, [hovered]);
  const handlers = onPick && {
    onClick: (e) => {
      e.stopPropagation();
      if (e.delta < 6) onPick();
    },
    onPointerOver: (e) => {
      e.stopPropagation();
      setOver(true);
    },
    onPointerOut: () => setOver(false),
  };
  return [hovered, handlers];
}

/** Grows its children to `scale` smoothly, from nothing when they are new. */
export function Grow({ scale = 1, children, ...props }) {
  const ref = useRef(null);
  const reduced = useReducedMotion();
  useFrame((_, delta) => {
    const { current: group } = ref;
    group.scale.setScalar(reduced ? scale : MathUtils.damp(group.scale.x, scale, 8, delta));
  });
  return (
    <group ref={ref} scale={0.001} {...props}>
      {children}
    </group>
  );
}
