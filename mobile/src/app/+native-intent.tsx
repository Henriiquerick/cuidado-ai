// Auth consumes the original URL through Linking/PKCE. Navigation never receives
// credentials or arbitrary query parameters as route state.
export function redirectSystemPath({ path }: { path: string; initial: boolean }): string {
  if (typeof path !== 'string' || path.length > 2048) return '/';
  if (path.startsWith('cuidadoai://auth/callback')) return '/auth/callback';
  const routes = ['/', '/account', '/alerts', '/privacy', '/alert-context'];
  return routes.includes(path) ? path : '/';
}
