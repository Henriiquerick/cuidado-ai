import { prepareComment, previewFeedbackChoice, validFeedbackReason } from './feedback.ts';
import type { FeedbackReason } from './feedback.ts';

export type FeedbackState = {
  helpful: boolean | null; reason: FeedbackReason | null; comment: string; commentExpanded: boolean;
  state: 'idle' | 'sending' | 'sent' | 'error'; invalid: boolean; confirmation: boolean;
};
export type FeedbackInput = ReturnType<typeof previewFeedbackChoice> & { comment: string | null };

// Owned by one completed assessment, above route lifetimes. Never persisted.
export function createFeedbackSession(transport: (input: FeedbackInput, signal: AbortSignal) => Promise<void>) {
  let value: FeedbackState = { helpful: null, reason: null, comment: '', commentExpanded: false, state: 'idle', invalid: false, confirmation: false };
  const listeners = new Set<() => void>();
  let request: AbortController | null = null;
  let confirmationTimer: ReturnType<typeof setTimeout> | undefined;
  const update = (patch: Partial<FeedbackState>) => { value = { ...value, ...patch }; listeners.forEach(fn => fn()); };
  const locked = () => value.state === 'sending' || value.state === 'sent';
  return {
    getSnapshot: () => value,
    subscribe(listener: () => void) { listeners.add(listener); return () => { listeners.delete(listener); }; },
    choose(helpful: boolean) { if (!locked()) update({ helpful, reason: helpful === value.helpful ? value.reason : null, invalid: false }); },
    selectReason(reason: FeedbackReason) {
      if (!locked() && value.helpful !== null && validFeedbackReason(value.helpful, reason)) update({ reason: value.reason === reason ? null : reason });
    },
    changeComment(comment: string) { if (!locked()) update({ comment, invalid: false }); },
    toggleComment() { if (!locked()) update({ commentExpanded: !value.commentExpanded }); },
    cancelPending() {
      if (request) { request.abort(); request = null; update({ state: 'error' }); }
      clearTimeout(confirmationTimer);
    },
    async send() {
      if (locked() || value.helpful === null || !validFeedbackReason(value.helpful, value.reason)) return;
      let comment: string | null;
      try { comment = prepareComment(value.comment); } catch { update({ invalid: true, commentExpanded: true }); return; }
      const input = { ...previewFeedbackChoice(value.helpful, value.reason), comment };
      const abort = new AbortController();
      request = abort;
      update({ state: 'sending', invalid: false }); // Synchronous duplicate-tap gate.
      const timer = setTimeout(() => abort.abort(), 15000);
      try {
        await transport(input, abort.signal);
        if (request !== abort) return;
        if (abort.signal.aborted) { update({ state: 'error' }); return; }
        update({ state: 'sent', comment: '', confirmation: true });
        confirmationTimer = setTimeout(() => update({ confirmation: false }), 8000);
      } catch (error) {
        if (request !== abort) return;
        if (error instanceof Error && error.message === 'INVALID_FEEDBACK') update({ state: 'idle', invalid: true, commentExpanded: true });
        else update({ state: 'error' });
      } finally { clearTimeout(timer); if (request === abort) request = null; }
    },
  };
}
export type FeedbackSession = ReturnType<typeof createFeedbackSession>;
