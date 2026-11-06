// Local synthetic component review and tests; never imports .env or calls the API.
const { readFileSync, existsSync } = require('node:fs');
const path = require('node:path');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const native = require('react-native-web');
const ts = require('typescript');
const cache = new Map();
let fixtures = {};
const symbols = JSON.parse(readFileSync(path.join(path.dirname(require.resolve('expo-symbols')), 'android/symbols.json'), 'utf8'));
function load(filename) {
  const file = [filename, `${filename}.tsx`, `${filename}.ts`].find(candidate => existsSync(candidate));
  if (!file) throw new Error('Missing review module');
  if (cache.has(file)) return cache.get(file).exports;
  const module = { exports: {} };
  cache.set(file, module);
  const code = ts.transpileModule(readFileSync(file, 'utf8'), { compilerOptions: {
    jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true,
  } }).outputText;
  const localRequire = id => {
    if (id === '@/account/provider') return { useAccount: () => fixtures.account };
    if (id === '@/alerts/provider') return { useMonitoring: () => fixtures.monitoring };
    if (id === '@/experience/session-provider') return { useExperience: () => ({ state: { current: null } }) };
    if (/supabase|expo-location|expo-notifications/.test(id)) throw new Error('Runtime service forbidden in static review');
    if (id === 'react-native') return native;
    if (id === 'expo-constants') return { expoConfig: { version: '1.0.0' } };
    if (id === 'expo-symbols') return { SymbolView: ({ name, size, tintColor }) => React.createElement('span',
      { 'aria-hidden': true, style: { fontFamily: 'ReviewSymbols', fontSize: size, lineHeight: `${size}px`, width: size, height: size, color: tintColor } },
      String.fromCharCode(symbols[name.web])) };
    if (id === 'expo-router') return { Link: ({ href, children, ...props }) => React.createElement(native.Text,
      { ...props, href, accessibilityRole: 'link' }, children) };
    if (id === 'react-native-safe-area-context') return { SafeAreaView: native.View };
    if (id.startsWith('@/')) return load(path.resolve(__dirname, '../src', id.slice(2)));
    if (id.startsWith('.')) return load(path.resolve(path.dirname(file), id));
    return require(id);
  };
  new Function('module', 'exports', 'require', code)(module, module.exports, localRequire);
  return module.exports;
}
function render(name, props = {}) {
  return renderToStaticMarkup(React.createElement(load(path.resolve(__dirname, '../src', name)).default, props));
}
function renderNamed(name, exported, props = {}) {
  return renderToStaticMarkup(React.createElement(load(path.resolve(__dirname, '../src', name))[exported], props));
}
module.exports = { render, renderNamed, setFixtures: value => { fixtures = value; },
  styleSheet: () => native.StyleSheet.getSheet().textContent };
