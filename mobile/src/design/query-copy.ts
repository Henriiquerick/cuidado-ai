// Presentation adapter only; never changes error/status classification or requests.
export function queryCopy(message: string): string {
  return message
    .replace('Configure a conexão de desenvolvimento antes de consultar.', 'A consulta está indisponível neste momento. Tente novamente mais tarde.')
    .replace('Permissão de localização não concedida. Você pode usar o ponto de desenvolvimento.', 'A localização não foi autorizada. Confira as permissões do Cuidado Aí nas configurações do aparelho e tente novamente.')
    .replace('A resposta recebida não pôde ser validada. Tente novamente mais tarde.', 'Não conseguimos apresentar esta avaliação agora. Tente novamente mais tarde.')
    .replace('Não conseguimos consultar os dados agora. Tente novamente em alguns instantes.', 'Não conseguimos consultar esta região agora. Confira sua conexão e tente novamente.')
    .replace('Nova consulta em andamento. A avaliação e o ponto anteriores continuam visíveis até a conclusão.', 'Atualizando a consulta… O resultado e o ponto anteriores continuam visíveis.');
}
