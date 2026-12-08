-- ============================================================================
-- 120 + 121 · place-enrich: contraseña en Vault, direcciones y tarea programada
-- (aplicados por Claude en Supabase el 08-12-2026; aquí solo como registro)
-- ============================================================================
-- 120: la contraseña de la función está en Vault ("enrich_secret"), generada
--      dentro de la base de datos (nadie la ve). enrich_auth() la comprueba.
-- 121: enrich_save() recibe solo calle y número de Geoapify y monta la
--      dirección con la ciudad y el país de la app (en español). Solo sugiere
--      cambio si la calle trae número y es distinta de verdad
--      ("Via Piave 9" = "Via Piave, 9").
-- Tarea programada: cron "place-enrich", cada 10 minutos, 15 sitios.
-- ============================================================================

do $$
begin
  if not exists (select 1 from vault.secrets where name = 'enrich_secret') then
    perform vault.create_secret(encode(extensions.gen_random_bytes(32), 'hex'), 'enrich_secret',
                                'Contraseña de la Edge Function place-enrich (la usa el Cron)');
  end if;
end $$;

create or replace function public.enrich_auth(p_secret text)
returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from vault.decrypted_secrets
                 where name = 'enrich_secret' and decrypted_secret = p_secret)
$$;
revoke all on function public.enrich_auth(text) from public, anon, authenticated;

create or replace function public.yoka_addr_key(p text)
returns text language sql immutable as $$
  select regexp_replace(
           regexp_replace(
             translate(lower(
               split_part(coalesce(p, ''), ',', 1) ||
               case when split_part(coalesce(p, ''), ',', 2) ~ '^\s*[0-9]' then split_part(p, ',', 2) else '' end),
               'áàâäãåéèêëíìîïóòôöõúùûüñçšžčćđ', 'aaaaaaeeeeiiiiooooouuuuncszccd'),
             '^\s*(calle|carrer|cl|c/|avenida|avda|av|ulica|ul|via|rua|rue|street|st)\.?\s+', ''),
           '[^a-z0-9]+', '', 'g')
$$;

-- enrich_save(): igual que en el 119, cambiando el bloque de la dirección por:
--   v_street := nullif(trim(p->>'street'), '');
--   v_addr   := v_street || ', ' || places.location;
--   si no hay dirección → se pone; si la hay, la calle trae número y
--   yoka_addr_key() es distinta → info_address_suggested (para revisar).

-- Tarea programada:
-- select cron.schedule('place-enrich', '*/10 * * * *', $job$
--   select net.http_post(
--     url := 'https://eakkhownxkicmrbdxsrn.supabase.co/functions/v1/place-enrich',
--     headers := jsonb_build_object('Content-Type','application/json',
--                'x-enrich-secret', (select decrypted_secret from vault.decrypted_secrets where name = 'enrich_secret')),
--     body := '{"limit":15}'::jsonb, timeout_milliseconds := 120000);
-- $job$);
-- Pararla:  select cron.unschedule('place-enrich');
