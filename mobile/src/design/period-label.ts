const MONTHS = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez'] as const;
// Display only; exact dates remain available below the category cards.
export function periodLabel(start: string, end: string): string {
  const [startYear, startMonth] = start.split('-');
  const [endYear, endMonth] = end.split('-');
  const first = MONTHS[Number(startMonth) - 1], last = MONTHS[Number(endMonth) - 1];
  if (startYear !== endYear) return `${first}/${startYear} – ${last}/${endYear}`;
  return startMonth === endMonth ? `${first}/${startYear}` : `${first}–${last}/${endYear}`;
}
