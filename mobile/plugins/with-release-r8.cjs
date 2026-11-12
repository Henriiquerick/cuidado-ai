const { withGradleProperties } = require('expo/config-plugins');

module.exports = function withReleaseR8(config) {
  return withGradleProperties(config, result => {
    const key = 'android.enableMinifyInReleaseBuilds';
    result.modResults = result.modResults.filter(item => item.key !== key);
    result.modResults.push({ type: 'property', key, value: 'true' });
    return result;
  });
};
