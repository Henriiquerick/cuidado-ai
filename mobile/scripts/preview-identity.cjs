const { readFileSync, writeFileSync, mkdirSync } = require('node:fs');
const path = require('node:path');
const { render, styleSheet } = require('./render-ui.cjs');
const root = path.resolve(__dirname, '..');
const panels = [];
function panel(title, content, width = 390) {
  panels.push(`<section><h2>${title}</h2><div class="phone" style="width:${width}px">${content}</div></section>`);
}
const available = index => ({ index, confidence: 'MEDIUM' });
const unavailable = { index: null, confidence: 'LOW' };
function risk(overall, theft, robbery, details = false) {
  const scopes = [overall, theft, robbery];
  return render('components/risk-panel', { state: { kind: scopes.every(s => s.index === null) ? 'unavailable' : 'success',
    assessment: { status: scopes.some(s => s.index === null) ? 'ASSESSMENT_PARTIAL' : 'ASSESSMENT_AVAILABLE',
    reference: { start: '2026-01-01', end: '2026-08-31' }, overall, theft, robbery } }, details, onToggleDetails() {} });
}
panel('Alta · categoria sem suporte', risk(available(70), available(65), unavailable));
panel('Muito baixa · cuidado continua', risk(available(10), available(10), available(30)));
panel('Moderada · detalhes abertos', risk(available(50), available(30), available(50), true));
panel('Muito alta', risk(available(90), available(90), available(90)));
panel('Baixa', risk(available(30), available(30), available(30)));
panel('Dados insuficientes', risk(unavailable, unavailable, unavailable));
for (const [title, state] of [['Início', { kind: 'idle' }], ['Loading', { kind: 'loading' }],
  ['Sem registros', { kind: 'unavailable', message: 'Ainda não temos dados suficientes para avaliar esta região.' }],
  ['Offline', { kind: 'error', message: 'Não conseguimos consultar os dados agora. Tente novamente em alguns instantes.' }]]) {
  panel(title, render('components/risk-panel', { state, details: false, onToggleDetails() {} }));
}
const form = { helpful: null, reason: null, comment: '', commentExpanded: false, state: 'idle', invalid: false, confirmation: false,
  onChoose() {}, onReason() {}, onComment() {}, onExpandComment() {}, onSend() {} };
for (const [title, props] of [['Feedback inicial', {}], ['Sim · motivos positivos', { helpful: true, reason: 'GUIDANCE_USEFUL' }],
  ['Não · comentário opcional', { helpful: false, reason: 'WANTED_MORE_DETAIL', commentExpanded: true }],
  ['Enviando', { helpful: true, state: 'sending' }], ['Recebido', { helpful: true, state: 'sent', confirmation: true }]]) {
  panel(title, render('components/feedback-form', { ...form, ...props }));
}
panel('Privacidade', render('app/privacy'));
panel('Largura 320 px', risk(available(70), unavailable, available(70)), 320);
const font = readFileSync(require.resolve('@expo-google-fonts/material-symbols/400Regular/MaterialSymbols_400Regular.ttf')).toString('base64');
const html = `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cuidado Aí · Revisão visual 2.8</title><style>${styleSheet()}
@font-face{font-family:ReviewSymbols;src:url(data:font/ttf;base64,${font})}
body{margin:0;padding:32px;background:#dce9ed;color:#153f50;font:16px system-ui}
h1{margin:0 0 12px}h2{font-size:18px}main{display:flex;gap:28px;align-items:flex-start;flex-wrap:wrap}
.phone{box-sizing:border-box;padding:20px;background:#f3f8f8;border-radius:30px;border:1px solid #bdcfd6}
.intro{max-width:800px;margin-bottom:24px;line-height:1.6}button{cursor:default}
</style><h1>Cuidado Aí · Identidade visual 2.8</h1><p class="intro">Revisão estática dos componentes reais via React Native Web.
Dados artificiais, sem API, localização ou credenciais. Os controles não enviam nada.
O mapa nativo e o comportamento do Android não são simulados nesta galeria.</p><main>${panels.join('')}</main></html>`;
const out = path.join(root, 'build/visual-review');
mkdirSync(out, { recursive: true });
writeFileSync(path.join(out, 'index.html'), html);
console.log('Synthetic visual review generated: mobile/build/visual-review/index.html');
