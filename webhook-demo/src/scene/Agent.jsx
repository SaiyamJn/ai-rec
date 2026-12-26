"use client";

import { useRef } from "react";
import { MeshDistortMaterial } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useReducedMotion } from "framer-motion";
import { MathUtils } from "three";
import { itemName } from "@/lib/delivery";
import { C } from "./palette";
import { Eased, HitBox, Label, MatchRing, Person, Plate, Product, usePick } from "./parts";
import Rig from "./Rig";

const MAX_RESULTS = 12;
const EDGE = 3.75; // where things wait before the first answer
const GOLDEN = Math.PI * (3 - Math.sqrt(5)); // from one result to the next: this angle spreads any number of them evenly
const spiral = (i) => 1.2 * Math.sqrt(i + 1.7);

/** The agent follows the pointer, and gets restless while it thinks. */
function Orb({ thinking, onPick }) {
  const groupRef = useRef(null);
  const ringRef = useRef(null);
  const materialRef = useRef(null);
  const reduced = useReducedMotion();
  const [hovered, handlers] = usePick(onPick);
  useFrame(({ pointer }, delta) => {
    const { rotation } = groupRef.current;
    if (!reduced) ringRef.current.rotation.z += delta * (thinking ? 4 : 0.4);
    rotation.y = MathUtils.damp(rotation.y, pointer.x * 0.7, 5, delta);
    rotation.x = MathUtils.damp(rotation.x, 0.35 - pointer.y * 0.5, 5, delta);
    const material = materialRef.current;
    material.distort = MathUtils.damp(material.distort, thinking ? 0.6 : hovered ? 0.4 : 0.25, 4, delta);
  });
  return (
    <group ref={groupRef} {...handlers}>
      <mesh>
        <icosahedronGeometry args={[1.15, 24]} />
        <MeshDistortMaterial
          ref={materialRef}
          color={C.rose700}
          emissive={C.rose500}
          emissiveIntensity={hovered ? 0.25 : 0}
          distort={0.25}
          speed={reduced ? 0 : 2}
          roughness={0.2}
        />
      </mesh>
      <group ref={ringRef} rotation={[Math.PI / 2.3, 0, 0]}>
        <mesh>
          <torusGeometry args={[1.75, 0.045, 12, 96, Math.PI * 1.5]} />
          <meshStandardMaterial color={C.cyan700} roughness={0.3} />
        </mesh>
        <mesh position={[1.75, 0, 0]}>
          <sphereGeometry args={[0.14, 20, 20]} />
          <meshStandardMaterial color={C.ink} roughness={0.3} />
        </mesh>
      </group>
    </group>
  );
}

function Thing({ name, Model, angle, radius, item, rank, selected, onPick }) {
  const [hovered, handlers] = usePick(onPick);
  return (
    <group {...handlers}>
      <Eased position={[Math.cos(angle) * radius, 0, Math.sin(angle) * radius]}>
        {item && <Plate radius={0.5} height={0.08} color={C.white} lit={hovered || selected} />}
        {item?.score != null && (
          <group scale={0.82}>
            <MatchRing score={item.score} color={item.matches_all ? C.rose500 : C.slate400} />
          </group>
        )}
        <Eased
          position={[0, selected ? 1 : hovered ? 0.75 : 0.55, 0]}
          scale={selected ? 1.2 : 0.85}
          spin={selected ? 1.3 : 0}
        >
          <HitBox args={[1.1, 1.2, 1.1]} />
          <Model name={name} />
        </Eased>
        {rank && <Label position={[0, 0.05, 0.7]} text={String(rank)} />}
        {(selected || hovered || rank === 1) && (
          <Label position={[0, selected ? 1.9 : 1.4, 0]} text={name} strong={selected || hovered} />
        )}
      </Eased>
    </group>
  );
}

/**
 * AiREC's agent, among the things it was trained on. The results of its last answer come out of it and stay the
 * closer, the better they are. Clicking the agent or a thing before that suggests what to ask.
 */
export default function Agent({ thinking, results, active, onActive, choices, people, onChoice, onIdea }) {
  const answered = results.length > 0;
  return (
    <>
      <Eased position={[0, answered ? 1 : 1.7, 0]} scale={answered ? 0.62 : 1.1}>
        <Orb thinking={thinking} onPick={onIdea} />
      </Eased>
      <Rig spin={thinking ? 0.9 : 0.06}>
        {answered
          ? results
              .slice(0, MAX_RESULTS)
              .map((item, i) => (
                <Thing
                  key={`${itemName(item)} ${i}`}
                  name={itemName(item)}
                  Model={Product}
                  item={item}
                  rank={i + 1}
                  angle={i * GOLDEN + Math.PI / 2}
                  radius={spiral(i)}
                  selected={i === active}
                  onPick={() => onActive(i === active ? null : i)}
                />
              ))
          : choices.map((name, i) => (
              <Thing
                key={name}
                name={name}
                Model={people ? Person : Product}
                angle={(i / choices.length) * Math.PI * 2}
                radius={EDGE}
                onPick={() => onChoice(name)}
              />
            ))}
      </Rig>
    </>
  );
}
