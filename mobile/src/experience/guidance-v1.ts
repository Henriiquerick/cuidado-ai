import type { Band } from './presentation-policy-v0.1.ts';

export const GUIDANCE_VERSION = '1.0.0';
export type GuidanceScope = Readonly<{
  band: Band['code'] | null;
  available: boolean;
  confidence: 'LOW' | 'MEDIUM' | null;
}>;
export type GuidanceInput = Readonly<{ overall: GuidanceScope; theft: GuidanceScope; robbery: GuidanceScope }>;

export const GUIDANCE_CATALOG = Object.freeze({
  THEFT_EXPOSURE: Object.freeze({ title: 'Celular menos exposto', text: 'Se estiver caminhando em área aberta, considere evitar permanecer com o celular exposto por longos períodos.' }),
  BELONGINGS: Object.freeze({ title: 'Pertences próximos', text: 'Quando possível, mantenha celular, carteira e outros objetos próximos ao corpo.' }),
  ROBBERY_AWARENESS: Object.freeze({ title: 'Atenção ao entorno', text: 'Redobre a atenção ao ambiente ao seu redor durante o deslocamento.' }),
  MOVEMENT: Object.freeze({ title: 'Planeje o próximo trecho', text: 'Quando possível, considere locais movimentados e bem iluminados para seu deslocamento.' }),
  GENERAL: Object.freeze({ title: 'Uma pausa para se orientar', text: 'Antes de seguir, considere conferir seu trajeto em um local onde possa parar com tranquilidade.' }),
});
export type GuidanceCode = keyof typeof GUIDANCE_CATALOG;
export const GUIDANCE_NOTICE = 'Orientações gerais de cuidado, sem garantia de prevenção. Não descrevem o que está acontecendo agora.';
export const CATEGORY_LIMITATION = 'Os dados disponíveis permitem uma leitura geral da região, mas ainda não são suficientes para detalhar algumas categorias.';

function supported(scope: GuidanceScope): boolean {
  return scope.available && scope.confidence === 'MEDIUM' && scope.band !== null;
}
function elevated(scope: GuidanceScope): boolean {
  return supported(scope) && (scope.band === 'HIGH' || scope.band === 'VERY_HIGH');
}

// Presentation only: no coordinates, indices, time, network or engine internals.
export function selectGuidance(input: GuidanceInput) {
  const theft = elevated(input.theft), robbery = elevated(input.robbery);
  const overall = supported(input.overall);
  const low = overall && (input.overall.band === 'VERY_LOW' || input.overall.band === 'LOW');
  const explanation = !overall
    ? 'Não há registros históricos suficientes ou regulares para apresentar uma leitura geral com confiança.'
    : low
      ? 'Os registros históricos disponíveis indicam concentração relativa baixa nesta área. Isso não significa ausência de ocorrências ou garantia de segurança.'
      : elevated(input.overall)
        ? 'Os registros de celulares desta área estão em uma faixa de concentração histórica relativa elevada. Essa leitura descreve o passado, não prevê uma ocorrência individual.'
        : 'Os registros de celulares desta área estão na faixa intermediária de concentração histórica relativa. Essa leitura descreve o passado, não as condições neste momento.';
  const basis = [
    ...(theft ? ['Há concentração histórica elevada de furtos nesta região.'] : []),
    ...(robbery ? ['Há concentração histórica elevada de roubos nesta região.'] : []),
  ];
  const codes: GuidanceCode[] = theft && robbery
    ? ['THEFT_EXPOSURE', 'ROBBERY_AWARENESS', 'MOVEMENT']
    : theft ? ['THEFT_EXPOSURE', 'BELONGINGS']
      : robbery ? ['ROBBERY_AWARENESS', 'MOVEMENT'] : ['GENERAL', 'BELONGINGS'];
  return {
    version: GUIDANCE_VERSION, explanation, basis,
    limitation: overall && (!supported(input.theft) || !supported(input.robbery)) ? CATEGORY_LIMITATION : null,
    recommendations: codes.map(code => ({ code, ...GUIDANCE_CATALOG[code] })),
    notice: GUIDANCE_NOTICE,
  };
}
