export const AGE_RANGES = ['18-24', '25-34', '35-44', '45-54', '55-64', '65+'] as const;
export type AgeRange = typeof AGE_RANGES[number];
export type Profile = { age_range: AgeRange; cep_prefix: string | null };
export type AccountUser = { id: string; email: string; verified: boolean };
export const AUTH_REDIRECT = 'cuidadoai://auth/callback';

export function profileInput(age: string, postal: string): Profile {
  if (!(AGE_RANGES as readonly string[]).includes(age)) throw new Error('AGE_RANGE_REQUIRED');
  const value = postal.trim();
  if (value && !/^(\d{3}|\d{5}-?\d{3})$/.test(value)) throw new Error('INVALID_CEP');
  return { age_range: age as AgeRange, cep_prefix: value ? value.replace('-', '').slice(0, 3) : null };
}
export function emailInput(email: string) {
  const value = email.trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value) || value.length > 254) throw new Error('INVALID_EMAIL');
  return value;
}
export function passwordInput(password: string) {
  if (password.length < 12 || password.length > 128) throw new Error('INVALID_PASSWORD');
  return password;
}
export function callbackCode(raw: string): string | null {
  try {
    if (raw.length > 2048) return null;
    const url = new URL(raw);
    if (`${url.protocol}//${url.host}${url.pathname}` !== AUTH_REDIRECT || url.hash || url.username || url.password) return null;
    const flows = url.searchParams.getAll('sb_flow_id');
    if (flows.length > 1 || (flows.length === 1 && !/^[A-Za-z0-9_-]{8,64}$/.test(flows[0]))) return null;
    const codes = url.searchParams.getAll('code');
    return codes.length === 1 && /^[A-Za-z0-9_-]{10,256}$/.test(codes[0]) ? codes[0] : null;
  } catch { return null; }
}
export function callbackFlowId(raw: string): string | undefined {
  return callbackCode(raw) ? new URL(raw).searchParams.get('sb_flow_id') ?? undefined : undefined;
}
export function accountError(error: unknown): string {
  const code = error && typeof error === 'object' && 'code' in error ? String(error.code) : error instanceof Error ? error.message : '';
  const messages: Record<string, string> = {
    INVALID_EMAIL: 'Confira o email informado.', INVALID_PASSWORD: 'Use uma senha entre 12 e 128 caracteres.',
    invalid_credentials: 'Email ou senha não conferem.', email_not_confirmed: 'Confirme seu email antes de entrar.',
    user_already_exists: 'Se você já tem conta, entre ou recupere sua senha.',
    over_email_send_rate_limit: 'Aguarde alguns minutos antes de solicitar outro email.',
    EMAIL_COOLDOWN: 'Aguarde pelo menos 60 segundos antes de solicitar outro email.',
    AGE_RANGE_REQUIRED: 'O Alpha é somente para adultos. Selecione sua faixa etária.', INVALID_CEP: 'Informe três dígitos regionais ou um CEP completo válido.',
    CALLBACK_INVALID: 'Este link não pôde ser usado. Solicite outro no mesmo aparelho.',
  };
  return messages[code] ?? 'Não foi possível concluir. Verifique sua conexão e tente novamente.';
}
