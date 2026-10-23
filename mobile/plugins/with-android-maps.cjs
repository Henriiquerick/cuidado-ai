const { withAndroidManifest } = require('expo/config-plugins');
const withMaps = require('react-native-maps/app.plugin').default;

// Keep the credential out of app.json/plugin options, Expo public config and JS.
// The native SDK necessarily embeds it in the APK; Google restrictions are required.
module.exports = function withAndroidMaps(config) {
  const key = process.env.GOOGLE_MAPS_ANDROID_API_KEY?.trim();
  const result = withMaps(config, key ? { androidGoogleMapsApiKey: key } : {});
  // Resolve public config/Metro without a key. Fail only when generating Android.
  return withAndroidManifest(result, nativeConfig => {
    if (!key) {
      throw new Error('GOOGLE_MAPS_ANDROID_API_KEY is required for the Android build. Configure it outside Git.');
    }
    return nativeConfig;
  });
};
