import { RiskClientError } from './client.ts';
import type { Coordinates } from './client.ts';

export type ForegroundLocation = {
  hasPermission?: () => Promise<boolean>;
  requestPermission: () => Promise<boolean>;
  currentPosition: () => Promise<Coordinates>;
};

// Called only by an explicit foreground button action; no subscription or cache.
export async function locateDevice(provider: ForegroundLocation, signal?: AbortSignal): Promise<Coordinates> {
  try {
    if (signal?.aborted) throw new RiskClientError('LOCATION_UNAVAILABLE');
    const alreadyGranted = provider.hasPermission ? await provider.hasPermission() : false;
    if (signal?.aborted) throw new RiskClientError('LOCATION_UNAVAILABLE');
    if (!alreadyGranted && !await provider.requestPermission()) throw new RiskClientError('LOCATION_PERMISSION');
    if (signal?.aborted) throw new RiskClientError('LOCATION_UNAVAILABLE');
    return await provider.currentPosition();
  } catch (error) {
    throw error instanceof RiskClientError ? error : new RiskClientError('LOCATION_UNAVAILABLE');
  }
}
