import React from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';

type Scene = {
  title: string;
  circuit: string;
  r1: string;
  r2: string;
  vin: string;
  gain: number;
  vout: number;
  words: [string, number, number][];
  seconds: number;
  primary: string;
  accent: string;
  thread: string[];
  threadStop: number | null;
};

const INK = '#2b2f36';
const FAINT = '#f3e6ea';

/** Maths typeset by KaTeX from a fixed template filled by code (values already checked against the slide). */
const TeX: React.FC<{ tex: string; size: number; color?: string; style?: React.CSSProperties }> = ({
  tex,
  size,
  color = INK,
  style,
}) => (
  <span
    className="lbl"
    style={{ fontSize: size, color, ...style }}
    dangerouslySetInnerHTML={{ __html: katex.renderToString(tex, { throwOnError: false }) }}
  />
);

const ease = (frame: number, start: number, length: number) =>
  interpolate(frame, [start, start + length], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.inOut(Easing.cubic),
  });

/** "100k" -> "100\,\text{k}\Omega" */
const ohms = (shown: string) => shown.replace(/^([\d.]+)\s*([kKM]?)$/, (_m, n, unit) => `${n}\\,\\text{${unit}}\\Omega`);

/** The first time the voice says one of `wanted`, else `fallback` (seconds). */
const whenSaid = (words: Scene['words'], wanted: string[], fallback: number) => {
  const hit = words.find(([w]) => wanted.some((x) => w.toLowerCase().replace(/[^a-z0-9.]/g, '').startsWith(x)));
  return hit ? hit[1] : fallback;
};

// ---------------------------------------------------------------- the circuit (inverting amplifier)
// Grid units: everything is placed on this 820 x 600 board, so labels have their own room and never
// sit on a wire. The labels are HTML (KaTeX) placed over the drawing at the same coordinates.
const WIRES = [
  'M 80 352 L 80 290 L 160 290', // source to R1
  'M 280 290 L 330 290', // R1 to the minus input
  'M 300 290 L 300 110 L 380 110', // node to R2
  'M 520 110 L 620 110 L 620 340', // R2 down to the output
  'M 560 340 L 690 340', // output
  'M 330 390 L 290 390 L 290 470', // plus input to ground
  'M 80 408 L 80 470', // source to ground
];

const resistorPath = (x0: number, x1: number, y: number) => {
  const n = 6;
  const step = (x1 - x0) / (2 * n);
  let d = `M ${x0} ${y}`;
  for (let i = 1; i < 2 * n; i++) d += ` L ${x0 + i * step} ${y + (i % 2 ? -16 : 16)}`;
  return d + ` L ${x1} ${y}`;
};

const Ground: React.FC<{ x: number; y: number }> = ({ x, y }) => (
  <g stroke={INK} strokeWidth={4}>
    <line x1={x - 26} y1={y} x2={x + 26} y2={y} />
    <line x1={x - 16} y1={y + 9} x2={x + 16} y2={y + 9} />
    <line x1={x - 7} y1={y + 18} x2={x + 7} y2={y + 18} />
  </g>
);

