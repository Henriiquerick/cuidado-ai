import { accountError, callbackCode, callbackFlowId, emailInput, passwordInput, profileInput } from './domain.ts';
import type { AccountUser, Profile } from './domain.ts';
export interface AccountPort {
  restore(): Promise<AccountUser | null>;
  signup(email: string, password: string): Promise<void>;
  login(email: string, password: string): Promise<AccountUser>;
  resend(email: string): Promise<void>;
  recover(email: string): Promise<void>;
  exchange(code: string, flowId?: string): Promise<AccountUser>;
  google(): Promise<AccountUser | null>;
  password(value: string): Promise<void>;
  logout(): Promise<void>;
  profile(user: AccountUser): Promise<Profile | null>;
  saveProfile(user: AccountUser, value: Profile): Promise<void>;
  deleteAccount(confirmation: string): Promise<void>;
}
export type AccountState = { user: AccountUser | null; profile: Profile | null; busy: boolean;
  stage: 'signed_out' | 'confirm' | 'profile' | 'ready' | 'recovery'; email: string; message: string };
export function createAccountController(port: AccountPort, onEndSession: () => Promise<void>) {
  let state: AccountState = { user: null, profile: null, busy: false, stage: 'signed_out', email: '', message: '' };
  const listeners = new Set<() => void>();
  let generation = 0;
  let nextEmailAt = 0;
  const update = (value: Partial<AccountState>) => { state = { ...state, ...value }; listeners.forEach(fn => fn()); };
  const sync = async (user: AccountUser | null) => {
    const version = ++generation;
    if (!user) { update({ user: null, profile: null, stage: 'signed_out' }); return; }
    if (!user.verified) { update({ user, profile: null, stage: 'confirm', email: user.email }); return; }
    const profile = await port.profile(user);
    if (version !== generation) return;
    update({ user, profile, stage: state.stage === 'recovery' ? 'recovery' : profile ? 'ready' : 'profile' });
  };
  async function execute(action: () => Promise<void>) {
    if (state.busy) return;
    update({ busy: true, message: '' });
    try { await action(); } catch (error) { update({ message: accountError(error) }); }
    finally { update({ busy: false }); }
  }
  return {
    subscribe(fn: () => void) { listeners.add(fn); return () => { listeners.delete(fn); }; }, getSnapshot: () => state,
    restore: () => execute(async () => sync(await port.restore())),
    signup: (email: string, password: string) => execute(async () => {
      const address = emailInput(email); await port.signup(address, passwordInput(password));
      update({ stage: 'confirm', email: address, message: 'Se o cadastro puder ser concluído, você receberá um email. Se já tem conta, entre ou recupere sua senha.' });
    }),
    login: (email: string, password: string) => execute(async () => {
      const address = emailInput(email);
      try { await sync(await port.login(address, password)); }
      catch (error) {
        if (error && typeof error === 'object' && 'code' in error && error.code === 'email_not_confirmed') {
          update({ stage: 'confirm', email: address, message: 'Confirme seu email para continuar. Você pode solicitar um novo link neste aparelho.' });
        } else throw error;
      }
    }),
    confirmation: (email: string) => execute(async () => {
      update({ stage: 'confirm', email: emailInput(email), message: 'Se houver um cadastro pendente, você poderá solicitar um novo link. Nenhum email foi enviado automaticamente.' });
    }),
    resend: () => execute(async () => {
      if (Date.now() < nextEmailAt) throw new Error('EMAIL_COOLDOWN');
      const address = emailInput(state.email);
      nextEmailAt = Date.now() + 60_000;
      await port.resend(address); update({ message: 'Solicitação recebida. Confira sua caixa de entrada e spam. Abra o novo link neste aparelho.' });
    }),
    changeEmail: () => { update({ stage: 'signed_out', email: '', message: '' }); },
    recover: (email: string) => execute(async () => { await port.recover(emailInput(email)); update({ message: 'Se houver uma conta para este email, enviaremos um link. Abra-o neste aparelho.' }); }),
    recovery: () => { update({ stage: 'recovery' }); },
    callback: (url: string) => execute(async () => {
      const code = callbackCode(url); if (!code) throw new Error('CALLBACK_INVALID');
      try { await sync(await port.exchange(code, callbackFlowId(url))); }
      catch {
        update({ stage: 'signed_out', user: null, profile: null,
          message: 'Não foi possível abrir a sessão pelo link. Se o email já foi confirmado, entre com sua senha para continuar.' });
      }
    }),
    google: () => execute(async () => { const user = await port.google(); if (user) await sync(user); else update({ message: 'Login com Google cancelado.' }); }),
    password: (password: string) => execute(async () => { await port.password(passwordInput(password)); update({ stage: state.profile ? 'ready' : 'profile', message: 'Senha atualizada.' }); }),
    save: (age: string, postal: string) => execute(async () => {
      if (!state.user?.verified) throw new Error('email_not_confirmed');
      const profile = profileInput(age, postal); await port.saveProfile(state.user, profile); update({ profile, stage: 'ready', message: 'Perfil atualizado.' });
    }),
    logout: () => execute(async () => { await onEndSession(); await port.logout(); await sync(null); }),
    remove: (confirmation: string) => execute(async () => {
      if (confirmation !== 'EXCLUIR') throw new Error('CONFIRMATION_REQUIRED');
      await port.deleteAccount(confirmation); await onEndSession(); await port.logout(); await sync(null);
    }),
    signedOut: async () => { await onEndSession(); await sync(null); },
  };
}
