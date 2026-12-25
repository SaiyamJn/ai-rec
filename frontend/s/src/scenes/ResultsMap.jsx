"use client";

import { useMemo } from "react";
import { Line } from "@react-three/drei";
import { matchPercent } from "@/format";
import { C, GROUP_COLORS } from "./palette";
import { Ball, Eased, Ground, Label } from "./parts";
import Rig from "./Rig";
import Scene from "./Scene";

const INNER = 1.15; // where a perfect match lies
const RIM = 3.9; // where the outer ring lies
const STEPS = [1, 2, 5, 10, 20, 25]; // percent between two rings
const GOLDEN = 0.618034;

/** Rings from the best to the poorest result, and how far from the middle a match lies. */
function useScale(groups) {
  return useMemo(() => {
    const scores = groups.flatMap((g) => g.items.map((item) => item.score));
    const scored = scores.every((s) => s != null);
    const away = scored ? (1 - Math.min(...scores)) * 100 : 0;
    const step = STEPS.find((s) => s * 4 >= away) ?? 25;
    const rings = Math.max(Math.ceil(away / step), 2);
    const radiusAt = (share) => INNER + share * (RIM - INNER);
    return {
      rings: Array.from({ length: rings }, (_, i) => ({
        radius: radiusAt((i + 1) / rings),
        label: scored && `${100 - (i + 1) * step}%`,
      })),
      radiusOf: (item, i, items) => radiusAt(scored ? ((1 - item.score) * 100) / (rings * step) : i / items.length),
    };
  }, [groups]);
}

/**
 * Results on a target: the better the match, the closer to the middle. Every group has its own part of the
 * circle, starting on the left. Grey results do not meet everything that was asked for.
 */
export function Board({ groups, active, onActive, onPick = onActive }) {
  const { rings, radiusOf } = useScale(groups);
  const several = groups.length > 1;
  const part = (Math.PI * 2) / groups.length;
  const total = groups.reduce((sum, g) => sum + g.items.length, 0);
  return (
    <>
      <Ground />
      {rings.map(({ radius, label }) => (
        <group key={radius}>
          <mesh rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[radius - 0.015, radius + 0.015, 96]} />
            <meshBasicMaterial color={C.slate400} />
          </mesh>
          {label && <Label quiet position={[0, 0, radius]} text={label} />}
        </group>
      ))}
      {groups.map(({ id, name, items }, g) => {
        const color = GROUP_COLORS[g % GROUP_COLORS.length];
        const middle = Math.PI / 2 + (several ? part / 2 : 0) + g * part;
        return (
          <group key={id}>
            {several && (
              <Label
                color={color}
                position={[Math.cos(middle) * (RIM + 0.4), 0.1, Math.sin(middle) * (RIM + 0.4)]}
                text={name}
              />
            )}
            {items.map((item, i) => {
              const angle = middle + (((0.5 + i * GOLDEN) % 1) - 0.5) * part * (several ? 0.8 : 1);
              const away = radiusOf(item, i, items);
              const on = active?.group === id && active.index === i;
              const size = (i === 0 ? 0.36 : total > 20 ? 0.16 : 0.23) * (on ? 1.3 : 1);
              const at = [Math.cos(angle) * away, size, Math.sin(angle) * away];
              const share = item.score == null ? "" : ` ${matchPercent(item.score)}`;
              return (
                <group key={item.item_id}>
                  {on && (
                    <Line
                      points={[
                        [0, 0.02, 0],
                        [at[0], 0.02, at[2]],
                      ]}
                      color={C.ink}
                      lineWidth={2}
                    />
                  )}
                  <Eased position={at}>
                    <Ball
                      radius={size}
                      color={item.matches_all === false ? C.slate400 : color}
                      onHover={(hovering) => onActive(hovering ? { group: id, index: i } : null)}
                      onPick={() => onPick({ group: id, index: i })}
                    />
                    {(on || (!active && i < (several ? 1 : 3))) && (
                      <Label strong={on} position={[0, size + 0.35, 0]} text={`${item.title}${share}`} />
                    )}
                  </Eased>
                </group>
              );
            })}
          </group>
        );
      })}
    </>
  );
}

export const BOARD_VIEW = { fit: [8.7, 7.2], from: [0, 1.1, 1] };

/** The results of one request around the request itself. `active` is the index of the highlighted one. */
export default function ResultsMap({ items, active, onActive, onPick, className }) {
  const groups = useMemo(() => [{ id: "all", items }], [items]);
  return (
    <Scene label="Results by match. Better matches are closer to the middle." {...BOARD_VIEW} className={className}>
      <Rig sway={0.3} tilt={0}>
        <Ball position={[0, 0.5, 0]} radius={0.5} color={C.ink} segments={32} />
        <Board
          groups={groups}
          active={active === null ? null : { group: "all", index: active }}
          onActive={(next) => onActive(next && next.index)}
          onPick={({ index }) => onPick(index)}
        />
      </Rig>
    </Scene>
  );
}
