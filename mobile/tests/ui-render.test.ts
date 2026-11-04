// Render the actual RN components through the installed React Native Web adapter.
// This checks content/accessible structure, not native TalkBack or device layout.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync, existsSync } from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import type { ComponentType } from 'react';

const require = createRequire(import.meta.url);
const React = require('react') as typeof import('react');
const { renderToStaticMarkup } = require('react-dom/server') as { renderToStaticMarkup: (node: unknown) => string };
const ts = require('typescript') as typeof import('typescript');
const cache = new Map<string, { exports: Record<string, unknown> }>();
function load(filename: string): Record<string, unknown> {
  const file = [filename, `${filename}.tsx`, `${filename}.ts`].find(candidate => existsSync(candidate));
  if (!file) throw new Error('Missing test module');
  const cached = cache.get(file);
  if (cached) return cached.exports;
  const module = { exports: {} };
  cache.set(file, module);
  const code = ts.transpileModule(readFileSync(file, 'utf8'), { compilerOptions: {
    jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true,
  } }).outputText;
  const localRequire = (id: string): unknown => {
    if (id === 'react-native') return require('react-native-web');
    if (id === 'expo-constants') return { expoConfig: { version: '1.0.0' } };
    if (id.startsWith('@/')) return load(path.resolve('src', id.slice(2)));
    if (id.startsWith('.')) return load(path.resolve(path.dirname(file), id));
    return require(id);
  };
  new Function('module', 'exports', 'require', code)(module, module.exports, localRequire);
  return module.exports;
}
function render(name: string, props: Record<string, unknown>) {
  const component = load(path.resolve('src/components', name)).default as ComponentType<Record<string, unknown>>;
  return renderToStaticMarkup(React.createElement(component, props));
}

test('actual risk panel renders loading without stale guidance and success in requested hierarchy', () => {
  const loading = render('risk-panel', { state: { kind: 'loading' }, details: false, onToggleDetails() {} });
  assert.match(loading, /Consultando os dados históricos/);
  assert.ok(!loading.includes('Como se cuidar agora'));
  const assessment = { status: 'ASSESSMENT_PARTIAL', reference: { start: '2026-01-01', end: '2026-08-31' },
    overall: { index: 85, confidence: 'MEDIUM' }, theft: { index: 75, confidence: 'MEDIUM' }, robbery: { index: null, confidence: 'LOW' } };
  const props = { state: { kind: 'success', assessment }, details: false, onToggleDetails() {} };
  const html = render('risk-panel', props);
  assert.ok(html.indexOf('O que isso significa?') < html.indexOf('Como se cuidar agora'));
  assert.ok(html.indexOf('Como se cuidar agora') < html.indexOf('Furtos</'));
  assert.match(html, /Dados insuficientes/);
  assert.match(html, /role="heading"/);
  assert.match(html, /Celular menos exposto/);
  assert.ok(!html.includes('Índice histórico:'));
  const details = render('risk-panel', { ...props, details: true });
  for (const heading of ['Leitura simples', 'Dados históricos', 'Limitações', 'Metodologia resumida']) assert.ok(details.includes(heading));
  assert.ok(details.includes('Índice histórico:'));
});

test('actual feedback initial render keeps an accessible optional choice without premature reasons', () => {
  const html = render('feedback-panel', { status: 'ASSESSMENT_PARTIAL' });
  assert.match(html, /Esta informação foi útil/);
  assert.match(html, /role="button"/);
  assert.match(html, /aria-label="Sim"/);
  assert.match(html, /aria-label="Não"/);
  assert.ok(!html.includes('As dicas foram úteis'));
  assert.ok(!html.includes('As dicas não foram úteis'));
});
