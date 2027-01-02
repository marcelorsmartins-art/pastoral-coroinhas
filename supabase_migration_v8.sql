-- ============================================================================
-- Pastoral dos Coroinhas - migração v8 (Chamada / Presença)
-- Execute este script no SQL Editor do seu projeto Supabase:
--   Supabase Dashboard > SQL Editor > New query > colar tudo > Run
-- Não apaga nenhum dado já cadastrado; pode ser executado mais de uma vez.
-- ============================================================================

-- 1) Carimbo da chamada na escala: 0 = pendente, 1 = chamada realizada ------
ALTER TABLE public.escalas
    ADD COLUMN IF NOT EXISTS chamada_realizada INTEGER NOT NULL DEFAULT 0;

-- 2) Dados da substituição na participação (quem foi substituído), para
--    permitir desfazer a substituição e exibir "Fulano substituiu Beltrano" -
ALTER TABLE public.participacoes
    ADD COLUMN IF NOT EXISTS substituto_de_id BIGINT;
ALTER TABLE public.participacoes
    ADD COLUMN IF NOT EXISTS substituto_de_nome TEXT;

-- 3) Escalas antigas que já tinham faltas ou substituições passam a constar
--    como chamadas realizadas (escalas só com o padrão 'Presente' seguem
--    pendentes).
UPDATE public.escalas e
    SET chamada_realizada = 1
    WHERE e.chamada_realizada = 0
      AND EXISTS (
          SELECT 1
          FROM public.participacoes p
          WHERE p.escala_id = e.id
            AND p.status <> 'Presente'
      );

-- 4) Recarrega o cache do PostgREST para o app reconhecer as novas colunas ---
NOTIFY pgrst, 'reload schema';
