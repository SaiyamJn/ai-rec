"use client";

import { useThree } from "@react-three/fiber";
import { BackSide } from "three";
import { inWords, levelOf, nextValue } from "@/lib/filters";
import { C } from "./palette";
import { Eased, HitBox, Label, Person, Plate, Product, usePick } from "./parts";
import Rig from "./Rig";

const RADIUS = 3.75;
const MAX_TUBES = 6;
const TUBE = 1.4; // height
const ROOMY = 700; // px; narrower scenes only name the requirements that are set

function Choice({ name, Model, angle, selected, dimmed, toCenter, onPick }) {
  const [hovered, handlers] = usePick(onPick);
  const radius = selected && toCenter ? 0 : RADIUS;
  return (
    <group {...handlers}>
      <Eased
        position={[Math.cos(angle) * radius, selected ? 1 : hovered ? 0.8 : 0.6, Math.sin(angle) * radius]}
        scale={selected ? 1.35 : hovered ? 1.1 : 0.9}
        spin={selected ? 1.2 : 0}
      >
        <HitBox args={[1.1, 1.3, 1.1]} />
        <Model name={name} muted={dimmed && !hovered} />
        {(selected || hovered) && <Label position={[0, 0.95, 0]} text={name} strong />}
      </Eased>
    </group>
  );
}

/** One requirement, as a measuring tube from its lowest to its highest value. Click it to step through the values. */
function Tube({ filter, value, position, onChange }) {
  const [hovered, handlers] = usePick(() => onChange(nextValue(filter, value)));
  const roomy = useThree((state) => state.size.width > ROOMY);
  const set = value !== undefined;
  const height = set ? Math.max(levelOf(filter, value) * TUBE, 0.08) : 0.001;
  return (
    <group position={position} {...handlers}>
      <Plate radius={0.52} height={0.12} color={set ? C.rose700 : C.cyan900} lit={hovered} />
      <group position={[0, 0.12, 0]}>
        <mesh position={[0, TUBE / 2, 0]}>
          <cylinderGeometry args={[0.36, 0.36, TUBE, 40, 1, true]} />
          <meshBasicMaterial
            color={C.cyan300}
            transparent
            opacity={hovered ? 0.4 : 0.22}
            side={BackSide}
            depthWrite={false}
          />
        </mesh>
        <mesh position={[0, height / 2, 0]} scale={[1, height, 1]} visible={set}>
          <cylinderGeometry args={[0.3, 0.3, 1, 40]} />
          <meshStandardMaterial color={C.rose500} roughness={0.35} />
        </mesh>
      </group>
      {(set || hovered || roomy) && (
        <Label
          position={[0, TUBE + 0.4, 0]}
          text={set ? `${filter.label}: ${inWords(filter, value)}` : filter.label}
          strong={set || hovered}
        />
      )}
    </group>
  );
}

/** A turntable of items or people to choose from. In the middle: the requirements the model takes, or else the chosen one. */
export default function Picker({ choices, people, chosen, onChoose, filters, values, onFilter }) {
  const tubes = filters.filter((f) => f.type !== "list").slice(0, MAX_TUBES);
  const Model = people ? Person : Product;
  return (
    <>
      <mesh position={[0, 0.01, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[RADIUS - 0.03, RADIUS + 0.03, 128]} />
        <meshStandardMaterial color={C.cyan300} />
      </mesh>
      <Rig spin={0.09}>
        {choices.map((name, i) => (
          <Choice
            key={name}
            name={name}
            Model={Model}
            angle={(i / choices.length) * Math.PI * 2}
            selected={name === chosen}
            dimmed={Boolean(chosen) && name !== chosen}
            toCenter={tubes.length === 0}
            onPick={() => onChoose(name === chosen ? "" : name)}
          />
        ))}
      </Rig>
      {choices.length > 0 && tubes.length === 0 && (
        <Plate radius={1} height={0.25} color={chosen ? C.rose500 : C.cream} />
      )}
      {tubes.map((filter, i) => (
        <Tube
          key={filter.name}
          filter={filter}
          value={values[filter.name]}
          position={[((i % 3) - 1) * 1.75, 0, tubes.length > 3 ? (i < 3 ? -1 : 1.6) : 0.3]}
          onChange={(value) => onFilter(filter.name, value)}
        />
      ))}
    </>
  );
}
