"use client";

import { fullness, isLow, SHELVES } from "@/lib/stock";
import { C } from "./palette";
import { Grow, Label, usePick } from "./parts";

const COLUMNS = 4;
const ROWS = 3;
const BAY = { width: 1.5, height: 1.45, depth: 0.95 };
const BOX = 0.4;
const ACROSS = 3;
const MOST = ACROSS * 2; // boxes in a bay
const COLORS = { electronics: C.cyan500, components: C.rose500, metals: C.cyan800, plastics: C.amber500 };

const Beam = ({ at, size, color = C.white, lit }) => (
  <mesh position={at}>
    <boxGeometry args={size} />
    <meshStandardMaterial color={color} emissive={color} emissiveIntensity={lit ? 0.4 : 0} roughness={0.6} />
  </mesh>
);

/** A box with tape on top and a label in front. One that is still on its way is see-through. */
const Box = ({ at, color, coming }) => (
  <Grow position={at}>
    <mesh>
      <boxGeometry args={[BOX, BOX, BOX]} />
      <meshStandardMaterial color={color} roughness={0.6} transparent={coming} opacity={coming ? 0.28 : 1} />
    </mesh>
    {!coming && (
      <>
        <Beam at={[0, BOX / 2, 0]} size={[0.07, 0.01, BOX]} color={C.cream} />
        <Beam at={[0.08, -0.07, BOX / 2]} size={[0.15, 0.11, 0.01]} color={C.cream} />
      </>
    )}
  </Grow>
);

function Bay({ sku, at, units, coming, chosen, onChoose }) {
  const [hovered, pick] = usePick(onChoose);
  const { name, category } = SHELVES[sku];
  const low = isLow(units) && !coming;
  const there = Math.max(Math.round(fullness(units) * MOST), 1);
  const all = Math.min(Math.max(Math.round(fullness(units + coming) * MOST), there), MOST);
  const lit = chosen || hovered;
  return (
    <group position={at} {...pick}>
      <Beam
        at={[0, 0.03, 0]}
        size={[BAY.width - 0.1, 0.06, BAY.depth]}
        color={chosen ? C.rose500 : low ? C.rose300 : C.slate200}
        lit={lit}
      />
      {Array.from({ length: all }, (_, i) => (
        <Box
          key={`${i} ${i >= there}`}
          at={[((i % ACROSS) - 1) * (BOX + 0.05), 0.06 + BOX * (Math.floor(i / ACROSS) + 0.5), lit ? 0.12 : 0]}
          color={COLORS[category]}
          coming={i >= there}
        />
      ))}
      <mesh visible={false} position={[0, BAY.height / 2, 0]}>
        <boxGeometry args={[BAY.width, BAY.height, BAY.depth]} />
      </mesh>
      {(lit || low) && (
        <Label
          strong={chosen}
          position={[0, 0.03, BAY.depth / 2 + 0.05]}
          text={lit ? `${name}: ${units}` : `${units} left`}
        />
      )}
    </group>
  );
}

/** The products in stock on their shelves. `stock` is { sku: { units, coming } }. */
export default function Shelves({ stock, chosen, onChoose }) {
  const width = COLUMNS * BAY.width;
  const height = ROWS * BAY.height;
  return (
    <group position={[0, 0.3 - height / 2, 0]} rotation={[0.12, -0.22, 0]}>
      {[-1, 0, 1].map((side) => (
        <group key={side}>
          <Beam
            at={[(side * width) / 2, height / 2, -BAY.depth / 2]}
            size={[0.08, height + 0.1, 0.08]}
            color={C.cyan900}
          />
          <Beam
            at={[(side * width) / 2, height / 2, BAY.depth / 2]}
            size={[0.08, height + 0.1, 0.08]}
            color={C.cyan900}
          />
        </group>
      ))}
      {Object.keys(SHELVES).map((sku, i) => (
        <Bay
          key={sku}
          sku={sku}
          at={[((i % COLUMNS) - (COLUMNS - 1) / 2) * BAY.width, (ROWS - 1 - Math.floor(i / COLUMNS)) * BAY.height, 0]}
          {...stock[sku]}
          chosen={sku === chosen}
          onChoose={() => onChoose(sku)}
        />
      ))}
    </group>
  );
}
