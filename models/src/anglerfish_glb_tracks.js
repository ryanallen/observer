// The anglerfish's actions layer: swim keeps every bone but the jaw, jaw keeps only the jaw (so both play at once).
// node models/src/anglerfish_glb_tracks.js models/anglerfish.glb
const fs = require('fs');
const f = process.argv[2], b = fs.readFileSync(f);
const n = b.readUInt32LE(12), j = JSON.parse(b.slice(20, 20 + n).toString()), bin = b.slice(20 + n);
const keepIf = { swim: name => name !== 'DEF-jaw', jaw: name => name === 'DEF-jaw' };
for (const a of j.animations) {
  const want = keepIf[a.name];
  if (!want) continue;
  // the sampled export keys every bone and every path; only rotations are keyed
  const keep = a.channels.filter(c => want(j.nodes[c.target.node].name) && c.target.path === 'rotation');
  const used = [...new Set(keep.map(c => c.sampler))];
  a.samplers = used.map(i => a.samplers[i]);
  a.channels = keep.map(c => ({ ...c, sampler: used.indexOf(c.sampler) }));
  console.log(a.name, 'channels', a.channels.length, a.channels.map(c => j.nodes[c.target.node].name + '.' + c.target.path).join(' '));
}
let js = Buffer.from(JSON.stringify(j)); const pad = (4 - js.length % 4) % 4; js = Buffer.concat([js, Buffer.alloc(pad, 0x20)]);
const head = Buffer.alloc(20); head.writeUInt32LE(0x46546C67, 0); head.writeUInt32LE(2, 4);
head.writeUInt32LE(12 + 8 + js.length + bin.length, 8); head.writeUInt32LE(js.length, 12); head.writeUInt32LE(0x4E4F534A, 16);
fs.writeFileSync(f, Buffer.concat([head, js, bin]));
