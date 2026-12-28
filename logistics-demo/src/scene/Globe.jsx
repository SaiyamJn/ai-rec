"use client";

import { createContext, use, useCallback, useEffect, useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { Line } from "@react-three/drei";
import { useReducedMotion } from "framer-motion";
import { BackSide, CircleGeometry, Color, MathUtils, Matrix4, Object3D, Vector3 } from "three";
import { CITIES } from "@/lib/cities";
import { LAND, POINTS } from "./land";
import { C } from "./palette";
import { Grow, Label, usePick } from "./parts";
import Vehicle from "./Vehicle";

const RADIUS = 2.55;
const TILT = MathUtils.degToRad(14); // how far above the middle of the view the focus lies
const LIFT = 0.2; // keeps clear of the text below
const CLOSEST = 6;
const ONE_CITY = 1.9;
const STEPS = 64;
const DOT = 0.026;
const TRIP_SECONDS = 5;

/** The globe itself and how near it is, for everything on it. */
const GlobeContext = createContext(null);

const direction = (lat, lon) =>
  new Vector3(Math.cos(lat) * Math.sin(lon), Math.sin(lat), Math.cos(lat) * Math.cos(lon));
const cityAt = (name) => direction(...CITIES[name].map(MathUtils.degToRad));

/** Where every dot of the land goes: flat on the globe. */
function landDots() {
  const bits = Uint8Array.from(atob(LAND), (char) => char.charCodeAt(0));
  const dot = new Object3D();
  const dots = [];
  for (let i = 0; i < POINTS; i++) {
    if (!((bits[i >> 3] >> (i & 7)) & 1)) continue;
    dot.position.copy(direction(Math.asin(1 - (2 * i + 1) / POINTS), i * Math.PI * (3 - Math.sqrt(5))));
    dot.lookAt(dot.position.clone().multiplyScalar(2));
    dot.position.multiplyScalar(RADIUS + 0.004);
    dot.updateMatrix();
    dots.push(dot.matrix.clone());
  }
  return dots;
}

function Land() {
  const dotRef = useRef(null);
  const { zoom } = use(GlobeContext);
  const dots = useMemo(() => landDots(), []);
  const place = useCallback((mesh) => dots.forEach((matrix, i) => mesh?.setMatrixAt(i, matrix)), [dots]);
  useFrame(() => {
    // Nearby, the dots grow less than the globe does. They all share this one small shape.
    const size = DOT * zoom.current ** -0.35;
    if (Math.abs(dotRef.current.userData.size - size) < 0.0002) return;
    dotRef.current.copy(new CircleGeometry(size, 10));
    dotRef.current.userData.size = size;
  });
  return (
    <instancedMesh ref={place} args={[null, null, dots.length]}>
      <circleGeometry ref={dotRef} args={[DOT, 10]} userData={{ size: 0 }} />
      <meshBasicMaterial color={C.cyan300} />
    </instancedMesh>
  );
}

const GLOW = {
  uniforms: { rose: { value: new Color(C.rose500) }, cyan: { value: new Color(C.cyan500) } },
  vertexShader: `
    varying vec3 facing;
    void main() {
      facing = normalize(normalMatrix * normal);
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }`,
  fragmentShader: `
    uniform vec3 rose;
    uniform vec3 cyan;
    varying vec3 facing;
    void main() {
      float edge = clamp(-facing.z * 2.2, 0.0, 1.0);
      gl_FragColor = vec4(mix(rose, cyan, smoothstep(-0.7, 0.7, facing.x - facing.y)), edge * edge * 0.55);
    }`,
};

/** The light around the globe. */
const Glow = () => (
  <mesh scale={1.1}>
    <sphereGeometry args={[RADIUS, 64, 64]} />
    <shaderMaterial args={[GLOW]} side={BackSide} transparent depthWrite={false} />
  </mesh>
);

/** Keeps its children the same size on the screen, however near the globe is. */
function Steady({ size = 1, ...props }) {
  const ref = useRef(null);
  const { zoom } = use(GlobeContext);
  useFrame(() => ref.current.scale.setScalar(size / zoom.current));
  return <group ref={ref} {...props} />;
}

const TARGET = 0.25; // around a city, for clicks
const PINS = {
  from: { color: C.rose500, size: 1.7 },
  to: { color: C.white, size: 1.7 },
  lit: { color: C.amber500, size: 1.4 },
  plain: { color: C.white, size: 0.9 },
};

function City({ name, look, onPick }) {
  const at = useMemo(() => cityAt(name).multiplyScalar(RADIUS), [name]);
  const [hovered, pick] = usePick(onPick);
  const { ball } = use(GlobeContext);
  const { color, size } = PINS[look];
  const labelled = hovered || look !== "plain";
  return (
    <group position={at}>
      <Steady>
        <group {...pick}>
          <Grow scale={hovered ? size * 1.4 : size}>
            <mesh>
              <sphereGeometry args={[0.05, 20, 20]} />
              <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.5} />
            </mesh>
          </Grow>
          <mesh visible={false}>
            <sphereGeometry args={[TARGET]} />
          </mesh>
        </group>
        {labelled && <Label ball={ball} position={at.clone().setLength(0.26)} text={name} />}
      </Steady>
    </group>
  );
}

