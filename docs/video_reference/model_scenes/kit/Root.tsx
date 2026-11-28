import React from 'react';
import { Composition } from 'remotion';
import { TransitionSeries, linearTiming } from '@remotion/transitions';
import { fade } from '@remotion/transitions/fade';
import { OpAmpScene } from './OpAmpScene';
import { SceneData, SceneView, Theme } from './Kit';
import scene from './scene.json';

const FPS = 30;
const FADE = 18; // frames of cross fade between scenes

type ChapterProps = { theme: Theme; scenes: SceneData[] };
const empty: ChapterProps = { theme: { primary: '#840031', accent: '#FD6965' }, scenes: [] };

/** The chapter: every scene the model wrote and code checked, joined by short cross fades. */
const Chapter: React.FC<ChapterProps> = ({ theme, scenes }) => (
  <TransitionSeries>
    {scenes.flatMap((s, i) => {
      const parts = [
        <TransitionSeries.Sequence key={`s${i}`} durationInFrames={Math.ceil(s.seconds * FPS)}>
          <SceneView scene={s} theme={theme} />
        </TransitionSeries.Sequence>,
      ];
      if (i + 1 < scenes.length) {
        parts.push(<TransitionSeries.Transition key={`t${i}`} presentation={fade()} timing={linearTiming({ durationInFrames: FADE })} />);
      }
      return parts;
    })}
  </TransitionSeries>
);

/** One scene at one moment, for the checks: all of it, its text only, or its drawing only. */
const SceneStill: React.FC<{ theme: Theme; scene: SceneData; layer: string; atTime: number }> = ({ theme, scene: s, layer, atTime }) => (
  <SceneView scene={s} theme={theme} layer={layer} atTime={atTime} />
);

export const Root: React.FC = () => (
  <>
    <Composition id="OpAmpScene" component={OpAmpScene} durationInFrames={Math.ceil(scene.seconds * FPS)} fps={FPS}
                 width={1920} height={1080} defaultProps={{ scene }} />
    <Composition id="Chapter" component={Chapter} fps={FPS} width={1920} height={1080} defaultProps={empty}
                 durationInFrames={1}
                 calculateMetadata={({ props }) => ({
                   durationInFrames: Math.max(1, props.scenes.reduce((n, s) => n + Math.ceil(s.seconds * FPS), 0)
                     - FADE * Math.max(0, props.scenes.length - 1)),
                 })} />
    <Composition id="SceneStill" component={SceneStill} fps={FPS} width={1920} height={1080} durationInFrames={1}
                 defaultProps={{ theme: empty.theme, scene: { title: '', seconds: 1, audio: '', words: [], elements: [] }, layer: 'all', atTime: 0 }} />
  </>
);