const Circuit: React.FC<{ scene: Scene; frame: number; fps: number }> = ({ scene, frame, fps }) => {
  const draw = ease(frame, 0.2 * fps, 1.4 * fps);
  const labels = ease(frame, 1.2 * fps, 0.6 * fps);
  const t = frame / fps;
  // Current: dots move along the input path and the feedback path once the circuit is drawn.
  const flow = (path: [number, number][], offset: number) => {
    const total = path.slice(1).reduce((s, p, i) => s + Math.hypot(p[0] - path[i][0], p[1] - path[i][1]), 0);
    let at = ((t * 140 + offset) % total + total) % total;
    for (let i = 1; i < path.length; i++) {
      const seg = Math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]);
      if (at <= seg) {
        const k = at / seg;
        return [path[i - 1][0] + (path[i][0] - path[i - 1][0]) * k, path[i - 1][1] + (path[i][1] - path[i - 1][1]) * k];
      }
      at -= seg;
    }
    return path[0];
  };
  const inputPath: [number, number][] = [[80, 352], [80, 290], [330, 290]];
  const feedback: [number, number][] = [[300, 290], [300, 110], [620, 110], [620, 340]];
  const dots = draw > 0.98 ? [0, 90, 180].map((o) => flow(inputPath, o)).concat([0, 140, 280].map((o) => flow(feedback, o))) : [];
  return (
    <div style={{ position: 'relative', width: 820, height: 600 }}>
      <svg width={820} height={600} style={{ position: 'absolute', inset: 0 }}>
        {WIRES.map((d, i) => (
          <path key={i} d={d} fill="none" stroke={INK} strokeWidth={4} strokeLinejoin="round"
                pathLength={1} strokeDasharray={1} strokeDashoffset={1 - draw} />
        ))}
        <path d={resistorPath(160, 280, 290)} fill="none" stroke={INK} strokeWidth={4} pathLength={1}
              strokeDasharray={1} strokeDashoffset={1 - draw} />
        <path d={resistorPath(380, 520, 110)} fill="none" stroke={INK} strokeWidth={4} pathLength={1}
              strokeDasharray={1} strokeDashoffset={1 - draw} />
        <polygon points="330,230 330,450 560,340" fill={FAINT} stroke={scene.primary} strokeWidth={5}
                 opacity={draw} />
        <circle cx={80} cy={380} r={28} fill="white" stroke={INK} strokeWidth={4} opacity={draw} />
        <path d="M 64 380 Q 72 364 80 380 T 96 380" fill="none" stroke={scene.accent} strokeWidth={4} opacity={draw} />
        <Ground x={80} y={470} />
        <Ground x={290} y={470} />
        <circle cx={690} cy={340} r={8} fill={scene.primary} />
        {dots.map(([x, y], i) => (
          <circle key={i} cx={x} cy={y} r={7} fill={scene.accent} />
        ))}
      </svg>
      <div style={{ opacity: labels }}>
        <TeX tex="-" size={40} color={scene.primary} style={{ position: 'absolute', left: 344, top: 264 }} />
        <TeX tex="+" size={40} color={scene.primary} style={{ position: 'absolute', left: 344, top: 364 }} />
        <TeX tex={`R_1 = ${ohms(scene.r1)}`} size={34} color={scene.primary} style={{ position: 'absolute', left: 118, top: 316 }} />
        <TeX tex={`R_2 = ${ohms(scene.r2)}`} size={34} color={scene.primary} style={{ position: 'absolute', left: 380, top: 30 }} />
        <TeX tex="v_i" size={40} color={scene.accent} style={{ position: 'absolute', left: 8, top: 356 }} />
        <TeX tex="v_o" size={40} color={scene.primary} style={{ position: 'absolute', left: 706, top: 316 }} />
      </div>
    </div>
  );
};

// ---------------------------------------------------------------- the scope
const Scope: React.FC<{ label: string; peak: string; amplitude: number; invert: boolean; color: string;
  progress: number; cursor: number }> = ({ label, peak, amplitude, invert, color, progress, cursor }) => {
  const w = 900;
  const h = 300;
  const BAND = 64;                               // the label band at the top: no trace there
  const MID = BAND + (h - BAND) / 2;
  const HALF = (h - BAND) / 2 - 18;
  const pts: string[] = [];
  for (let i = 0; i <= 400; i++) {
    const x = 30 + ((w - 60) * i) / 400;
    const y = MID - (invert ? -1 : 1) * amplitude * Math.sin((4 * Math.PI * i) / 400) * HALF;
    pts.push(`${i ? 'L' : 'M'} ${x.toFixed(1)} ${y.toFixed(1)}`);
  }
  return (
    <div style={{ position: 'relative', width: w, height: h, borderRadius: 18, background: '#fbfbfd',
                  border: `3px solid ${FAINT}` }}>
      <svg width={w} height={h} style={{ position: 'absolute', inset: 0 }}>
        {Array.from({ length: 9 }).map((_, i) => (
          <line key={i} x1={30 + ((w - 60) * i) / 8} y1={BAND} x2={30 + ((w - 60) * i) / 8} y2={h - 14} stroke="#eceef3" strokeWidth={2} />
        ))}
        <line x1={30} y1={MID} x2={w - 30} y2={MID} stroke="#c9ccd6" strokeWidth={2} />
        <path d={pts.join(' ')} fill="none" stroke={color} strokeWidth={6} strokeLinejoin="round"
              pathLength={1} strokeDasharray={1} strokeDashoffset={1 - progress} />
        <line x1={30 + (w - 60) * cursor} y1={BAND} x2={30 + (w - 60) * cursor} y2={h - 14}
              stroke={INK} strokeWidth={2} strokeDasharray="8 8" opacity={progress > 0.02 ? 0.6 : 0} />
      </svg>
      <TeX tex={label} size={40} color={color} style={{ position: 'absolute', left: 22, top: 12 }} />
      <div className="lbl" style={{ position: 'absolute', right: 22, top: 18, fontSize: 28, fontWeight: 700, color: INK,
                    fontFamily: 'Segoe UI, sans-serif', opacity: progress > 0.3 ? 1 : 0 }}>{peak}</div>
    </div>
  );
};