const RISES = { air: 0.3, sea: 0.1, road: 0.1, rail: 0.1, multimodal: 0.1 };

/** The points of the shortest way between two cities, which rises between them. */
function pathOf({ from, to, mode }) {
  const [a, b] = [cityAt(from), cityAt(to)];
  const angle = a.angleTo(b);
  const rise = Math.min(RISES[mode] * angle, 0.35) + 0.012;
  return Array.from({ length: STEPS + 1 }, (_, i) => {
    const t = i / STEPS;
    const point = new Vector3()
      .addScaledVector(a, Math.sin((1 - t) * angle))
      .addScaledVector(b, Math.sin(t * angle))
      .normalize();
    return point.multiplyScalar(RADIUS * (1 + rise * Math.sin(Math.PI * t)));
  });
}

const START = new Color(C.rose500);
const END = new Color(C.cyan300);
const SHADES = Array.from({ length: STEPS + 1 }, (_, i) =>
  START.clone()
    .lerp(END, i / STEPS)
    .toArray(),
);

/** A way between two cities, with something travelling along it: over and over, or as far as `progress` says. */
function Route({ from, to, mode, progress }) {
  const points = useMemo(() => pathOf({ from, to, mode }), [from, to, mode]);
  const length = useMemo(() => cityAt(from).angleTo(cityAt(to)) * RADIUS, [from, to]);
  const vehicleRef = useRef(null);
  const travelled = useRef(0);
  const reduced = useReducedMotion();
  const { zoom } = use(GlobeContext);
  const axes = useMemo(
    () => ({ side: new Vector3(), up: new Vector3(), ahead: new Vector3(), matrix: new Matrix4() }),
    [],
  );

  useFrame((_, delta) => {
    if (progress === undefined) travelled.current = reduced ? 0.5 : (travelled.current + delta / TRIP_SECONDS) % 1;
    else travelled.current = reduced ? progress : MathUtils.damp(travelled.current, progress, 3, delta);
    const place = travelled.current * STEPS;
    const step = Math.min(Math.floor(place), STEPS - 1);
    const { side, up, ahead, matrix } = axes;
    const { current: vehicle } = vehicleRef;
    vehicle.position.lerpVectors(points[step], points[step + 1], place - step);
    ahead.subVectors(points[step + 1], points[step]).normalize();
    side.crossVectors(vehicle.position, ahead).normalize();
    up.crossVectors(ahead, side);
    vehicle.quaternion.setFromRotationMatrix(matrix.makeBasis(side, up, ahead));
    const size = MathUtils.clamp(length * zoom.current * 0.8, 0.4, 1); // small enough to see the way
    // One that goes over and over comes up at the start, and is gone at the end.
    const shown = progress === undefined ? Math.min(Math.min(travelled.current, 1 - travelled.current) * 12, 1) : 1;
    vehicle.scale.setScalar(Math.max(size * shown, 0.001) / zoom.current);
  });

  return (
    <>
      <Line points={points} vertexColors={SHADES} lineWidth={3} />
      <group ref={vehicleRef}>
        <Vehicle mode={mode} />
      </group>
    </>
  );
}

