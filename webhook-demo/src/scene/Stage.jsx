"use client";

import Agent from "./Agent";
import Gallery from "./Gallery";
import { C } from "./palette";
import Picker from "./Picker";
import Plaza from "./Plaza";
import Scene from "./Scene";
import Shelf from "./Shelf";
import Station from "./Station";

const RADIUS = 4.6;

/** The 3D side of the app: a round stage, on which each step puts its own things. */
export default function Stage({ station, label, plaza, gallery, picker, agent, shelf, className }) {
  return (
    <Scene label={label} fit={[10, 8.4]} from={[0, 0.8, 1]} className={className}>
      <group position={[0, -0.5, 0]}>
        <mesh position={[0, -0.2, 0]}>
          <cylinderGeometry args={[RADIUS, RADIUS + 0.1, 0.4, 128]} />
          <meshStandardMaterial color={C.white} roughness={0.8} />
        </mesh>
        <mesh position={[0, -0.41, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
          <planeGeometry args={[60, 60]} />
          <shadowMaterial opacity={0.14} />
        </mesh>
        <Station active={station === "plaza"}>
          <Plaza {...plaza} />
        </Station>
        <Station active={station === "gallery"}>
          <Gallery {...gallery} />
        </Station>
        <Station active={station === "picker"}>
          <Picker {...picker} />
        </Station>
        <Station active={station === "agent"}>
          <Agent {...agent} />
        </Station>
        <Station active={station === "shelf"}>
          <Shelf {...shelf} />
        </Station>
      </group>
    </Scene>
  );
}
