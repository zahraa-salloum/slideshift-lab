// Renders for the scene writer: the bundle is made once, then stills (for the checks) and the chapter video.
// Usage: node render.mjs job.json   job = {"stills": [{"props": {...}, "out": "x.png"}], "video": {"props": {...}, "out": "c.mp4"}}
import { bundle } from '@remotion/bundler';
import { renderMedia, renderStill, selectComposition } from '@remotion/renderer';
import { readFileSync } from 'node:fs';
import path from 'node:path';

const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const job = JSON.parse(readFileSync(process.argv[2], 'utf-8'));
const serveUrl = await bundle({ entryPoint: path.resolve('src/index.ts'), publicDir: path.resolve('public') });

for (const still of job.stills ?? []) {
  const composition = await selectComposition({ serveUrl, id: 'SceneStill', inputProps: still.props, browserExecutable: EDGE });
  await renderStill({ serveUrl, composition, output: still.out, inputProps: still.props, browserExecutable: EDGE });
  console.log('still', still.out);
}
if (job.video) {
  const composition = await selectComposition({ serveUrl, id: 'Chapter', inputProps: job.video.props, browserExecutable: EDGE });
  await renderMedia({ serveUrl, composition, codec: 'h264', outputLocation: job.video.out, inputProps: job.video.props,
                      browserExecutable: EDGE, concurrency: 4 });
  console.log('video', job.video.out);
}
