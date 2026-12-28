"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useReducedMotion } from "framer-motion";
import { MathUtils, NeutralToneMapping } from "three";
import { C } from "./palette";

let webgl;
function hasWebGL() {
  if (webgl === undefined) {
    const context = document.createElement("canvas").getContext("webgl2");
    webgl = Boolean(context);
    context?.getExtension("WEBGL_lose_context")?.loseContext();
  }
  return webgl;
}
const never = () => () => {};

const FOV = 18; // narrow, so that objects at the edges keep their shape
const SLOPE = Math.tan(MathUtils.degToRad(FOV / 2));

/** Looks from far enough back for a box of `fit` = [width, height] to fill the frame, leaning a little towards the pointer. */
function StageCamera({ fit: [width, height] }) {
  const reduced = useReducedMotion();
  const lean = useRef([0, 0]);
  useFrame(({ camera, size, pointer }, delta) => {
    const goal = reduced ? [0, 0] : [pointer.x * 0.7, pointer.y * 0.4];
    lean.current = lean.current.map((now, i) => MathUtils.damp(now, goal[i], 3.5, delta));
    const distance = Math.max(height / 2 / SLOPE, width / 2 / (SLOPE * (size.width / size.height)));
    camera.position.set(...lean.current, distance);
    camera.lookAt(0, 0, 0);
  });
  return null;
}

/** Lets every solid object cast and catch shadows, also those that appear later. */
function Shadows() {
  const scene = useThree((state) => state.scene);
  useFrame(() =>
    scene.traverse((object) => {
      if (object.material?.isMeshStandardMaterial) object.castShadow = object.receiveShadow = true;
    }),
  );
  return null;
}

/** A transparent, lit canvas that fills its box. It stops rendering while it is off screen. */
export default function Scene({ label, fit, children }) {
  const boxRef = useRef(null);
  const [visible, setVisible] = useState(false);
  const supported = useSyncExternalStore(never, hasWebGL, () => false);

  useEffect(() => {
    // Several changes can arrive together; the last one is how things are now.
    const observer = new IntersectionObserver((changes) => setVisible(changes.at(-1).isIntersecting), {
      rootMargin: "100px",
    });
    observer.observe(boxRef.current);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={boxRef} role="group" aria-label={label} className="absolute inset-0 touch-pan-y">
      {supported && (
        <Canvas
          dpr={[1, 1.75]}
          camera={{ fov: FOV }}
          frameloop={visible ? "always" : "never"}
          shadows="percentage"
          gl={{ toneMapping: NeutralToneMapping }} // keeps the theme's colours as they are
        >
          <StageCamera fit={fit} />
          <Shadows />
          <ambientLight intensity={1.6} />
          <directionalLight position={[4, 8, 9]} intensity={2.2} castShadow shadow-normalBias={0.04} shadow-radius={5}>
            <orthographicCamera attach="shadow-camera" args={[-5, 5, 5, -5, 0.5, 40]} />
          </directionalLight>
          <pointLight position={[-8, 2, 6]} intensity={60} color={C.rose300} />
          <pointLight position={[8, -3, 6]} intensity={60} color={C.cyan300} />
          {children}
        </Canvas>
      )}
    </div>
  );
}
