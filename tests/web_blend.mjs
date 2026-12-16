// Reproduce a gameplay route using the exported WASM module without a browser.
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {readFile} from "node:fs/promises";
import {resolve} from "node:path";

const root = resolve(process.argv[2]);
const Haeon = createRequire(import.meta.url)(resolve(root, "haeon.js"));
const core = await readFile(resolve(root, "core.js"));
const {prepare} = await import("data:text/javascript;base64," + core.toString("base64"));
const {run} = await prepare(await Haeon(), name => readFile(resolve(root, name)));
const route = JSON.parse(await readFile(new URL("../examples/Stride/blend.json", import.meta.url), "utf8"));
const results = route.map(op => run(op));
const poses = results.filter(row => row.joints);
assert.equal(poses.length, 2);
assert.equal(poses[0].phase, .75);
assert.deepEqual(poses[0].anim.blend.weights.map(row => row.weight), [.5, .5]);
assert.equal(poses[1].anim.blend.weights.length, 3);
const state = results.at(-1).snapshot;
assert.equal(state.frame, 70);
assert.deepEqual(state.state, {plants: 3, foot: "L"});
const at = run({op: "inspect", id: "bot"}).at;
assert.ok(Math.abs(at[0] + 1.580728) < 1e-4 && Math.abs(at[2] + .636327) < 1e-4);
console.log(JSON.stringify({frame: state.frame, state: state.state, at}));