// ---------------------------------------------------------------- the scene
// The overlap check renders a frame twice: only the text ("labels") and only the drawing ("drawing").
const LAYER_CSS: Record<string, string> = {
  labels: '.root * { visibility: hidden !important; } .root .lbl, .root .lbl * { visibility: visible !important; }',
  drawing: '.root .lbl, .root .lbl * { visibility: hidden !important; }',
  all: '',
};

export const OpAmpScene: React.FC<{ scene: Scene; layer?: string }> = ({ scene, layer = 'all' }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const traceStart = 1.6;
  const traceEnd = scene.seconds * 0.7;
  const progress = interpolate(t, [traceStart, traceEnd], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const gainAt = whenSaid(scene.words, ['ten', 'times'], scene.seconds * 0.5);
  const outAt = whenSaid(scene.words, ['gives'], scene.seconds * 0.72);
  const g = Math.abs(scene.gain);
  // The subtitle: the group of seven words being said.
  const index = scene.words.findIndex(([, s, e]) => t >= s && t < e + 0.2);
  const group = index < 0 ? null : Math.floor(index / 7);
  const line = group === null ? '' : scene.words.slice(group * 7, group * 7 + 7).map((w) => w[0]).join(' ');
  return (
    <AbsoluteFill className="root" style={{ background: 'white', fontFamily: 'Segoe UI, sans-serif' }}>
      <style>{LAYER_CSS[layer] ?? ''}</style>
      <Audio src={staticFile('narration.mp3')} />
      {/* header: chapter badge, the chapter thread, the title */}
      <div style={{ position: 'absolute', left: 42, top: 33, padding: '8px 26px', borderRadius: 22,
                    background: scene.primary, color: 'white', fontWeight: 700, fontSize: 22 }}>CHAPTER 01</div>
      <div style={{ position: 'absolute', right: 60, top: 30, display: 'flex', gap: 14 }}>
        {scene.thread.map((stop, i) => (
          <div key={stop} style={{ padding: '8px 20px', borderRadius: 23, fontSize: 22, fontWeight: 700,
                                   background: i === scene.threadStop ? scene.primary : FAINT,
                                   color: i === scene.threadStop ? 'white' : scene.primary }}>{stop}</div>
        ))}
      </div>
      <div className="lbl" style={{ position: 'absolute', top: 104, width: '100%', textAlign: 'center', fontSize: 52, fontWeight: 700,
                    color: scene.primary, opacity: ease(frame, 0, 0.5 * fps) }}>{scene.title}</div>
      {/* left: the circuit; right: the scope */}
      <div style={{ position: 'absolute', left: 60, top: 220 }}>
        <Circuit scene={scene} frame={frame} fps={fps} />
      </div>
      <div style={{ position: 'absolute', left: 940, top: 200, display: 'grid', gap: 28 }}>
        <Scope label="v_i" peak={`peak ${scene.vin} V`} amplitude={0.9} invert={false} color={scene.accent}
               progress={progress} cursor={progress} />
        <Scope label="v_o" peak={`peak ${Math.abs(scene.vout)} V`} amplitude={0.9} invert={scene.gain < 0}
               color={scene.primary} progress={progress} cursor={progress} />
      </div>
      {/* the maths, when the voice reaches it */}
      <div style={{ position: 'absolute', left: 940, top: 860, width: 900, display: 'grid', gap: 10 }}>
        <div style={{ opacity: ease(frame, gainAt * fps, 0.5 * fps) }}>
          <TeX size={40} color={scene.primary}
               tex={`A_v = -\\frac{R_2}{R_1} = -\\frac{${ohms(scene.r2)}}{${ohms(scene.r1)}} = -${g}`} />
        </div>
        <div style={{ opacity: ease(frame, outAt * fps, 0.5 * fps) }}>
          <TeX size={40} color={INK}
               tex={`v_o = A_v\\, v_i = -${g} \\times ${scene.vin}\\,\\text{V} = ${scene.vout}\\,\\text{V}`} />
        </div>
      </div>
      {/* subtitle */}
      {line && (
        <div style={{ position: 'absolute', bottom: 40, left: 0, right: 0, display: 'flex', justifyContent: 'center' }}>
          <div style={{ background: scene.primary, color: 'white', fontSize: 32, padding: '10px 26px', borderRadius: 18 }}>
            {line}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
