// Audit the actual exported client assets, not only source or fixtures.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

function files(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap(entry =>
    entry.isDirectory() ? files(join(directory, entry.name)) : [join(directory, entry.name)]);
}
const assets = files('dist').filter(file => /\.(js|json|html)$/.test(file));
assert.ok(assets.some(file => file.endsWith('.js')), 'Export a bundle before auditing.');
const forbidden = ['RISK_DATABASE_URL', 'RISK_READER_DATABASE_URL', 'postgresql://', 'postgres://',
  'service_role', 'cuidado_ai_risk_reader', 'h3_cell', 'h3_resolution', 'snapshot_id', 'model_version', 'data_version', 'latlng_to_cell'];
for (const file of assets) {
  const content = readFileSync(file, 'utf8');
  for (const marker of forbidden) assert.ok(!content.includes(marker), `Forbidden runtime marker: ${marker}`);
  assert.ok(!/-----BEGIN (?:RSA |EC )?PRIVATE KEY-----/.test(content), 'Private key in bundle');
}
console.log(`Bundle audit passed: ${assets.length} assets, no database credentials or internal spatial/model metadata.`);
