-- ============================================================================
-- Pastoral dos Coroinhas - migração v7 (Função / Cargo na Pastoral)
-- Execute este script no SQL Editor do seu projeto Supabase:
--   Supabase Dashboard > SQL Editor > New query > colar tudo > Run
-- Não apaga nenhum dado já cadastrado; pode ser executado mais de uma vez.
-- ============================================================================

-- 1) Função/cargo na pastoral: Coroinha (padrão), Coordenador(a) ou
--    Coordenador(a) Geral ------------------------------------------------

ALTER TABLE public.coroinhas
    ADD COLUMN IF NOT EXISTS cargo TEXT DEFAULT 'Coroinha';

-- 2) Cadastros antigos assumem 'Coroinha' -------------------------------------

UPDATE public.coroinhas
    SET cargo = 'Coroinha'
    WHERE cargo IS NULL OR btrim(cargo) = '';

-- 3) Recarrega o cache do PostgREST para o app reconhecer a nova coluna -------

NOTIFY pgrst, 'reload schema';
