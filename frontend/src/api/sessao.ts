// Token da sessão do usuário. Guardado só na aba (sessionStorage).

const CHAVE = 'monitor.token'

export function obterToken(): string | null {
  return sessionStorage.getItem(CHAVE)
}

export function salvarToken(token: string): void {
  sessionStorage.setItem(CHAVE, token)
}

export function limparToken(): void {
  sessionStorage.removeItem(CHAVE)
}
