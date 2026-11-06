// Visual identity v1. These tokens never classify indices or change model support.
export const color = {
  brand: '#153F50', brandPressed: '#0D3040', brandSoft: '#E4F1F4',
  canvas: '#F3F8F8', surface: '#FFFFFF', surfaceMuted: '#EDF3F4',
  border: '#D2E1E5', controlBorder: '#718B95', text: '#183E4B', textSecondary: '#425F6B',
  textMuted: '#526D78', onBrand: '#FFFFFF', accent: '#83D5DB',
  info: '#256177', infoSoft: '#E4F3FA', teal: '#21665F', tealSoft: '#E1F3EE',
  amber: '#805110', amberSoft: '#FFF1CF', coral: '#9B4327', coralSoft: '#FFE8DB',
  deepCoral: '#843C2B', deepCoralSoft: '#FFDDD1',
  success: '#256744', successSoft: '#E7F5EC', error: '#983C46', errorSoft: '#FCEEF0',
} as const;
export const space = { xxs: 4, xs: 8, sm: 12, md: 16, lg: 20, xl: 24, xxl: 32, xxxl: 40 } as const;
export const radius = { sm: 10, md: 16, lg: 24, xl: 30, pill: 999 } as const;
export const type = {
  display: { fontSize: 30, lineHeight: 38, fontWeight: '700' },
  h1: { fontSize: 27, lineHeight: 35, fontWeight: '700' },
  h2: { fontSize: 21, lineHeight: 29, fontWeight: '700' },
  h3: { fontSize: 17, lineHeight: 25, fontWeight: '600' },
  body: { fontSize: 16, lineHeight: 25, fontWeight: '400' },
  caption: { fontSize: 14, lineHeight: 22, fontWeight: '400' },
  label: { fontSize: 12, lineHeight: 18, fontWeight: '700', letterSpacing: 1.2 },
} as const;
export const shadow = { card: { shadowColor: color.brand, shadowOffset: { width: 0, height: 3 }, shadowOpacity: 0.07, shadowRadius: 10, elevation: 2 } } as const;
export const layout = { touch: 50, contentWidth: 680, mapHeight: 290, commentHeight: 112, statusMinHeight: 132, categoryMinWidth: 180 } as const;
export const semantic = {
  VERY_LOW: { ink: color.info, surface: color.infoSoft, level: 1 },
  LOW: { ink: color.teal, surface: color.tealSoft, level: 2 },
  MODERATE: { ink: color.amber, surface: color.amberSoft, level: 3 },
  HIGH: { ink: color.coral, surface: color.coralSoft, level: 4 },
  VERY_HIGH: { ink: color.deepCoral, surface: color.deepCoralSoft, level: 5 },
  insufficient: { ink: color.textMuted, surface: color.surfaceMuted, level: 0 },
} as const;
