// Only the WebCrypto surface needed by Supabase PKCE. No custom cipher or hashing.
export function installPkceCrypto(target: Record<string, unknown>, native: {
  random(array: Uint32Array | Uint8Array): Uint32Array | Uint8Array;
  sha256(data: ArrayBuffer | ArrayBufferView): Promise<ArrayBuffer>;
}) {
  let crypto = target.crypto as Record<string, unknown> | undefined;
  if (!crypto) { crypto = {}; Object.defineProperty(target, 'crypto', { value: crypto, configurable: true }); }
  if (typeof crypto.getRandomValues !== 'function') Object.defineProperty(crypto, 'getRandomValues', {
    value: (array: Uint32Array | Uint8Array) => native.random(array), configurable: true,
  });
  if (!crypto.subtle) Object.defineProperty(crypto, 'subtle', { value: {
    async digest(algorithm: string | { name: string }, data: ArrayBuffer | ArrayBufferView) {
      if ((typeof algorithm === 'string' ? algorithm : algorithm.name).toUpperCase() !== 'SHA-256') throw new Error('UNSUPPORTED_DIGEST');
      return native.sha256(data);
    },
  }, configurable: true });
}
export function requirePkceCrypto() {
  if (typeof crypto === 'undefined' || typeof crypto.getRandomValues !== 'function' || typeof crypto.subtle?.digest !== 'function' || typeof TextEncoder === 'undefined') throw new Error('SECURE_AUTH_UNAVAILABLE');
}
