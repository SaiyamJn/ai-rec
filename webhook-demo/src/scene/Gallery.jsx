"use client";

import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { useReducedMotion } from "framer-motion";
import { KINDS } from "@/lib/kinds";
import { C } from "./palette";
import { Eased, HitBox, Label, Person, Plate, Star, usePick } from "./parts";
import Rig from "./Rig";

const onRing = (i, count, radius, y = 0) => {
  const angle = (i / count) * Math.PI * 2;
  return [Math.cos(angle) * radius, y, Math.sin(angle) * radius];
};

/** One item, with near copies circling it. */
const Similar = () => (
  <>
    <mesh>
      <boxGeometry args={[0.7, 0.7, 0.7]} />
      <meshStandardMaterial color={C.rose500} roughness={0.35} />
    </mesh>
    {[C.rose300, C.rose700, C.rose300, C.rose500, C.rose700].map((color, i) => (
      <mesh key={i} position={onRing(i, 5, 0.9)}>
        <boxGeometry args={[0.3, 0.3, 0.3]} />
        <meshStandardMaterial color={color} roughness={0.35} />
      </mesh>
    ))}
  </>
);

const People = () =>
  ["a", "bc", "def"].map((name, i) => (
    <group key={name} position={onRing(i, 3, 0.6)}>
      <Person name={name} />
    </group>
  ));

/** An item under a circle of stars. */
const Rated = () => (
  <>
    <mesh position={[0, -0.1, 0]}>
      <dodecahedronGeometry args={[0.5]} />
      <meshStandardMaterial color={C.cyan500} roughness={0.3} />
    </mesh>
    {Array.from({ length: 5 }, (_, i) => (
      <Star key={i} position={onRing(i, 5, 0.85, 0.4)} />
    ))}
  </>
);

/** Three sliders whose knobs move by themselves. */
function Sliders() {
  const ref = useRef(null);
  const reduced = useReducedMotion();
  useFrame(({ clock }) => {
    if (reduced) return;
    ref.current.children.forEach((knob, i) => {
      knob.position.y = Math.sin(clock.elapsedTime * 1.3 + i * 2) * 0.38;
    });
  });
  const xs = [-0.55, 0, 0.55];
  return (
    <>
      {xs.map((x) => (
        <mesh key={x} position={[x, 0, 0]}>
          <capsuleGeometry args={[0.05, 1.1, 6, 12]} />
          <meshStandardMaterial color={C.slate300} roughness={0.5} />
        </mesh>
      ))}
      <group ref={ref}>
        {xs.map((x, i) => (
          <mesh key={x} position={[x, (i - 1) * 0.25, 0]}>
            <sphereGeometry args={[0.2, 24, 24]} />
            <meshStandardMaterial color={[C.rose500, C.amber500, C.cyan500][i]} roughness={0.3} />
          </mesh>
        ))}
      </group>
    </>
  );
}

const MODELS = { content: Similar, collaborative: People, hybrid: Rated, parameter_driven: Sliders };

function Stand({ kind, position, available, selected, onPick }) {
  const [hovered, handlers] = usePick(available ? onPick : undefined);
  const Model = MODELS[kind.id];
  const turns = available && kind.id !== "parameter_driven";
  return (
    <group position={position} {...handlers}>
      <Plate
        radius={1.2}
        height={0.3}
        color={selected ? C.rose500 : available ? C.white : C.slate300}
        lit={hovered && !selected}
      />
      <Eased
        position={[0, 0.3, 0]}
        scale={selected ? 1.15 : available ? 1 : 0.7}
        spin={!turns ? 0 : hovered || selected ? 1.4 : 0.35}
      >
        <group position={[0, 0.62, 0]}>
          <HitBox args={[2.2, 1.4, 2.2]} />
          <Model />
        </group>
      </Eased>
      <Label position={[0, 0, 1.55]} text={kind.title} quiet={!available} strong={selected || hovered} />
    </group>
  );
}

/** The four kinds of recommendation. Click one to choose it. */
export default function Gallery({ availableKinds, kindId, onKind }) {
  return (
    <Rig sway={0.1}>
      {KINDS.map((kind, i) => (
        <Stand
          key={kind.id}
          kind={kind}
          position={[i % 2 ? 2 : -2, 0, i < 2 ? -2.1 : 1.9]}
          available={availableKinds.has(kind.id)}
          selected={kind.id === kindId}
          onPick={() => onKind(kind.id)}
        />
      ))}
    </Rig>
  );
}
