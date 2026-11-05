import { validCoordinates } from '../risk/client.ts';
import type { Coordinates } from '../risk/client.ts';
import type { Assessment } from '../risk/contract.ts';
import { ALERT_POLICY, alertCandidate, shouldNotify } from './policy.ts';
import type { AlertCandidate, AlertPreferences, LastAlert } from './policy.ts';
export type Observation = Coordinates & { accuracy: number; timestamp: number };
export interface MonitorPort {
  enabled(): Promise<boolean>;
  preferences(): Promise<AlertPreferences>;
  lastAlert(): Promise<LastAlert | null>;
  saveAlert(value: LastAlert): Promise<void>;
  assess(point: Coordinates, signal: AbortSignal): Promise<Assessment>;
  notify(value: AlertCandidate): Promise<void>;
}
export function distanceMeters(a: Coordinates, b: Coordinates): number {
  const radians = Math.PI / 180;
  const dlat = (b.latitude - a.latitude) * radians, dlon = (b.longitude - a.longitude) * radians;
  const h = Math.sin(dlat / 2) ** 2 + Math.cos(a.latitude * radians) * Math.cos(b.latitude * radians) * Math.sin(dlon / 2) ** 2;
  return 6371000 * 2 * Math.asin(Math.sqrt(Math.min(1, h)));
}
export function createMonitor(port: MonitorPort, now: () => number = Date.now) {
  // A cold JS process waits one minute. No persisted query time/location is needed.
  let lastQueryAt = now(), previous: Coordinates | null = null;
  let request: AbortController | null = null, generation = 0;
  return {
    stop() { generation++; request?.abort(); previous = null; },
    async observe(point: Observation): Promise<string> {
      const time = now();
      if (request || !validCoordinates(point) || !Number.isFinite(point.timestamp) || point.timestamp > time + 5000 || time - point.timestamp > ALERT_POLICY.maxPositionAgeMs ||
          !Number.isFinite(point.accuracy) || point.accuracy < 0 || point.accuracy > ALERT_POLICY.maxAccuracyMeters) return 'IGNORED';
      if (time - lastQueryAt < ALERT_POLICY.queryIntervalMs) return 'THROTTLED';
      if (previous && distanceMeters(previous, point) < ALERT_POLICY.distanceMeters) return 'DISTANCE';
      const controller = new AbortController(), version = generation; request = controller;
      const current = () => version === generation && !controller.signal.aborted;
      try {
        if (!await port.enabled() || !current()) return 'DISABLED';
        const preferences = await port.preferences();
        if (!preferences.monitoring_enabled || !preferences.notifications_enabled || !current()) return 'DISABLED';
        lastQueryAt = now(); previous = { latitude: point.latitude, longitude: point.longitude };
        const assessment = await port.assess(previous, controller.signal);
        if (!current() || !await port.enabled()) return 'DISABLED';
        const candidate = alertCandidate(assessment, await port.preferences());
        if (!shouldNotify(candidate, await port.lastAlert(), now()) || !candidate) return 'SILENT';
        if (!current() || !await port.enabled()) return 'DISABLED';
        // Reserve cooldown before delivery: an OS/storage failure must not cause a notification burst.
        await port.saveAlert({ band: candidate.band, category: candidate.category, timestamp: now(), version: ALERT_POLICY.version });
        if (!current()) return 'DISABLED';
        await port.notify(candidate);
        return 'NOTIFIED';
      } catch { return 'UNAVAILABLE'; } // Never leak position, URL, account or provider error.
      finally { if (request === controller) request = null; }
    },
  };
}
