import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { queryCopy } from '../src/design/query-copy.ts';
import { selectGuidance } from '../src/experience/guidance-v1.ts';
const require = createRequire(import.meta.url);
const { render, renderNamed, styleSheet } = require('../scripts/render-ui.cjs');
const scope = { band: 'HIGH' as const, available: true, confidence: 'MEDIUM' as const };
const input = { overall: scope, theft: scope, robbery: scope };
const toggle = () => {};

test('disclosure starts collapsed and controlled expansion exposes content and state', () => {
  const props = { title: 'Entenda esta avaliação', children: 'Conteúdo completo', onToggle: toggle };
  const closed = render('components/disclosure', props);
  assert.match(closed, /aria-expanded="false"/);
  assert.ok(!closed.includes('Conteúdo completo'));
  const open = renderNamed('components/disclosure', 'DisclosureView', { ...props, expanded: true });
  assert.match(open, /aria-expanded="true"/);
  assert.ok(open.includes('Conteúdo completo'));
});

test('quick guidance shows two actions; expansion preserves every full recommendation', () => {
  const selected = selectGuidance(input);
  assert.equal(selected.recommendations.length, 3);
  const closed = render('components/guidance-panel', { input });
  assert.ok(closed.includes(selected.recommendations[0].title));
  assert.ok(closed.includes(selected.recommendations[1].title));
  assert.ok(!closed.includes(selected.recommendations[2].title));
  for (const item of selected.recommendations) assert.ok(!closed.includes(item.text));
  const open = renderNamed('components/guidance-panel', 'GuidanceContent', { input, expanded: true, onToggle: toggle });
  for (const item of selected.recommendations) assert.ok(open.includes(item.text));
  assert.ok(open.includes(selected.notice));
  assert.ok(!closed.includes(`aria-label="${selected.recommendations[0].title}.`));
});

test('privacy summary and full text are separately accessible', () => {
  const section = { title: 'Privacidade', summary: 'Resumo breve', paragraphs: ['Texto completo preservado'], icon: 'privacy' };
  const closed = render('components/privacy-card', { section });
  assert.ok(closed.includes(section.summary));
  assert.ok(!closed.includes(section.paragraphs[0]));
  const open = renderNamed('components/privacy-card', 'PrivacyCardView', { section, expanded: true, onToggle: toggle });
  assert.ok(open.includes(section.paragraphs[0]));
});

test('query copy gives actionable connection and permission instructions without changing unknown messages', () => {
  assert.match(queryCopy('Não conseguimos consultar os dados agora. Tente novamente em alguns instantes.'), /Confira sua conexão/);
  const permission = queryCopy('Permissão de localização não concedida. Você pode usar o ponto de desenvolvimento.');
  assert.match(permission, /configurações do aparelho/);
  assert.ok(!permission.includes('desenvolvimento'));
  assert.equal(queryCopy('Mensagem já adequada'), 'Mensagem já adequada');
});

test('loading is busy once; controls have room to wrap and font scaling stays enabled', () => {
  const loading = render('components/risk-panel', { state: { kind: 'loading' }, details: false, onToggleDetails: toggle });
  assert.equal((loading.match(/aria-busy="true"/g) ?? []).length, 1);
  render('components/action-button', { label: 'Ação com texto longo', onPress: toggle });
  assert.match(styleSheet(), /min-height:50px/);
  for (const file of ['risk-panel', 'guidance-panel', 'privacy-card', 'action-button', 'account-ui']) {
    const code = readFileSync(`src/components/${file}.tsx`, 'utf8');
    assert.ok(!code.includes('allowFontScaling={false}'));
    assert.ok(!code.includes('numberOfLines='));
  }
});
