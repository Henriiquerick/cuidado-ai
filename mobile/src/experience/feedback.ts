export const FEEDBACK_REASONS_VERSION = '2.0.0';
export const FEEDBACK_TAXONOMY_VERSION = 2;
export const POSITIVE_REASONS = [
  ['EASY_TO_UNDERSTAND', 'Foi fácil de entender'],
  ['GUIDANCE_USEFUL', 'As dicas foram úteis'],
  ['MAP_HELPFUL', 'O mapa me ajudou'],
  ['ENOUGH_DETAIL', 'Os detalhes foram suficientes'],
  ['HELPED_DECISION', 'Me ajudou a tomar uma decisão'],
  ['OTHER', 'Outro'],
] as const;
export const NEGATIVE_REASONS = [
  ['DID_NOT_UNDERSTAND', 'Não entendi a informação'],
  ['DATA_SEEMS_WRONG', 'Os dados parecem incorretos'],
  ['WANTED_MORE_DETAIL', 'Queria mais detalhes'],
  ['MAP_NOT_HELPFUL', 'O mapa não ajudou'],
  ['GUIDANCE_NOT_USEFUL', 'As dicas não foram úteis'],
  ['OTHER', 'Outro'],
] as const;
export type FeedbackReason = typeof POSITIVE_REASONS[number][0] | typeof NEGATIVE_REASONS[number][0];
export const FEEDBACK_CONFIRMATION = 'Obrigado! Seu feedback ajuda a melhorar o Cuidado Aí.';
export function feedbackReasons(helpful: boolean) { return helpful ? POSITIVE_REASONS : NEGATIVE_REASONS; }
export function validFeedbackReason(helpful: boolean, reason: string | null): boolean {
  return reason === null || feedbackReasons(helpful).some(([code]) => code === reason);
}

export function previewFeedbackChoice(helpful: boolean, reason: FeedbackReason | null) {
  if (typeof helpful !== 'boolean' || !validFeedbackReason(helpful, reason)) throw new Error('INVALID_FEEDBACK');
  return { helpful, reason_code: reason, taxonomy_version: FEEDBACK_TAXONOMY_VERSION } as const;
}

// Synchronous guard: rapid taps cannot race React's next render.
export function createFeedbackSubmission() {
  let phase: 'idle' | 'sending' | 'sent' | 'error' = 'idle';
  return {
    get phase() { return phase; },
    async run(send: () => Promise<void>): Promise<boolean> {
      if (phase === 'sending' || phase === 'sent') return false;
      phase = 'sending';
      try { await send(); phase = 'sent'; return true; }
      catch (error) { phase = 'error'; throw error; }
    },
  };
}

export function prepareComment(value: string): string | null {
  const comment = value.trim();
  if (!comment) return null;
  if (Array.from(comment).length > 500 || /[<>@]/.test(comment)) throw new Error('INVALID_COMMENT');
  return comment;
}
