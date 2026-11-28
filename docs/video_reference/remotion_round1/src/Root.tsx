import React from 'react';
import { Composition } from 'remotion';
import { OpAmpScene } from './OpAmpScene';
import scene from './scene.json';

const FPS = 30;

/** One scene from the SlideShift plan, drawn by React. The plan (model + checks) stays in Python. */
export const Root: React.FC = () => (
  <Composition
    id="OpAmpScene"
    component={OpAmpScene}
    durationInFrames={Math.ceil(scene.seconds * FPS)}
    fps={FPS}
    width={1920}
    height={1080}
    defaultProps={{ scene }}
  />
);
