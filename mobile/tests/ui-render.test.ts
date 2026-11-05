// Render the actual RN components through the installed React Native Web adapter.
// This checks content/accessible structure, not native TalkBack or device layout.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync, existsSync } from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import type { ComponentType } from 'react';
import { createFeedbackSession } from '../src/experience/feedback-session.ts';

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
    if (id === 'expo-symbols') return { SymbolView: () => null }; // Native glyph loading is device-only.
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
  assert.match(loading, /Consultando sua região/);
  assert.ok(!loading.includes('Como se cuidar agora'));
  const assessment = { status: 'ASSESSMENT_PARTIAL', reference: { start: '2026-01-01', end: '2026-08-31' },
    overall: { index: 85, confidence: 'MEDIUM' }, theft: { index: 75, confidence: 'MEDIUM' }, robbery: { index: null, confidence: 'LOW' } };
  const props = { state: { kind: 'success', assessment }, details: false, onToggleDetails() {} };
  const html = render('risk-panel', props);
  assert.ok(!html.includes('O que isso significa?'));
  assert.ok(html.includes('Entenda esta avaliação'));
  assert.ok(html.indexOf('Como se cuidar agora') < html.indexOf('Furtos</'));
  assert.match(html, /Dados insuficientes/);
  assert.match(html, /role="heading"/);
  assert.match(html, /Celular menos exposto/);
  assert.ok(!html.includes('Índice histórico:'));
  const details = render('risk-panel', { ...props, details: true });
  for (const heading of ['Leitura simples', 'Dados históricos', 'Limitações', 'Metodologia resumida']) assert.ok(details.includes(heading));
  assert.ok(details.includes('Índice histórico:'));
});

test('all visual bands keep text and distinct ordinal shapes; unavailable never renders a low band', () => {
  const labels = ['Muito baixa concentração histórica', 'Baixa concentração histórica', 'Concentração histórica moderada',
    'Alta concentração histórica', 'Muito alta concentração histórica'];
  const marks = [];
  for (const [i, index] of [0, 20, 40, 60, 80].entries()) {
    const scope = { index, confidence: 'MEDIUM' };
    const html = render('risk-panel', { state: { kind: 'success', assessment: { status: 'ASSESSMENT_AVAILABLE',
      reference: { start: '2026-01-01', end: '2026-08-31' }, overall: scope, theft: scope, robbery: scope } }, details: false, onToggleDetails() {} });
    assert.ok(html.includes(labels[i]));
    assert.ok(html.includes('Jan–Ago/2026'));
    assert.ok(html.includes('Não estima se uma pessoa será vítima'));
    assert.ok(!html.includes('Índice histórico:'));
    marks.push(render('concentration-mark', { band: ['VERY_LOW', 'LOW', 'MODERATE', 'HIGH', 'VERY_HIGH'][i] }));
  }
  assert.equal(new Set(marks).size, 5);
  const empty = render('risk-panel', { state: { kind: 'unavailable', message: 'Dados insuficientes', assessment: {
    status: 'ASSESSMENT_PARTIAL', reference: { start: '2026-01-01', end: '2026-08-31' },
    overall: { index: null, confidence: 'LOW' }, theft: { index: null, confidence: 'LOW' }, robbery: { index: null, confidence: 'LOW' },
  } }, details: true, onToggleDetails() {} });
  assert.ok(empty.includes('Dados insuficientes'));
  assert.ok(!empty.includes('Muito baixa'));
  assert.ok(!empty.includes('Índice histórico: 0'));
});

const form = { helpful: null, reason: null, comment: '', commentExpanded: false, state: 'idle', invalid: false, confirmation: false,
  onChoose() {}, onReason() {}, onComment() {}, onExpandComment() {}, onSend() {} };
