-- ============================================================================
-- 111_sitios_web_notas.sql · YOKA · El veredicto de la web sale de tu nota
-- ----------------------------------------------------------------------------
-- Necesita el 110.
-- Qué cambia:
--   1. web_places(): si un sitio no tiene veredicto propio para la web
--      (web_note), usa la PRIMERA nota pública de ese sitio en la app
--      (place_visits.note). En tus sitios de ejemplo es la tuya, porque los
--      creaste tú. Si cambias la nota en la app, la web la coge la próxima vez.
--      web_note sigue mandando: úsalo cuando quieras otro texto para la web
--      o cuando la primera nota sea de otra persona.
--   2. web_publicar_ciudad('Madrid'): marca de golpe todos los sitios de una
--      ciudad que tengan nota pública. Los que no tienen nota no salen.
-- Se puede ejecutar varias veces seguidas.
-- ============================================================================

begin;

-- Para buscar rápido las notas de cada sitio.
create index if not exists place_visits_place_public_idx
  on public.place_visits (place_id, created_at)
  where is_public and place_id is not null;

-- 1. JSON para la web (sustituye al del 110) --------------------------------------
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
      'note',      coalesce(nullif(trim(p.web_note), ''), v.note),
      'price',     p.web_price,
      'order',     p.web_order,
      'zone',      p.web_zone,
      'rating',    coalesce(v.rating, p.avg_rating),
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
    left join lateral (
      select nullif(trim(pv.note), '') as note, pv.rating
      from place_visits pv
      where pv.place_id = p.id
        and pv.is_public
        and nullif(trim(pv.note), '') is not null
      order by pv.created_at
      limit 1
    ) v on true
    where p.show_on_web
      and p.slug is not null
  ) s;
$$;

revoke all on function public.web_places() from public;
grant execute on function public.web_places() to anon, authenticated;

-- 2. Publicar una ciudad entera ------------------------------------------------------
-- Devuelve cuántos sitios ha marcado. A los que ya tenían slug se lo respeta.
create or replace function public.web_publicar_ciudad(p_ciudad text)
returns int
language plpgsql
set search_path = public
as $$
declare
  r      record;
  v_base text;
  v_slug text;
  v_n    int;
  v_tot  int := 0;
begin
  for r in
    select p.id, p.name, p.slug
    from places p
    where lower(coalesce(p.location, '')) like lower(trim(p_ciudad)) || '%'
      and exists (
        select 1 from place_visits pv
        where pv.place_id = p.id
          and pv.is_public
          and nullif(trim(pv.note), '') is not null
      )
    order by p.created_at
  loop
    v_slug := r.slug;
    if v_slug is null then
      v_base := yoka_slugify(r.name || ' ' || trim(p_ciudad));
      v_slug := v_base;
      v_n := 1;
      while exists (select 1 from places where slug = v_slug and id <> r.id) loop
        v_n := v_n + 1;
        v_slug := v_base || '-' || v_n;
      end loop;
    end if;

    update places set show_on_web = true, slug = v_slug where id = r.id;
    v_tot := v_tot + 1;
  end loop;

  return v_tot;
end;
$$;

revoke all on function public.web_publicar_ciudad(text) from public, anon, authenticated;

commit;

-- ============================================================================
-- CÓMO SE USA
-- ============================================================================
-- Toda Madrid de golpe (los sitios con nota pública):
--   select web_publicar_ciudad('Madrid');
--
-- Antes de publicar, ver qué saldría y con qué nota:
--   select p.name,
--          (select pv.note from place_visits pv
--            where pv.place_id = p.id and pv.is_public and nullif(trim(pv.note), '') is not null
--            order by pv.created_at limit 1) as nota,
--          (select pv.display_name from place_visits pv
--            where pv.place_id = p.id and pv.is_public and nullif(trim(pv.note), '') is not null
--            order by pv.created_at limit 1) as de_quien
--   from places p
--   where p.location ilike 'Madrid%'
--   order by p.name;
--
-- Takos al Pastor con los datos extra (el veredicto puede quedarse en null si
-- vale tu nota de la app):
--   select web_publicar_sitio('Takos al Pastor', 'Madrid', null,
--     '2 € el taco', 'Los al pastor, varios', 'Sol · Callao');
--
-- Quitar uno concreto después:
--   select web_quitar_sitio('Mercado de San Miguel', 'Madrid');
