import type { Scope } from './contract.ts';

export function indexLabel(scope: Scope | null): string {
  return scope?.index === null || scope === null ? 'Dados insuficientes nesta categoria'
    : scope.index.toLocaleString('pt-BR', { maximumFractionDigits: 1 });
}

export function dateLabel(value: string): string {
  const [year, month, day] = value.split('-');
  return `${day}/${month}/${year}`;
}
