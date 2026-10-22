export const DISCLAIMER = 'Índices representam concentração histórica relativa. Não representam probabilidade de crime ou chance de vitimização.';

export const STATUSES = ['ASSESSMENT_AVAILABLE', 'ASSESSMENT_PARTIAL', 'CELL_NOT_OBSERVED',
  'NO_ACTIVE_SNAPSHOT', 'INVALID_LOCATION'] as const;
export type AssessmentStatus = typeof STATUSES[number];
export type Scope = { index: number; confidence: 'MEDIUM' } | { index: null; confidence: 'LOW' };
export type Assessment = {
  contract_version: '1.0.0';
  status: AssessmentStatus;
  reference: { start: string | null; end: string | null };
  overall: Scope | null;
  theft: Scope | null;
  robbery: Scope | null;
  disclaimer: typeof DISCLAIMER;
};

function object(value: unknown, keys: string[]): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid contract');
  const record = value as Record<string, unknown>;
  if (Object.keys(record).length !== keys.length || keys.some(key => !Object.hasOwn(record, key))) {
    throw new Error('Invalid contract');
  }
  return record;
}

function scope(value: unknown): Scope | null {
  if (value === null) return null;
  const record = object(value, ['index', 'confidence']);
  if (record.confidence === 'LOW' && record.index === null) return { index: null, confidence: 'LOW' };
  if (record.confidence === 'MEDIUM' && typeof record.index === 'number' &&
      Number.isFinite(record.index) && record.index >= 0 && record.index <= 100) {
    return { index: record.index, confidence: 'MEDIUM' };
  }
  throw new Error('Invalid contract');
}

function date(value: unknown): string | null {
  if (value === null) return null;
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) throw new Error('Invalid contract');
  const parsed = new Date(value + 'T00:00:00Z');
  if (!Number.isFinite(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== value) throw new Error('Invalid contract');
  return value;
}

export function parseAssessment(value: unknown): Assessment {
  const record = object(value, ['contract_version', 'status', 'reference', 'overall', 'theft', 'robbery', 'disclaimer']);
  if (record.contract_version !== '1.0.0' || record.disclaimer !== DISCLAIMER ||
      !STATUSES.includes(record.status as AssessmentStatus)) throw new Error('Invalid contract');
  const reference = object(record.reference, ['start', 'end']);
  const result: Assessment = {
    contract_version: '1.0.0', status: record.status as AssessmentStatus,
    reference: { start: date(reference.start), end: date(reference.end) },
    overall: scope(record.overall), theft: scope(record.theft), robbery: scope(record.robbery), disclaimer: DISCLAIMER,
  };
  const scopes = [result.overall, result.theft, result.robbery];
  const observed = result.status === 'ASSESSMENT_AVAILABLE' || result.status === 'ASSESSMENT_PARTIAL';
  const dated = observed || result.status === 'CELL_NOT_OBSERVED';
  if (dated ? (!result.reference.start || !result.reference.end || result.reference.start > result.reference.end)
    : (result.reference.start !== null || result.reference.end !== null)) throw new Error('Invalid contract');
  if (observed ? scopes.some(s => s === null) : scopes.some(s => s !== null)) throw new Error('Invalid contract');
  if (result.status === 'ASSESSMENT_AVAILABLE' && scopes.some(s => s?.index === null)) throw new Error('Invalid contract');
  if (result.status === 'ASSESSMENT_PARTIAL' && scopes.every(s => s?.index !== null)) throw new Error('Invalid contract');
  return result;
}
