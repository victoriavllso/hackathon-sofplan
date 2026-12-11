import { useCallback, useEffect, useRef, useState } from 'react'
import { ErroApi } from './cliente'

export interface Consulta<T> {
  /** Último resultado recebido (continua visível enquanto uma nova busca roda). */
  dados: T | null
  carregando: boolean
  erro: ErroApi | null
  recarregar: () => void
}

interface Estado<T> {
  chave: string | null
  dados: T | null
  erro: ErroApi | null
}

/**
 * Busca um recurso da API. Quando `chave` muda, cancela a requisição anterior e
 * busca de novo; `recarregar` força uma nova busca com a mesma chave.
 */
export function useConsulta<T>(chave: string, buscar: (sinal: AbortSignal) => Promise<T>): Consulta<T> {
  const [versao, setVersao] = useState(0)
  const [estado, setEstado] = useState<Estado<T>>({ chave: null, dados: null, erro: null })
  const chaveAtual = `${chave}#${versao}`

  // `buscar` muda a cada render; a chave é que define quando buscar de novo.
  const buscarAtual = useRef(buscar)
  useEffect(() => {
    buscarAtual.current = buscar
  })

  useEffect(() => {
    const controle = new AbortController()
    buscarAtual
      .current(controle.signal)
      .then((dados) => {
        if (!controle.signal.aborted) setEstado({ chave: chaveAtual, dados, erro: null })
      })
      .catch((falha: unknown) => {
        if (controle.signal.aborted) return
        const erro =
          falha instanceof ErroApi
            ? falha
            : new ErroApi(0, 'desconhecido', 'Não foi possível carregar os dados.')
        setEstado((anterior) => ({ chave: chaveAtual, dados: anterior.dados, erro }))
      })
    return () => controle.abort()
  }, [chaveAtual])

  const recarregar = useCallback(() => setVersao((v) => v + 1), [])
  const atual = estado.chave === chaveAtual
  return {
    dados: estado.dados,
    carregando: !atual,
    erro: atual ? estado.erro : null,
    recarregar,
  }
}
