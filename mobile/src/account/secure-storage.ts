// Chunking keeps each Keychain item small; commit pointer is written last.
export interface SecretStorage { getItem(key: string): Promise<string | null>; setItem(key: string, value: string): Promise<void>; removeItem(key: string): Promise<void> }
export function chunkedStorage(storage: SecretStorage) {
  let queue: Promise<unknown> = Promise.resolve();
  const serial = <T>(action: () => Promise<T>): Promise<T> => { const task = queue.then(action); queue = task.catch(() => undefined); return task; };
  const metadata = async (key: string) => {
    const raw = await storage.getItem(key);
    if (!raw) return null;
    const value = JSON.parse(raw) as { generation: string; count: number };
    if (!/^[a-z0-9-]+$/.test(value.generation) || !Number.isInteger(value.count) || value.count < 1 || value.count > 100) throw new Error('SESSION_STORAGE_INVALID');
    return value;
  };
  const erase = async (key: string, old: Awaited<ReturnType<typeof metadata>>) => {
    if (old) for (let i = 0; i < old.count; i++) await storage.removeItem(`${key}.${old.generation}.${i}`);
  };
  return {
    getItem: (key: string) => serial(async () => {
      const value = await metadata(key); if (!value) return null;
      const chunks: string[] = [];
      for (let i = 0; i < value.count; i++) {
        const chunk = await storage.getItem(`${key}.${value.generation}.${i}`);
        if (chunk === null) throw new Error('SESSION_STORAGE_INCOMPLETE'); chunks.push(chunk);
      }
      return chunks.join('');
    }),
    setItem: (key: string, value: string) => serial(async () => {
      if (value.length > 40000) throw new Error('SESSION_STORAGE_LIMIT');
      const old = await metadata(key);
      const generation = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`; // Non-secret storage namespace only.
      const characters = Array.from(value);
      const count = Math.max(1, Math.ceil(characters.length / 400));
      try {
        for (let i = 0; i < count; i++) await storage.setItem(`${key}.${generation}.${i}`, characters.slice(i * 400, (i + 1) * 400).join(''));
        await storage.setItem(key, JSON.stringify({ generation, count }));
      } catch (error) { await erase(key, { generation, count }); throw error; }
      await erase(key, old);
    }),
    removeItem: (key: string) => serial(async () => { const old = await metadata(key); await storage.removeItem(key); await erase(key, old); }),
  };
}
