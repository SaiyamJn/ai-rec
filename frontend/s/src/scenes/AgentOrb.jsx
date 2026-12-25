"use client";

import { useRef } from "react";
import { MeshDistortMaterial } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useReducedMotion } from "framer-motion";
import { MathUtils } from "three";
import { C } from "./palette";
import { Eased } from "./parts";
import { Board, BOARD_VIEW } from "./ResultsMap";
import Rig from "./Rig";
import Scene from "./Scene";

function Orb({ thinking, ring }) {
  const groupRef = useRef(null);
  const ringRef = useRef(null);
  const materialRef = useRef(null);
  const reduced = useReducedMotion();
  useFrame(({ pointer }, delta) => {
    const group = groupRef.current;
    if (!reduced) ringRef.current.rotation.z += delta * (thinking ? 3 : 0.4);
    group.rotation.y = MathUtils.damp(group.rotation.y, pointer.x * 0.7, 5, delta);
    group.rotation.x = MathUtils.damp(group.rotation.x, 0.35 - pointer.y * 0.5, 5, delta);
    materialRef.current.distort = MathUtils.damp(materialRef.current.distort, thinking ? 0.6 : 0.25, 4, delta);
  });
  return (
    <group ref={groupRef}>
      <mesh>
        <icosahedronGeometry args={[1.15, 24]} />
        <MeshDistortMaterial
          ref={materialRef}
          color={C.rose700}
          distort={0.25}
          speed={reduced ? 0 : 2}
          roughness={0.2}
        />
      </mesh>
      <group ref={ringRef} rotation={[Math.PI / 2.3, 0, 0]} visible={ring}>
        <mesh>
          <torusGeometry args={[1.75, 0.035, 12, 96, Math.PI * 1.5]} />
          <meshStandardMaterial color={C.cyan700} roughness={0.3} />
        </mesh>
        <mesh position={[1.75, 0, 0]}>
          <sphereGeometry args={[0.13, 20, 20]} />
          <meshStandardMaterial color={C.ink} roughness={0.3} />
        </mesh>
      </group>
    </group>
  );
}

/**
 * The super agent: follows the pointer, and gets restless while it thinks. Its last answer lies around it,
 * with the best matches closest.
 */
export default function AgentOrb({ thinking, groups, active, onActive, className }) {
  const answered = groups.length > 0;
  const state = thinking
    ? "The agent is thinking"
    : answered
      ? "Results around the agent, best matches closest"
      : "The agent is ready";
  return (
    <Scene label={state} {...BOARD_VIEW} className={className}>
      <Rig sway={answered ? 0.3 : 0} speed={answered ? 0.08 : 0} tilt={0}>
        <Eased position={[0, answered ? 0.55 : 0, 0]} scale={answered ? 0.5 : 1.45}>
          <Orb thinking={thinking} ring={thinking || !answered} />
        </Eased>
        {answered && <Board groups={groups} active={active} onActive={onActive} />}
      </Rig>
    </Scene>
  );
}
