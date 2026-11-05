import * as Crypto from 'expo-crypto';
import { Platform } from 'react-native';
import { installPkceCrypto } from './pkce-crypto';
if (Platform.OS !== 'web') installPkceCrypto(globalThis as unknown as Record<string, unknown>, {
  random: array => Crypto.getRandomValues(array),
  sha256: data => Crypto.digest(Crypto.CryptoDigestAlgorithm.SHA256, data as BufferSource),
});
