import { classifyIndex } from '../experience/presentation-policy-v0.1.ts';
import type { Assessment, Scope } from '../risk/contract.ts';
export const ALERT_POLICY = Object.freeze({ version: '1.0.0', distanceMeters: 300, queryIntervalMs: 60000,
  cooldownMs: 30 * 60 * 1000, maxAccuracyMeters: 150, maxPositionAgeMs: 120000, requestTimeoutMs: 15000 });
export type AlertBand = 'HIGH' | 'VERY_HIGH';
export type AlertCategory = 'overall' | 'theft' | 'robbery' | 'both';
export type LastAlert = { band: AlertBand; category: AlertCategory; timestamp: number; version: string };
export type AlertPreferences = { monitoring_enabled: boolean; notifications_enabled: boolean; high_enabled: boolean; very_high_enabled: boolean };
export const DEFAULT_PREFERENCES: AlertPreferences = { monitoring_enabled: false, notifications_enabled: false, high_enabled: true, very_high_enabled: true };
export type AlertCandidate = { band: AlertBand; category: AlertCategory; title: string; body: string };
function elevated(scope: Scope | null): AlertBand | null {
  if (!scope || scope.confidence !== 'MEDIUM' || scope.index === null) return null;
  const band = classifyIndex(scope.index)?.code;
  return band === 'HIGH' || band === 'VERY_HIGH' ? band : null;
}
export function alertCandidate(assessment: Assessment, preferences: AlertPreferences): AlertCandidate | null {
  if (!preferences.monitoring_enabled || !preferences.notifications_enabled || !['ASSESSMENT_AVAILABLE', 'ASSESSMENT_PARTIAL'].includes(assessment.status)) return null;
  const enabled = (band: AlertBand | null) => band && (band === 'HIGH' ? preferences.high_enabled : preferences.very_high_enabled) ? band : null;
  const theft = enabled(elevated(assessment.theft)), robbery = enabled(elevated(assessment.robbery)), overall = enabled(elevated(assessment.overall));
  const category: AlertCategory = theft && robbery ? 'both' : theft ? 'theft' : robbery ? 'robbery' : 'overall';
  const bands = category === 'overall' ? [overall] : [theft, robbery];
  if (!bands.some(Boolean)) return null;
  const band = bands.includes('VERY_HIGH') ? 'VERY_HIGH' : 'HIGH';
  const copy = {
    overall: ['Atenção ao seu entorno', 'Esta área apresenta concentração histórica alta de ocorrências. Veja as orientações do Cuidado Aí.'],
    theft: ['Cuide dos seus pertences', 'Há concentração histórica elevada de furtos nesta área. Considere manter o celular menos exposto enquanto se desloca.'],
    robbery: ['Redobre a atenção', 'Há concentração histórica elevada de roubos nesta área. Quando possível, prefira locais movimentados e bem iluminados.'],
    both: ['Atenção ao seu entorno', 'Há concentração histórica elevada de furtos e roubos nesta área. Mantenha seus pertences próximos e, quando possível, prefira locais movimentados.'],
  } as const;
  return { band, category, title: copy[category][0], body: copy[category][1] };
}
export function shouldNotify(candidate: AlertCandidate | null, last: LastAlert | null, now: number) {
  if (!candidate) return false;
  if (!last || last.version !== ALERT_POLICY.version) return true;
  if (now < last.timestamp) return false;
  // Category changes alone do not bypass cooldown; all scopes are relative references.
  return now - last.timestamp >= ALERT_POLICY.cooldownMs || (candidate.band === 'VERY_HIGH' && last.band === 'HIGH' && candidate.category === last.category);
}
export function parseLastAlert(raw: string | null): LastAlert | null {
  try { const item = JSON.parse(raw ?? 'null');
    if (!item || !['HIGH','VERY_HIGH'].includes(item.band) || !['overall','theft','robbery','both'].includes(item.category) || !Number.isFinite(item.timestamp) || item.timestamp < 0 || item.version !== ALERT_POLICY.version) return null;
    return { band: item.band, category: item.category, timestamp: item.timestamp, version: item.version };
  } catch { return null; }
}
