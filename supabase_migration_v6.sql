-- ============================================================================
-- Pastoral dos Coroinhas - migração v6 (Data de Ingresso / Investidura)
-- Execute este script no SQL Editor do seu projeto Supabase:
--   Supabase Dashboard > SQL Editor > New query > colar tudo > Run
-- Não apaga nenhum dado já cadastrado; pode ser executado mais de uma vez.
-- ============================================================================

-- 1) Data de ingresso/investidura na pastoral (opcional, formato AAAA-MM-DD) --

ALTER TABLE public.coroinhas
    ADD COLUMN IF NOT EXISTS data_ingresso TEXT;

-- 2) Recarrega o cache do PostgREST para o app reconhecer a nova coluna -------

NOTIFY pgrst, 'reload schema';
