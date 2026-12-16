// Exercise the exported JS bridge and real WASM with a byte-addressable loader.
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {open, readFile} from "node:fs/promises";
import {resolve} from "node:path";

const root = resolve(process.argv[2]);
const Haeon = createRequire(import.meta.url)(resolve(root, "haeon.js"));
const core = await readFile(resolve(root, "core.js"));
const {prepare} = await import("data:text/javascript;base64," + core.toString("base64"));
let reads = 0, total = 0, active = 0, peak = 0;
async function load(name, offset, length) {
    if (!name.endsWith(".hvg")) return readFile(resolve(root, name));
    assert.ok(Number.isInteger(offset) && offset >= 0 && length > 0);
    total += length;
    reads++;
    peak = Math.max(peak, ++active);
    const file = await open(resolve(root, name), "r");
    try {
        const bytes = new Uint8Array(length);
        const result = await file.read(bytes, 0, length, offset);
        assert.equal(result.bytesRead, length);
        return bytes;
    } finally {
        active--;
        await file.close();
    }
}

const {game, run, settle, geometry} = await prepare(await Haeon(), load);
const info = Object.values(game.virtualFiles)[0];
assert.equal(total, info.header);
const view = {height: 768, aspect: 4 / 3};
const near = await settle(view);
assert.equal(near.ready, true);
assert.equal(near.selected, 12);
assert.equal(total, info.header + near.readBytes);
assert.ok(total < info.size / 10);
run({op:"warp", at:[0,0,1100], look:[0,0]});
const pending = run({op:"geometry", ...view});
assert.equal(pending.selected, near.selected);
assert.equal(pending.ready, false);
const count = reads;
await Promise.all([geometry(pending), geometry(pending)]);
assert.equal(reads, count + 1);
const far = await settle(view);
assert.equal(far.selected, 1);
run({op:"warp", at:[-6,0,-1], look:[0,0]});
const back = await settle(view);
assert.ok(back.evicted > 0 && back.triangles > far.triangles);
assert.ok(back.resident <= back.budget && peak <= back.io);
assert.equal(total, info.header + back.readBytes);
assert.ok(total < info.size / 4);
const hit = run({op:"sweep", origin:[0,2,0], direction:[0,-1,0], radius:0.2, distance:5});
assert.equal(hit.id, "platform");
assert.ok(Math.abs(hit.distance - 1.58) < 1e-4);
console.log(JSON.stringify({reads, total, peak, size:info.size, hit}));