/** Where to look to see these cities, and how near. */
function viewOf(cities) {
  const middle = cities.reduce((sum, name) => sum.add(cityAt(name)), new Vector3()).normalize();
  const spread = Math.max(...cities.map((name) => cityAt(name).angleTo(middle)));
  return {
    lat: Math.asin(middle.y),
    lon: Math.atan2(middle.x, middle.z),
    zoom: spread < 0.001 ? ONE_CITY : MathUtils.clamp(1.25 / Math.sqrt(spread), 1, CLOSEST),
  };
}

/** Returns a function that tells how many pixels the scene was dragged since it was last called, and whether it still is. */
function useDrag() {
  const canvas = useThree((state) => state.gl.domElement);
  const drag = useRef({ x: 0, y: 0, from: null });
  useEffect(() => {
    const d = drag.current;
    const down = (e) => {
      d.from = [e.clientX, e.clientY];
    };
    const move = (e) => {
      if (!d.from) return;
      d.x += e.clientX - d.from[0];
      d.y += e.clientY - d.from[1];
      d.from = [e.clientX, e.clientY];
    };
    const up = () => {
      d.from = null;
    };
    canvas.addEventListener("pointerdown", down);
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
    return () => {
      canvas.removeEventListener("pointerdown", down);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
    };
  }, [canvas]);
  return useCallback(() => {
    const { x, y, from } = drag.current;
    Object.assign(drag.current, { x: 0, y: 0 });
    return { x, y, held: Boolean(from) };
  }, []);
}

const block = (e) => e.stopPropagation();

/**
 * The world, turned to what matters now.
 * `focus`: the cities to look at; without any it keeps turning. `looks`: how cities stand out, as { name: look }.
 * `routes`: { id, from, to, mode, progress }. `onCity` gets the name of a clicked city.
 */
export default function Globe({ focus, looks = {}, routes = [], onCity }) {
  const placeRef = useRef(null);
  const ballRef = useRef(null);
  const zoomRef = useRef(1);
  const reduced = useReducedMotion();
  const takeDrag = useDrag();
  const turned = useRef({ lat: 0, lon: 0 }); // by hand
  const now = useRef({ lat: 0.35, lon: 1.2 });
  const key = focus.join();
  const view = useMemo(() => (key ? viewOf(key.split(",")) : null), [key]);

  useEffect(() => {
    turned.current = { lat: 0, lon: 0 };
  }, [view]);

  useFrame((_, delta) => {
    const hand = turned.current;
    const step = 0.006 / zoomRef.current;
    const { x, y, held } = takeDrag();
    hand.lon -= x * step;
    hand.lat = MathUtils.clamp(hand.lat + y * step, -1.2, 1.2);
    if (!view && !held && !reduced) hand.lon -= delta * 0.12;

    const ease = reduced ? 1 : 1 - Math.exp(-4 * delta);
    const lat = MathUtils.clamp((view?.lat ?? 0.35) + hand.lat, -1.4, 1.4);
    const lon = (view?.lon ?? 1.2) + hand.lon;
    now.current.lat += (lat - now.current.lat) * ease;
    now.current.lon += (MathUtils.euclideanModulo(lon - now.current.lon + Math.PI, Math.PI * 2) - Math.PI) * ease;
    zoomRef.current += ((view?.zoom ?? 1) - zoomRef.current) * ease;

    const further = (zoomRef.current - 1) * RADIUS; // the focus stays where it is while the globe grows
    placeRef.current.position.set(0, LIFT - further * Math.sin(TILT), -further * Math.cos(TILT));
    placeRef.current.scale.setScalar(zoomRef.current);
    placeRef.current.rotation.x = now.current.lat - TILT;
    ballRef.current.rotation.y = -now.current.lon;
  });

  const context = useMemo(() => ({ ball: ballRef, zoom: zoomRef }), []);
  return (
    <GlobeContext value={context}>
      <group ref={placeRef}>
        <group ref={ballRef}>
          <mesh onClick={block} onPointerOver={block}>
            <sphereGeometry args={[RADIUS, 96, 96]} />
            <meshStandardMaterial color={C.cyan950} roughness={0.75} />
          </mesh>
          <Land />
          {Object.keys(CITIES).map((name) => (
            <City key={name} name={name} look={looks[name] || "plain"} onPick={onCity && (() => onCity(name))} />
          ))}
          {routes.map((route) => (
            <Route key={`${route.id} ${route.mode}`} {...route} />
          ))}
        </group>
        <Glow />
      </group>
    </GlobeContext>
  );
}
