const { load } = require('@expo/env');
const { getConfig } = require('expo/config');
const { isIP } = require('node:net');

load(process.cwd(), { silent: true });
const { exp } = getConfig(process.cwd(), { skipPlugins: true });
const sdk = require('expo/package.json').version;
const key = process.env.GOOGLE_MAPS_ANDROID_API_KEY?.trim();
const errors = [];
if (process.env.EAS_BUILD_PROFILE === 'preview' || process.env.EXPO_PUBLIC_APP_ENV === 'preview') {
  if (process.env.EXPO_PUBLIC_APP_ENV !== 'preview') errors.push('Preview requires EXPO_PUBLIC_APP_ENV=preview for JSON location requests.');
  try {
    const url = new URL(process.env.EXPO_PUBLIC_RISK_API_URL);
    if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash || url.pathname !== '/') throw new Error();
    // Preview uses a named HTTPS endpoint. Reject IP literals entirely rather
    // than guessing whether an unusual numeric form resolves to a private IP.
    const hostname = url.hostname.replace(/^\[|\]$/g, '').replace(/\.$/, '').toLowerCase();
    if (isIP(hostname) || !hostname.includes('.') || /\.(localhost|local|internal|lan)$/.test(hostname)) throw new Error();
  } catch { errors.push('Preview requires the configured HTTPS Alpha API URL.'); }
}
if (!sdk.startsWith('58.')) errors.push('This Android build requires Expo SDK 58.');
if (!exp.android?.package) errors.push('android.package must be configured.');
if (!key) errors.push('GOOGLE_MAPS_ANDROID_API_KEY is missing; configure the restricted native key outside Git.');
if (!require('../eas.json').build.development.developmentClient) errors.push('The development client profile is required.');
if (errors.length) {
  for (const error of errors) console.error(error);
  process.exitCode = 1;
} else {
  console.log(`Android build configuration ready: ${exp.android.package}; Expo ${sdk}; Maps key present (value omitted).`);
  console.log('Google Cloud SDK enablement, billing and package/SHA-1/API restrictions must be verified separately.');
}
