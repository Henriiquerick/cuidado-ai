import type { Scope } from '../risk/contract.ts';

// UX policy only. Evidence: cellphones_2026_presentation_policy.md.
// Never refit these thresholds on-device or use them to modify published indices.
export const PRESENTATION_POLICY = Object.freeze({
  version: '0.1.0',
  state: 'PROVISIONAL',
  thresholds: Object.freeze([20, 40, 60, 80]),
});

export const BANDS = [
  { code: 'VERY_LOW', label: 'Muito baixa concentração histórica', shortLabel: 'Muito baixa', symbol: '○', color: '#36566C', background: '#ECF2F6' },
  { code: 'LOW', label: 'Baixa concentração histórica', shortLabel: 'Baixa', symbol: '◔', color: '#315966', background: '#E9F2F3' },
  { code: 'MODERATE', label: 'Concentração histórica moderada', shortLabel: 'Moderada', symbol: '◑', color: '#735016', background: '#FBF1DB' },
  { code: 'HIGH', label: 'Alta concentração histórica', shortLabel: 'Alta', symbol: '▲', color: '#8C401F', background: '#FCEDE3' },
  { code: 'VERY_HIGH', label: 'Muito alta concentração histórica', shortLabel: 'Muito alta', symbol: '◆', color: '#78374B', background: '#F6EAF0' },
] as const;
export type Band = typeof BANDS[number];
export const INSUFFICIENT = {
  label: 'Dados insuficientes', symbol: '—', color: '#52616B', background: '#EEF1F2',
  description: 'Não há registros históricos suficientes ou regulares para apresentar esta categoria com confiança.',
} as const;
export const SUPPORTED_COPY = 'Há informações históricas suficientes para esta leitura.';
export const HISTORICAL_NOTICE = 'Concentração histórica relativa. Não estima se uma pessoa será vítima de crime.';
export const COMPARISON_NOTICE = 'Cada categoria usa sua própria referência. As faixas não devem ser comparadas entre furto e roubo.';

export function classifyIndex(index: number | null): Band | null {
  if (index === null) return null;
  if (typeof index !== 'number' || !Number.isFinite(index) || index < 0 || index > 100) {
    throw new Error('Invalid historical index');
  }
  const band = PRESENTATION_POLICY.thresholds.filter(cut => index >= cut).length;
  return BANDS[band];
}

export function presentScope(scope: Scope | null) {
  if (scope === null || scope.confidence === 'LOW') {
    return { available: false as const, band: null, ...INSUFFICIENT };
  }
  const band = classifyIndex(scope.index)!;
  const descriptions = [
    'A concentração registrada está na faixa relativa mais baixa das áreas com dados suficientes.',
    'A concentração registrada está em uma faixa relativa baixa das áreas com dados suficientes.',
    'A concentração registrada está na faixa relativa intermediária das áreas com dados suficientes.',
    'A concentração registrada está em uma faixa relativa alta das áreas com dados suficientes.',
    'A concentração registrada está na faixa relativa mais alta das áreas com dados suficientes.',
  ];
  return { available: true as const, band, label: band.label, symbol: band.symbol, color: band.color,
    background: band.background, description: descriptions[BANDS.indexOf(band)] };
}
