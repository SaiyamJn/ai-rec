"use client";

import { useRef } from "react";
import { RoundedBox } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useReducedMotion } from "framer-motion";
import { itemName, matchPercent } from "@/lib/delivery";
import { C } from "./palette";
import { Eased, HitBox, Label, Plate, Product, Star, usePick } from "./parts";
import Rig from "./Rig";

const PER_ROW = 4;
const ACROSS = 1.75; // from one product to the next
const DEPTH = 1.75; // of a step
const RISE = 0.75;
const TAU = Math.PI * 2;
const BURST_SECONDS = 1.1;

/** Feedback on its way to AiREC. */
function Burst() {
  const ref = useRef(null);
  const age = useRef(0);
  const reduced = useReducedMotion();
  useFrame((_, delta) => {
    age.current = Math.min(age.current + delta / BURST_SECONDS, 1);
    ref.current.visible = !reduced && age.current < 1;
    ref.current.position.y = 0.6 + age.current * 3;
    ref.current.rotation.y = age.current * 8;
    ref.current.scale.setScalar(1 - age.current * 0.7);
  });
  return (
    <mesh ref={ref}>
      <octahedronGeometry args={[0.26]} />
      <meshStandardMaterial color={C.rose300} emissive={C.rose500} emissiveIntensity={0.6} />
    </mesh>
  );
}

/** A flat ring, filled as far as the match goes. */
const MatchRing = ({ score, color }) => (
  <group rotation={[-Math.PI / 2, 0, 0]}>
    <mesh position={[0, 0, 0.01]}>
      <ringGeometry args={[0.64, 0.78, 64]} />
      <meshStandardMaterial color={C.cyan950} />
    </mesh>
    <mesh position={[0, 0, 0.02]}>
      <ringGeometry args={[0.64, 0.78, 64, 1, Math.PI / 2 - score * TAU, score * TAU]} />
      <meshStandardMaterial color={color} />
    </mesh>
  </group>
);

function Result({ item, rank, position, selected, feedback, onPick }) {
  const [hovered, handlers] = usePick(onPick);
  const { skipped, clicked, rating = 0, count = 0 } = feedback || {};
  const { score, matches_all } = item;
  const name = itemName(item);
  const scored = score != null;
  return (
    <group position={position} {...handlers}>
      <Plate radius={0.58} height={0.08} color={clicked ? C.rose500 : C.white} lit={hovered || selected} />
      {scored && <MatchRing score={score} color={matches_all === false ? C.slate400 : C.rose500} />}
      <Eased
        position={[0, selected ? 1 : hovered ? 0.75 : 0.58, 0]}
        scale={selected ? 1.25 : 1}
        spin={selected ? 1.3 : 0}
        tip={skipped ? 1.35 : 0}
      >
        <HitBox args={[1.1, 1.1, 1.1]} />
        <Product name={name} muted={skipped} />
      </Eased>
      {Array.from({ length: rating }, (_, i) => (
        <Star key={i} position={[(i - (rating - 1) / 2) * 0.34, selected ? 1.95 : 1.35, 0]} />
      ))}
      {count > 0 && <Burst key={count} />}
      <Label position={[0, 0.05, 0.85]} text={scored ? `${rank} · ${matchPercent(score)}` : String(rank)} />
      {(selected || hovered) && <Label position={[0, selected ? 2.2 : 1.6, 0]} text={name} strong />}
    </group>
  );
}

/** The results as products on a stepped shelf, best match top left. The ring around each shows how well it matches. */
export default function Shelf({ items, active, onActive, feedback }) {
  const rows = Math.ceil(items.length / PER_ROW);
  const heightOf = (row) => (rows - 1 - row) * RISE;
  const depthOf = (row) => (row - (rows - 1) / 2) * DEPTH + (3 - rows) * 0.4;
  return (
    <Rig sway={0.12}>
      {Array.from({ length: rows - 1 }, (_, row) => (
        <RoundedBox
          key={row}
          args={[PER_ROW * ACROSS + 0.2, heightOf(row), DEPTH]}
          radius={0.06}
          position={[0, heightOf(row) / 2, depthOf(row)]}
        >
          <meshStandardMaterial color={row % 2 ? C.cyan800 : C.cyan900} roughness={0.75} />
        </RoundedBox>
      ))}
      {items.map((item, i) => {
        const row = Math.floor(i / PER_ROW);
        return (
          <Result
            key={i}
            item={item}
            rank={i + 1}
            position={[((i % PER_ROW) - (PER_ROW - 1) / 2) * ACROSS, heightOf(row), depthOf(row)]}
            selected={i === active}
            feedback={feedback[i]}
            onPick={() => onActive(i === active ? null : i)}
          />
        );
      })}
    </Rig>
  );
}
