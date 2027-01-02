-- ============================================================================
-- Pastoral dos Coroinhas - migração v8 (Chamada / Presença)
-- Execute este script no SQL Editor do seu projeto Supabase:
--   Supabase Dashboard > SQL Editor > New query > colar tudo > Run
-- Não apaga nenhum dado já cadastrado; pode ser executado mais de uma vez.
-- ============================================================================

-- 1) Dados da substituição na participação (quem foi substituído), para
--    permitir desfazer a substituição e exibir "Fulano substituiu Beltrano"
ALTER TABLE public.participacoes
    ADD COLUMN IF NOT EXISTS substituto_de_id BIGINT;
ALTER TABLE public.participacoes
    ADD COLUMN IF NOT EXISTS substituto_de_nome TEXT;

-- 2) Carimbo da chamada na escala (0 = pendente, 1 = chamada realizada).
--    O backfill das escalas antigas só roda quando a coluna é recém-criada,
--    para que reexecutar o script não altere chamadas reabertas manualmente.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'escalas'
          AND column_name = 'chamada_realizada'
    ) THEN
        ALTER TABLE public.escalas
            ADD COLUMN chamada_realizada INTEGER NOT NULL DEFAULT 0;

        -- Escalas antigas que já tinham faltas ou substituições passam a
        -- constar como chamadas realizadas (escalas só com o padrão
        -- 'Presente' seguem pendentes).
        UPDATE public.escalas e
            SET chamada_realizada = 1
            WHERE EXISTS (
                SELECT 1
                FROM public.participacoes p
                WHERE p.escala_id = e.id
                  AND p.status <> 'Presente'
            );
    END IF;
END
$$;

-- 3) Recarrega o cache do PostgREST para o app reconhecer as novas colunas ---
NOTIFY pgrst, 'reload schema';
