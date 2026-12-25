"use client";

import { useMemo } from "react";
import { Line, RoundedBox } from "@react-three/drei";
import { Model } from "./modelShapes";
import { C } from "./palette";
import { Ball, Core, Eased, Ground, HitBox, Label, Pulse, usePick } from "./parts";
import Rig from "./Rig";
import Scene from "./Scene";

const SERVICE = {
  ok: { color: C.cyan500, text: "" },
  degraded: { color: C.amber500, text: " · degraded" },
  offline: { color: C.rose500, text: " · offline" },
  checking: { color: C.slate400, text: " · checking" },
};
const ORBIT = 4.8;
const MAX_PROJECTS = 24;
const MAX_LABELS = 6;

function Service({ service, index, total }) {
  const position = useMemo(() => {
    const angle = (index / total) * Math.PI * 2 + 0.6;
    return [Math.cos(angle) * 2.8, 0, Math.sin(angle) * 2.8];
  }, [index, total]);
  const { color, text } = SERVICE[service.status];
  return (
    <group>
      <Line points={[position, [0, 0, 0]]} color={color} lineWidth={1.5} transparent opacity={0.5} />
      {service.status === "ok" && <Pulse from={position} offset={index / total} />}
      <RoundedBox args={[0.6, 0.6, 0.6]} radius={0.14} position={position}>
        <meshStandardMaterial color={color} roughness={0.35} />
      </RoundedBox>
      <Label position={[position[0], 0.65, position[2]]} text={service.label + text} />
    </group>
  );
}

function Project({ project, index, total, onOpen }) {
  const [hovered, handlers] = usePick(() => {
    document.body.style.cursor = "";
    onOpen(project.id);
  });
  const angle = (index / total) * Math.PI * 2;
  return (
    <group position={[Math.cos(angle) * ORBIT, 0, Math.sin(angle) * ORBIT]} {...handlers}>
      <HitBox args={[1.1, 1.1, 1.1]} />
      <Eased position={[0, hovered ? 0.2 : 0, 0]} scale={hovered ? 0.75 : 0.6} spin={hovered ? 1.2 : 0}>
        {project.status === "error" ? (
          <Ball position={[0, 0, 0]} radius={0.5} color={C.slate400} />
        ) : (
          <Model type={project.model_type} training={project.status !== "ready"} />
        )}
      </Eased>
      {(hovered || total <= MAX_LABELS) && (
        <Label
          position={[0, 0.95, 0]}
          strong={hovered}
          text={hovered ? `Open ${project.project_name}` : project.project_name}
        />
      )}
    </group>
  );
}

/** AiREC in the middle, its services around it, and the user's projects on the outer ring, shaped by model type. */
export default function WorkspaceMap({ services, projects, onOpenProject, className, fallback }) {
  const shown = projects.slice(0, MAX_PROJECTS);
  return (
    <Scene
      label="Map of your services and projects"
      fit={[ORBIT * 2 + 1.6, 7.6]}
      from={[0, 0.45, 1]}
      className={className}
      fallback={fallback}
    >
      <Rig speed={0.06} tilt={0.08}>
        <Ground y={-0.8} />
        <Core />
        {services.map((service, i) => (
          <Service key={service.key} service={service} index={i} total={services.length} />
        ))}
        {shown.map((project, i) => (
          <Project key={project.id} project={project} index={i} total={shown.length} onOpen={onOpenProject} />
        ))}
      </Rig>
    </Scene>
  );
}
