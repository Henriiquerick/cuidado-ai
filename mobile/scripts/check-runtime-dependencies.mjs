// Audit real Metro maps, including SDK 58 indexed maps, without dumping source.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, basename } from 'node:path';

function files(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap(entry =>
    entry.isDirectory() ? files(join(directory, entry.name)) : [join(directory, entry.name)]);
}
function sources(map) {
  if (Array.isArray(map.sections)) {
    return map.sections.flatMap(section => {
      assert.ok(section.map, 'External sourcemap sections must be resolved before audit');
      return sources(section.map);
    });
  }
  assert.ok(Array.isArray(map.sources), 'Missing sourcemap sources');
  return map.sources.map(source => source.replaceAll('\\', '/'));
}
const maps = files('dist').filter(file => file.endsWith('.map'));
assert.ok(maps.length, 'Export Android with --source-maps before auditing');
const lock = JSON.parse(readFileSync('package-lock.json', 'utf8'));
const forbidden = ['decode-uri-component', 'query-string'];
for (const name of forbidden) {
  assert.ok(!Object.keys(lock.packages).some(key => key.endsWith(`node_modules/${name}`)),
    `Forbidden dependency in current lockfile: ${name}`);
}
const reviewed = [...forbidden, 'glob', 'minimatch', 'zod', 'node-forge', 'uuid'];
const evidence = maps.map(file => {
  const bytes = readFileSync(file), all = sources(JSON.parse(bytes.toString('utf8')));
  const matches = Object.fromEntries(reviewed.map(name => [name,
    all.filter(source => source.includes(`/node_modules/${name}/`))]));
  for (const name of forbidden) assert.equal(matches[name].length, 0, `Forbidden runtime source: ${name}`);
  return { file: basename(file), sha256: createHash('sha256').update(bytes).digest('hex'),
    source_count: all.length, packages: Object.fromEntries(Object.entries(matches).map(([k,v]) => [k,v.length])) };
});
if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify(evidence, null, 2));
console.log(JSON.stringify({ gate: 'PASS', maps: evidence }));
