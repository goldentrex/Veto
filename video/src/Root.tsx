import React from "react";
import { Composition, Series, Audio, staticFile } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/700.css";
import { FPS, W, H, SCENES, TOTAL } from "./theme";
import { TOTAL as LIGHT_TOTAL } from "./light/theme";
import { BEATS } from "./light/Explanation";
import { S0_Hook } from "./scenes/S0_Hook";
import { S1_Desk } from "./scenes/S1_Desk";
import { S2_Pipeline } from "./scenes/S2_Pipeline";
import { S3_Discipline } from "./scenes/S3_Discipline";
import { S4_Cockpit } from "./scenes/S4_Cockpit";
import { S5_Risk } from "./scenes/S5_Risk";
import { S6_Results } from "./scenes/S6_Results";
import { S7_Close } from "./scenes/S7_Close";

const MechanismDark: React.FC = () => (
  <>
    <Series>
      <Series.Sequence durationInFrames={SCENES.S0}><S0_Hook /></Series.Sequence>
      <Series.Sequence durationInFrames={SCENES.S1}><S1_Desk /></Series.Sequence>
      <Series.Sequence durationInFrames={SCENES.S2}><S2_Pipeline /></Series.Sequence>
      <Series.Sequence durationInFrames={SCENES.S3}><S3_Discipline /></Series.Sequence>
      <Series.Sequence durationInFrames={SCENES.S4}><S4_Cockpit /></Series.Sequence>
      <Series.Sequence durationInFrames={SCENES.S5}><S5_Risk /></Series.Sequence>
      <Series.Sequence durationInFrames={SCENES.S6}><S6_Results /></Series.Sequence>
      <Series.Sequence durationInFrames={SCENES.S7}><S7_Close /></Series.Sequence>
    </Series>
    <Audio
      src={staticFile("audio/ambient.wav")}
      volume={(f) => Math.min(1, f / 90, (TOTAL - f) / 150) * 0.8}
    />
  </>
);

const XFADE = 8;

const Explanation: React.FC = () => (
  <>
    <TransitionSeries>
      {BEATS.map(({ Comp, frames }, i) => (
        <React.Fragment key={i}>
          <TransitionSeries.Sequence durationInFrames={frames + (i < BEATS.length - 1 ? XFADE : 0)}>
            <Comp />
          </TransitionSeries.Sequence>
          {i < BEATS.length - 1 ? (
            <TransitionSeries.Transition presentation={fade()} timing={linearTiming({ durationInFrames: XFADE })} />
          ) : null}
        </React.Fragment>
      ))}
    </TransitionSeries>
    <Audio
      src={staticFile("audio/drive.wav")}
      volume={(f) => Math.min(1, f / 60, (LIGHT_TOTAL - f) / 120) * 0.62}
    />
  </>
);

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="SubmissionDemo" component={Explanation} durationInFrames={LIGHT_TOTAL} fps={FPS} width={W} height={H} />
    <Composition id="MechanismDark" component={MechanismDark} durationInFrames={TOTAL} fps={FPS} width={W} height={H} />
  </>
);