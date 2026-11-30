import React from "react";
import { useCurrentFrame } from "remotion";
import { C, MONO } from "../theme";
import { GridBg, FlowNode, FlowEdge, SceneTitle, LowerThird, Chip } from "../components/primitives";

const NODES = [
  { x: 850, y: 430, label: "desk-chief", sub: "coordinator", w: 240 },
  { x: 260, y: 240, label: "chart-analyst", sub: "price / structure", w: 260 },
  { x: 260, y: 600, label: "flow-analyst", sub: "volume / flow", w: 260 },
  { x: 1420, y: 240, label: "red-team", sub: "+ challenger · counterfactual", w: 300 },
  { x: 1420, y: 600, label: "guard", sub: "only holder of order tools", w: 300 },
  { x: 850, y: 760, label: "post-mortem", sub: "scorecards / lessons", w: 240 },
];

export const S1_Desk: React.FC = () => {
  const frame = useCurrentFrame();
  const cx = 970;
  const cy = 480;
  const center = (i: number) => ({
    x: NODES[i].x + NODES[i].w / 2,
    y: NODES[i].y + 40,
  });
  const pulse = (from: number, to: number, start: number, dur = 40) => ({
    from: start,
    to: start + dur,
  });
  return (
    <GridBg>
      <SceneTitle kicker="QODER CLOUD · MULTI-AGENT" title="A desk, not a chatbot" style={{ position: "absolute", left: 96, top: 64 }} />
      <Chip text="DISJOINT INPUTS · CODE-COMBINED" color={C.dim} style={{ position: "absolute", right: 96, top: 84 }} />
      {NODES.map((n, i) => (
        <FlowEdge
          key={`e${i}`}
          x1={cx}
          y1={cy}
          x2={center(i).x}
          y2={center(i).y}
          delay={30 + i * 8}
          particle={
            i === 1
              ? pulse(0, 1, 150)
              : i === 2
                ? pulse(0, 2, 200)
                : i === 3
                  ? pulse(0, 3, 250)
                  : i === 4
                    ? pulse(0, 4, 300)
                    : undefined
          }
        />
      ))}
      {NODES.map((n, i) => (
        <FlowNode
          key={i}
          x={n.x}
          y={n.y}
          w={n.w}
          label={n.label}
          sub={n.sub}
          delay={12 + i * 9}
          active={i === 0 || (frame > 150 && i === 1) || (frame > 250 && i === 3) || (frame > 300 && i === 4)}
        />
      ))}
      <LowerThird
        from={40}
        to={200}
        text="Specialized agents on Qoder Cloud, each with disjoint inputs."
        sub="No agent sees the whole picture — the code combines them."
      />
      <LowerThird
        from={210}
        to={410}
        text="Judgment may only veto or downsize. Never upsize."
        sub="The guard alone holds order tools; live, crypto and futures tools are denied on every template."
      />
    </GridBg>
  );
};

const ease = (frame: number, at: number) => Math.min(1, Math.max(0, (frame - at) / 25));