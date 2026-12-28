"use client";

import { C } from "./palette";

const Block = ({ at = [0, 0, 0], size, color = C.white, ...props }) => (
  <mesh position={at} {...props}>
    <boxGeometry args={size} />
    <meshStandardMaterial color={color} roughness={0.5} />
  </mesh>
);

const Wheels = ({ along }) =>
  along.map((z) => (
    <mesh key={z} position={[0, 0.04, z]} rotation={[0, 0, Math.PI / 2]}>
      <cylinderGeometry args={[0.05, 0.05, 0.24, 16]} />
      <meshStandardMaterial color={C.ink} roughness={0.8} />
    </mesh>
  ));

function Plane() {
  return (
    <group position={[0, 0.06, 0]}>
      <mesh rotation={[Math.PI / 2, 0, 0]}>
        <capsuleGeometry args={[0.065, 0.42, 8, 20]} />
        <meshStandardMaterial color={C.white} roughness={0.4} />
      </mesh>
      <Block at={[0, 0, 0.02]} size={[0.68, 0.02, 0.14]} />
      <Block at={[0, 0.02, -0.24]} size={[0.26, 0.016, 0.08]} />
      <Block at={[0, 0.1, -0.25]} size={[0.02, 0.16, 0.09]} color={C.rose500} />
      <Block at={[0.2, -0.045, 0.05]} size={[0.05, 0.05, 0.11]} color={C.rose500} />
      <Block at={[-0.2, -0.045, 0.05]} size={[0.05, 0.05, 0.11]} color={C.rose500} />
    </group>
  );
}

function Ship() {
  return (
    <group>
      <Block at={[0, 0.05, -0.04]} size={[0.2, 0.1, 0.6]} color={C.rose700} />
      <mesh position={[0, 0.05, 0.31]} rotation={[0, Math.PI / 4, 0]}>
        <boxGeometry args={[0.1414, 0.1, 0.1414]} />
        <meshStandardMaterial color={C.rose700} roughness={0.5} />
      </mesh>
      <Block at={[0, 0.2, -0.27]} size={[0.16, 0.2, 0.1]} />
      <Block at={[0, 0.15, -0.12]} size={[0.17, 0.1, 0.13]} color={C.cyan500} />
      <Block at={[0, 0.15, 0.03]} size={[0.17, 0.1, 0.13]} color={C.amber500} />
      <Block at={[0, 0.15, 0.18]} size={[0.17, 0.1, 0.13]} color={C.cyan300} />
      <Block at={[0, 0.25, -0.12]} size={[0.17, 0.1, 0.13]} color={C.white} />
    </group>
  );
}

function Truck() {
  return (
    <group>
      <Block at={[0, 0.17, -0.09]} size={[0.22, 0.24, 0.42]} />
      <Block at={[0, 0.15, -0.09]} size={[0.225, 0.05, 0.422]} color={C.cyan500} />
      <Block at={[0, 0.13, 0.22]} size={[0.2, 0.18, 0.14]} color={C.rose500} />
      <Block at={[0, 0.17, 0.285]} size={[0.16, 0.07, 0.02]} color={C.ink} />
      <Wheels along={[-0.22, -0.08, 0.22]} />
    </group>
  );
}

function Train() {
  return (
    <group>
      <Block at={[0, 0.14, 0.24]} size={[0.18, 0.18, 0.24]} color={C.rose500} />
      <Block at={[0, 0.17, 0.355]} size={[0.13, 0.07, 0.02]} color={C.ink} />
      <Block at={[0, 0.13, -0.02]} size={[0.18, 0.16, 0.22]} color={C.cyan500} />
      <Block at={[0, 0.13, -0.27]} size={[0.18, 0.16, 0.22]} color={C.white} />
      <Wheels along={[0.3, 0.18, 0.04, -0.08, -0.21, -0.33]} />
    </group>
  );
}

const MODELS = { air: Plane, sea: Ship, road: Truck, rail: Train, multimodal: Ship };

/** Something that carries goods. It stands on the ground, and its front points along z. */
export default function Vehicle({ mode }) {
  const Model = MODELS[mode];
  return <Model />;
}
