-- ============================================================================
-- Pastoral dos Coroinhas - migração v3 (placar do Quiz dos Coroinhas)
-- Execute este script no SQL Editor do seu projeto Supabase:
--   Supabase Dashboard > SQL Editor > New query > colar tudo > Run
-- Não apaga nenhum dado já cadastrado; pode ser executado mais de uma vez.
-- ============================================================================

-- 1) Nova coluna de pontos do quiz na tabela coroinhas ------------------------

ALTER TABLE coroinhas
    ADD COLUMN IF NOT EXISTS pontos_quiz INTEGER DEFAULT 0;

-- 2) Preenche com zero os registros que ainda estiverem sem pontuação ---------

UPDATE public.coroinhas
    SET pontos_quiz = 0
    WHERE pontos_quiz IS NULL;

-- 3) Recarrega o cache do PostgREST para o app reconhecer a nova coluna -------

NOTIFY pgrst, 'reload schema';
