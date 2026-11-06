import type { GuidanceCode } from '../experience/guidance-v1.ts';

// Short visual summaries only. Selection, order and complete catalog stay unchanged.
export const quickGuidance: Record<GuidanceCode, { icon: 'phone' | 'privacy' | 'compass'; text: string }> = {
  THEFT_EXPOSURE: { icon: 'phone', text: 'Ao caminhar em área aberta, considere reduzir a exposição do celular.' },
  BELONGINGS: { icon: 'privacy', text: 'Quando possível, mantenha seus objetos próximos ao corpo.' },
  ROBBERY_AWARENESS: { icon: 'compass', text: 'Redobre a atenção ao entorno durante o deslocamento.' },
  MOVEMENT: { icon: 'compass', text: 'Considere trechos movimentados e bem iluminados, quando possível.' },
  GENERAL: { icon: 'compass', text: 'Considere parar com tranquilidade para conferir seu trajeto.' },
};