test('feedback progressively reveals only matching v2 reasons and opt-in comment; null reason can still send', () => {
  const initial = render('feedback-form', form);
  assert.ok(!initial.includes('O que fez a diferença'));
  assert.ok(!initial.includes('Adicionar comentário'));
  assert.ok(!initial.includes('<textarea'));
  for (const helpful of [true, false]) {
    const chosen = render('feedback-form', { ...form, helpful });
    assert.ok(chosen.includes(helpful ? 'As dicas foram úteis' : 'As dicas não foram úteis'));
    assert.ok(!chosen.includes(helpful ? 'As dicas não foram úteis' : 'As dicas foram úteis'));
    assert.ok(chosen.includes('Enviar feedback'));
    assert.ok(chosen.includes('aria-expanded="false"'));
    assert.ok(!chosen.includes('<textarea'));
    const expanded = render('feedback-form', { ...form, helpful, commentExpanded: true });
    assert.ok(expanded.includes('<textarea'));
    assert.ok(expanded.includes('aria-label="Comentário opcional"'));
    assert.ok(expanded.includes('aria-expanded="true"'));
  }
  const selected = render('feedback-form', { ...form, helpful: true, reason: 'GUIDANCE_USEFUL' });
  assert.equal((selected.match(/aria-selected="true"/g) ?? []).length, 2);
});

test('feedback busy locks inputs; success collapses form and announces receipt; errors remain readable', () => {
  const sending = render('feedback-form', { ...form, helpful: false, commentExpanded: true, state: 'sending' });
  assert.ok(sending.includes('aria-busy="true"'));
  assert.ok(sending.includes('aria-disabled="true"'));
  assert.match(sending, /readonly/i);
  assert.ok(sending.includes('Enviando…'));
  const sent = render('feedback-form', { ...form, helpful: true, state: 'sent', confirmation: true });
  assert.ok(sent.includes('Obrigado! Seu feedback'));
  assert.ok(sent.includes('aria-live="polite"'));
  assert.ok(!sent.includes('Enviar feedback'));
  assert.ok(!sent.includes('O que fez a diferença'));
  const error = render('feedback-form', { ...form, helpful: false, state: 'error', invalid: true });
  assert.ok(error.includes('Revise o motivo'));
  assert.ok(error.includes('Não foi possível confirmar'));
});

test('action controls expose labels, selection, expansion and busy state without icon-only meaning', () => {
  const html = render('action-button', { label: 'Consultar minha localização', icon: 'location', loading: true,
    disabled: true, onPress() {} });
  assert.ok(html.includes('aria-label="Consultar minha localização"'));
  assert.ok(html.includes('aria-disabled="true"'));
  assert.ok(html.includes('aria-busy="true"'));
  const details = render('action-button', { label: 'Ocultar detalhes', variant: 'tertiary', expanded: true, onPress() {} });
  assert.ok(details.includes('aria-expanded="true"'));
});

test('actual feedback initial render keeps an accessible optional choice without premature reasons', () => {
  const html = render('feedback-panel', { session: createFeedbackSession(async () => {}) });
  assert.match(html, /Esta informação foi útil/);
  assert.match(html, /role="button"/);
  assert.match(html, /aria-label="Sim"/);
  assert.match(html, /aria-label="Não"/);
  assert.ok(!html.includes('As dicas foram úteis'));
  assert.ok(!html.includes('As dicas não foram úteis'));
});

test('recenter has explicit accessible purpose and exploration is a non-modal notice', () => {
  const controls = load(path.resolve('src/components/map-controls'));
  const button = renderToStaticMarkup(React.createElement(controls.RecenterButton as ComponentType, { onPress() {} } as never));
  assert.ok(button.includes('aria-label="Voltar ao ponto consultado"'));
  assert.ok(button.includes('role="button"'));
  const notice = renderToStaticMarkup(React.createElement(controls.ExplorationNotice as ComponentType, { exploring: true } as never));
  assert.ok(notice.includes('A avaliação continua sendo do ponto marcado'));
  assert.ok(notice.includes('aria-live="polite"'));
  assert.ok(!notice.includes('role="dialog"'));
});
