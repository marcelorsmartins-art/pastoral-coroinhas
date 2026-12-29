-- ============================================================================
-- Pastoral dos Coroinhas - migração v2 (campos extras em coroinhas)
-- Execute este script no SQL Editor do seu projeto Supabase:
--   Supabase Dashboard > SQL Editor > New query > colar tudo > Run
-- Não apaga nenhum dado já cadastrado; pode ser executado mais de uma vez.
-- ============================================================================

-- 1) Novos campos opcionais da tabela coroinhas -------------------------------

ALTER TABLE public.coroinhas
    ADD COLUMN IF NOT EXISTS nivel_experiencia TEXT DEFAULT 'Intermediário';

ALTER TABLE public.coroinhas
    ADD COLUMN IF NOT EXISTS restricoes_dias TEXT;

ALTER TABLE public.coroinhas
    ADD COLUMN IF NOT EXISTS indisponivel_ate TEXT;

-- 2) Preenche o nível de experiência dos registros já existentes -------------

UPDATE public.coroinhas
    SET nivel_experiencia = 'Intermediário'
    WHERE nivel_experiencia IS NULL OR btrim(nivel_experiencia) = '';

-- 3) Recarrega o cache do PostgREST para o app reconhecer as novas colunas ----

NOTIFY pgrst, 'reload schema';
