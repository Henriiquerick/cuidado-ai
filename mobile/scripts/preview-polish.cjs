// Offline synthetic fixtures only. No providers, env files, network or native services.
const { readFileSync, writeFileSync, mkdirSync } = require('node:fs');
const path = require('node:path');
const { render, renderNamed, setFixtures, styleSheet } = require('./render-ui.cjs');
const out = path.resolve(__dirname, '../build/ux-polish');
mkdirSync(out, { recursive: true });
const pages = [];
const noop = () => {};
const known = index => ({ index, confidence: 'MEDIUM' });
const missing = { index: null, confidence: 'LOW' };
function risk(overall, theft = overall, robbery = overall) {
  return render('components/risk-panel', { state: { kind: 'success', assessment: {
    status: [overall, theft, robbery].some(s => s.index === null) ? 'ASSESSMENT_PARTIAL' : 'ASSESSMENT_AVAILABLE',
    reference: { start: '2026-01-01', end: '2026-08-31' }, overall, theft, robbery,
  } }, details: false, onToggleDetails: noop });
}
function add(name, html) { pages.push({ name, html }); }
for (const [name, index] of [['Muito baixa', 10], ['Baixa', 30], ['Moderada', 50], ['Alta', 70], ['Muito alta', 90]]) add(name, risk(known(index)));
add('Parcial', risk(known(70), missing, known(70)));
add('Sem suporte', risk(missing));
for (const [name, state] of [['Início', { kind: 'idle' }], ['Loading', { kind: 'loading' }],
  ['Offline', { kind: 'error', message: 'Não conseguimos consultar os dados agora. Tente novamente em alguns instantes.' }],
  ['Erro', { kind: 'error', message: 'A resposta recebida não pôde ser validada. Tente novamente mais tarde.' }]]) {
  add(name, render('components/risk-panel', { state, details: false, onToggleDetails: noop }));
}
const scope = { band: 'HIGH', available: true, confidence: 'MEDIUM' };
add('Guidance expandido', renderNamed('components/guidance-panel', 'GuidanceContent', { input: { overall: scope, theft: scope, robbery: scope }, expanded: true, onToggle: noop }));
const feedback = { helpful: null, reason: null, comment: '', commentExpanded: false, state: 'idle', invalid: false, confirmation: false,
  onChoose: noop, onReason: noop, onComment: noop, onExpandComment: noop, onSend: noop };
for (const [name, props] of [['Feedback inicial', {}], ['Feedback Sim', { helpful: true, reason: 'GUIDANCE_USEFUL' }],
  ['Feedback Não', { helpful: false, reason: 'WANTED_MORE_DETAIL', commentExpanded: true }],
  ['Feedback enviado', { helpful: true, state: 'sent', confirmation: true }]]) add(name, render('components/feedback-form', { ...feedback, ...props }));
const account = { configured: true, controller: {}, state: { stage: 'ready', busy: false, message: '', user: { email: 'participante@example.test' }, profile: { age_range: '25-34', cep_prefix: null } } };
const monitoring = { active: false, busy: false, message: '', permissions: { foreground: true, background: false, notifications: false, services: true },
  preferences: { notifications_enabled: false, high_enabled: true, very_high_enabled: true } };
for (const active of [false, true]) {
  setFixtures({ account, monitoring: { ...monitoring, active, permissions: { ...monitoring.permissions, background: active, notifications: active }, preferences: { ...monitoring.preferences, notifications_enabled: active } } });
  add(`Alerts ${active ? 'ON' : 'OFF'}`, render('app/alerts'));
}
setFixtures({ account, monitoring });
add('Conta', render('app/account'));
setFixtures({ account: { ...account, state: { ...account.state, stage: 'profile' } }, monitoring });
add('Perfil', render('app/account'));
add('Privacidade', render('app/privacy'));
const font = readFileSync(require.resolve('@expo-google-fonts/material-symbols/400Regular/MaterialSymbols_400Regular.ttf')).toString('base64');
function document(content, width, scale = 1) {
  const css = styleSheet().replace(/(font-size|line-height):([\d.]+)px/g, (_, key, n) => `${key}:${Number(n) * scale}px`);
  return `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; font-src data:; img-src data:"><title>Revisão local 2.9.3A</title><style>${css}
  @font-face{font-family:ReviewSymbols;src:url(data:font/ttf;base64,${font})}
  body{margin:0;background:#f3f8f8;color:#153f50;font:16px system-ui}main{box-sizing:border-box;width:${width}px;max-width:100%;padding:20px;margin:auto}h2{font-size:20px}section{margin-bottom:32px;border-bottom:1px solid #bdcfd6;padding-bottom:24px}</style><main>${content}</main></html>`;
}
const gallery = pages.map(p => `<section><h2>${p.name}</h2>${p.html}</section>`).join('');
pages.forEach((page, index) => writeFileSync(path.join(out, `state-${index}.html`), document(`<h2>${page.name}</h2>${page.html}`, 393)));
for (const width of [320, 393, 600]) writeFileSync(path.join(out, `gallery-${width}.html`), document(gallery, width));
writeFileSync(path.join(out, 'gallery-320-large.html'), document(gallery, 320, 1.4));
writeFileSync(path.join(out, 'home-393.html'), document(risk(known(70)), 393));
writeFileSync(path.join(out, 'home-600.html'), document(risk(known(70)), 600));
writeFileSync(path.join(out, 'home-320-large.html'), document(risk(known(70)), 320, 1.4));
writeFileSync(path.join(out, 'index.html'), document(`<h1>Revisão local 2.9.3A</h1><p>Dados artificiais. Controles estáticos, sem rede. Ampliação de fonte 1,4× via CSS aproxima o layout; não substitui Android/TalkBack.</p>${['gallery-320','gallery-393','gallery-600','gallery-320-large','home-393','home-320-large'].map(file => `<p><a href="${file}.html">${file}</a></p>`).join('')}`, 600));
console.log(`Generated ${pages.length} synthetic states at mobile/build/ux-polish/`);
