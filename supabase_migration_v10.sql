-- ============================================================================
-- Pastoral dos Coroinhas - migração v10 (horário, observações e tipo de celebração)
-- Execute este script no SQL Editor do seu projeto Supabase:
--   Supabase Dashboard > SQL Editor > New query > colar tudo > Run
-- Não apaga nenhum dado já cadastrado; pode ser executado mais de uma vez.
-- ============================================================================

alter table public.escalas
    add column if not exists horario text;
alter table public.escalas
    add column if not exists observacoes text;
alter table public.escalas
    add column if not exists tipo_celebracao text;

-- Recarrega o cache do schema do PostgREST para reconhecer as novas colunas.
notify pgrst, 'reload schema';
