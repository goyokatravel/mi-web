-- ============================================================================
-- 110_sitios_web.sql · YOKA · Sitios en la web (goyokatravel.com/sitios/...)
-- ----------------------------------------------------------------------------
-- Qué hace:
--   1. places: columnas show_on_web, slug y los datos que solo usa la web
--      (veredicto, precio, qué pedir, zona). Nada de esto lo ve la app.
--   2. yoka_slugify(texto): "Takos al Pastor Madrid" -> "takos-al-pastor-madrid".
--   3. web_publicar_sitio(...) / web_quitar_sitio(...): marcar o quitar un
--      sitio de la web por nombre y ciudad. Solo desde el SQL Editor.
--   4. web_places(): JSON con los sitios marcados, para el script de la web
--      (igual que web_itineraries()). Solo devuelve datos públicos.
-- Se puede ejecutar varias veces seguidas sin romper nada.
-- ============================================================================

begin;

-- 1. Columnas -----------------------------------------------------------------
alter table public.places
  add column if not exists show_on_web boolean not null default false,
  add column if not exists slug        text,
  add column if not exists web_note    text,   -- el veredicto
  add column if not exists web_price   text,   -- p. ej. "2 € el taco"
  add column if not exists web_order   text,   -- qué pedir
  add column if not exists web_zone    text;   -- barrio, p. ej. "Sol · Callao"

create unique index if not exists places_slug_key
  on public.places (slug) where slug is not null;

create index if not exists places_show_on_web_idx
  on public.places (show_on_web) where show_on_web;

-- 2. Slug ---------------------------------------------------------------------
-- Sin la extensión unaccent: quita tildes y ñ/ç con translate.
create or replace function public.yoka_slugify(p text)
returns text
language sql
immutable
as $$
  select trim(both '-' from regexp_replace(
    translate(lower(coalesce(p, '')),
              'áàâäãåéèêëíìîïóòôöõúùûüñç',
              'aaaaaaeeeeiiiiooooouuuunc'),
    '[^a-z0-9]+', '-', 'g'))
$$;

-- 3. Publicar / quitar ----------------------------------------------------------
-- Busca el sitio por nombre (sin distinguir mayúsculas) y ciudad
-- (location empieza por la ciudad: "Madrid, España").
-- Si hay 0 o más de 1 coincidencia, avisa y no toca nada.
-- Los parámetros que dejes en null no borran lo que ya hubiera.
create or replace function public.web_publicar_sitio(
  p_nombre     text,
  p_ciudad     text,
  p_veredicto  text default null,
  p_precio     text default null,
  p_que_pedir  text default null,
  p_zona       text default null
)
returns text
language plpgsql
set search_path = public
as $$
declare
  v_id    uuid;
  v_name  text;
  v_slug  text;
  v_base  text;
  v_count int;
  v_n     int := 1;
begin
  select count(*) into v_count
  from places
  where lower(name) = lower(trim(p_nombre))
    and lower(coalesce(location, '')) like lower(trim(p_ciudad)) || '%';

  if v_count = 0 then
    raise exception 'No hay ningún sitio "%" en "%". Añádelo antes desde la app.', p_nombre, p_ciudad;
  elsif v_count > 1 then
    raise exception 'Hay % sitios "%" en "%". Usa el id: select id, name, address from places where name ilike %;',
      v_count, p_nombre, p_ciudad, quote_literal(p_nombre);
  end if;

  select id, name, slug into v_id, v_name, v_slug
  from places
  where lower(name) = lower(trim(p_nombre))
    and lower(coalesce(location, '')) like lower(trim(p_ciudad)) || '%';

  if v_slug is null then
    v_base := yoka_slugify(v_name || ' ' || trim(p_ciudad));
    v_slug := v_base;
    while exists (select 1 from places where slug = v_slug and id <> v_id) loop
      v_n := v_n + 1;
      v_slug := v_base || '-' || v_n;
    end loop;
  end if;

  update places set
    show_on_web = true,
    slug        = v_slug,
    web_note    = coalesce(p_veredicto, web_note),
    web_price   = coalesce(p_precio,    web_price),
    web_order   = coalesce(p_que_pedir, web_order),
    web_zone    = coalesce(p_zona,      web_zone)
  where id = v_id;

  return v_slug;
end;
$$;

-- Lo quita de la web pero conserva el slug (si vuelve, mantiene su enlace).
create or replace function public.web_quitar_sitio(p_nombre text, p_ciudad text)
returns int
language sql
set search_path = public
as $$
  with u as (
    update places set show_on_web = false
    where lower(name) = lower(trim(p_nombre))
      and lower(coalesce(location, '')) like lower(trim(p_ciudad)) || '%'
    returning 1
  )
  select count(*)::int from u;
$$;

-- Solo desde el SQL Editor: nadie las puede llamar desde la app ni la web.
revoke all on function public.web_publicar_sitio(text, text, text, text, text, text) from public, anon, authenticated;
revoke all on function public.web_quitar_sitio(text, text) from public, anon, authenticated;

-- 4. JSON para la web -------------------------------------------------------------
create or replace function public.web_places()
returns jsonb
language sql
stable
security definer
set search_path = public
as $$
  select coalesce(jsonb_agg(x order by x->>'city', x->>'name'), '[]'::jsonb)
  from (
    select jsonb_build_object(
      'slug',      p.slug,
      'name',      p.name,
      'city',      trim(split_part(coalesce(p.location, ''), ',', 1)),
      'city_slug', yoka_slugify(split_part(coalesce(p.location, ''), ',', 1)),
      'country',   nullif(trim(split_part(coalesce(p.location, ''), ',', 2)), ''),
      'flag',      p.country_flag,
      'category',  p.category,
      'address',   p.address,
      'lat',       p.lat,
      'lng',       p.lng,
      'note',      p.web_note,
      'price',     p.web_price,
      'order',     p.web_order,
      'zone',      p.web_zone,
      'rating',    p.avg_rating,
      'saves',     p.favorites_count,
      -- mismo orden que la app: autor -> comunidad -> Unsplash
      'photo',     coalesce(p.user_photo_url, p.community_photo_url, p.stock_photo_url),
      'photo_credit',
        case when p.user_photo_url is null and p.community_photo_url is null
             then p.stock_photo_credit end,
      'photo_credit_url',
        case when p.user_photo_url is null and p.community_photo_url is null
             then p.stock_photo_credit_url end
    ) as x
    from places p
    where p.show_on_web
      and p.slug is not null
  ) s;
$$;

revoke all on function public.web_places() from public;
grant execute on function public.web_places() to anon, authenticated;

commit;

-- ============================================================================
-- CÓMO SE USA (ejecutar aparte, después de lo de arriba)
-- ============================================================================
-- Publicar un sitio (devuelve su slug):
--   select web_publicar_sitio('Takos al Pastor', 'Madrid',
--     'Tacos al pastor de verdad en pleno centro y a precio de risa. Hay cola, pero va rápido.',
--     '[X €] el taco', 'Los al pastor, varios', 'Sol · Callao');
--
-- Cambiar solo un dato (lo demás se queda):
--   select web_publicar_sitio('Takos al Pastor', 'Madrid', p_precio => '2 € el taco');
--
-- Quitarlo de la web:
--   select web_quitar_sitio('Takos al Pastor', 'Madrid');
--
-- Ver lo que saldrá en la web:
--   select web_places();
--
-- Ver qué sitios hay marcados:
--   select name, location, slug, web_note is not null as tiene_veredicto
--   from places where show_on_web order by location, name;
