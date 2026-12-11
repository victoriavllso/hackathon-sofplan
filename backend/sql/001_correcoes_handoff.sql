-- Correções do handoff-banco.md (seção 2) sobre o DDL do banco-final.md.
-- Idempotente: pode rodar de novo sem erro. Rode no SQL Editor do Supabase ou com psql.
-- Não apaga nem altera dados; só views, restrições, índices, RLS e a tabela chat_log.

BEGIN;

-- Item 5 (pré-requisito): chat_log está no banco-final.md, mas faltava no banco.
CREATE TABLE IF NOT EXISTS chat_log (
  id                 BIGSERIAL PRIMARY KEY,
  cod_siafi_ente     TEXT NOT NULL REFERENCES ente(cod_siafi),
  data_referencia    DATE NOT NULL,
  pergunta           TEXT NOT NULL,
  convenios_contexto TEXT[] NOT NULL,
  convenios_citados  TEXT[] NOT NULL,
  saida_texto        TEXT NOT NULL,
  gerado_por         TEXT NOT NULL,
  descartado_motivo  TEXT,
  latencia_ms        INTEGER,
  criado_em          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Item 2: RLS em todas as tabelas. Sem política, anon e authenticated não leem nem gravam
-- pela API REST. O backend conecta como dono das tabelas e não passa pelo RLS.
ALTER TABLE usuario         ENABLE ROW LEVEL SECURITY;
ALTER TABLE carga           ENABLE ROW LEVEL SECURITY;
ALTER TABLE ente            ENABLE ROW LEVEL SECURITY;
ALTER TABLE convenio        ENABLE ROW LEVEL SECURITY;
ALTER TABLE ordem_bancaria  ENABLE ROW LEVEL SECURITY;
ALTER TABLE avaliacao_risco ENABLE ROW LEVEL SECURITY;
ALTER TABLE revisao         ENABLE ROW LEVEL SECURITY;
ALTER TABLE checklist_item  ENABLE ROW LEVEL SECURITY;
ALTER TABLE nota_log        ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_log        ENABLE ROW LEVEL SECURITY;

-- Itens 1, 3 e 5: a data de referência tolera a ausência do parâmetro (pooler 6543).
-- Sem SET LOCAL na transação, vale a data do dia. O backend sempre define a data.
-- security_invoker faz a view respeitar o RLS de quem consulta.
-- Colunas novas só no fim: CREATE OR REPLACE VIEW não aceita mudar as que já existem.
CREATE OR REPLACE VIEW v_convenio_metricas WITH (security_invoker = true) AS
SELECT c.*,
       (c.fim_vigencia - ref.data_referencia)                                       AS dias_para_vencer,
       CASE WHEN c.valor_global > 0 THEN c.valor_liberado / c.valor_global ELSE 0 END AS pct_liberado,
       LEAST(1, GREATEST(0, (ref.data_referencia - c.inicio_vigencia)::numeric
             / NULLIF(c.fim_vigencia - c.inicio_vigencia, 0)))                     AS pct_tempo,
       (ref.data_referencia - c.data_ultima_liberacao)                              AS dias_sem_liberacao,
       (c.fim_vigencia + 60)                                                        AS limite_prestacao_estimado,
       true                                                                         AS limite_prestacao_eh_estimado
FROM convenio c
CROSS JOIN (
  SELECT COALESCE(NULLIF(current_setting('app.data_referencia', true), ''),
                  current_date::text)::date AS data_referencia
) ref;

-- Itens 3 e 4: só a avaliação mais recente de cada convênio por data_referencia.
-- Com duas regra_versao na mesma data, a view antiga contava o convênio duas vezes.
CREATE OR REPLACE VIEW v_kpis_ente WITH (security_invoker = true) AS
WITH ultima AS (
  SELECT DISTINCT ON (nr_convenio, data_referencia) *
  FROM avaliacao_risco
  ORDER BY nr_convenio, data_referencia, calculado_em DESC, id DESC
)
SELECT c.cod_siafi_municipio, a.data_referencia,
       SUM(a.valor_sob_risco)                         AS valor_sob_risco,
       COUNT(*) FILTER (WHERE a.cor='VERMELHO')       AS qtd_vermelho,
       COUNT(*) FILTER (WHERE a.cor='AMARELO')        AS qtd_amarelo,
       COUNT(*) FILTER (WHERE a.cor='VERDE')          AS qtd_verde,
       AVG(a.dias_para_vencer) FILTER (WHERE a.cor<>'VERDE' AND a.dias_para_vencer>=0) AS antecedencia_media_dias
FROM ultima a JOIN convenio c USING (nr_convenio)
GROUP BY 1,2;

-- Item 3: as views não ficam expostas pela API REST.
REVOKE ALL ON v_convenio_metricas, v_kpis_ente FROM anon, authenticated;

-- Item 6: sem mudança no DDL. A recarga é por upsert (INSERT ... ON CONFLICT DO UPDATE)
-- em convenio e ordem_bancaria. ON DELETE CASCADE apagaria avaliações, revisões,
-- checklist e notas a cada carga.

-- Item 7: o município do usuário precisa existir.
ALTER TABLE usuario DROP CONSTRAINT IF EXISTS usuario_cod_siafi_ente_fkey;
ALTER TABLE usuario ADD CONSTRAINT usuario_cod_siafi_ente_fkey
  FOREIGN KEY (cod_siafi_ente) REFERENCES ente(cod_siafi);

-- Item 8: sem mudança. Na carga de 11/12/2026 as 868 OBs têm numero_ob distinto.

-- Item 9: índices nas chaves estrangeiras.
CREATE INDEX IF NOT EXISTS ix_conv_carga         ON convenio (carga_id);
CREATE INDEX IF NOT EXISTS ix_revisao_conv       ON revisao (nr_convenio);
CREATE INDEX IF NOT EXISTS ix_revisao_usuario    ON revisao (usuario_id);
CREATE INDEX IF NOT EXISTS ix_revisao_avaliacao  ON revisao (avaliacao_id);
CREATE INDEX IF NOT EXISTS ix_checklist_conv     ON checklist_item (nr_convenio);
CREATE INDEX IF NOT EXISTS ix_checklist_usuario  ON checklist_item (usuario_id);
CREATE INDEX IF NOT EXISTS ix_nota_log_conv      ON nota_log (nr_convenio);
CREATE INDEX IF NOT EXISTS ix_nota_log_avaliacao ON nota_log (avaliacao_id);
CREATE INDEX IF NOT EXISTS ix_chat_log_ente      ON chat_log (cod_siafi_ente);

COMMIT;
