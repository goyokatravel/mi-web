-- ============================================================================
-- 113_sitios_web_por_itinerario.sql · YOKA · En la web sale todo sitio que esté
--                                            en un itinerario de la web
-- ----------------------------------------------------------------------------
-- Necesita el 110 y el 111. El 112 ya no hace falta (si lo ejecutaste, no pasa
-- nada: sus notas se usan como veredicto).
--
-- Regla nueva: un sitio sale en goyokatravel.com/sitios/... si
--   (está en un plan de un itinerario con show_on_web  O  lo marcaste a mano)
--   Y no lo has quitado con web_quitar_sitio().
-- Sin marcar nada: al añadir un itinerario a la web, sus sitios salen solos.
--
-- Qué hace:
--   1. places.web_hidden: los que quites a mano no vuelven a salir solos.
--   2. ENLAZA los planes de los itinerarios de la web con su sitio
--      (itinerary_places.catalog_place_id). Hoy solo 312 de 2177 planes lo
--      están. Solo planes de itinerarios con show_on_web, sin hotel/transporte:
--        a) mismo nombre (sin tildes ni signos) a menos de 500 m, o en la
--           misma ciudad si el plan no tiene coordenadas;
--        b) si no, el ÚNICO sitio a menos de 40 m del plan.
--      Solo enlaza cuando hay un único candidato. No crea sitios ni cambia
--      nada más. Copia de lo enlazado en backup.itinerary_places_113.
--      (Esto también sirve en la app: el plan queda unido a su ficha.)
--   3. web_places(): crea los slugs que falten y devuelve los sitios con los
--      datos de la app, más en qué itinerarios de la web salen y el precio
--      del plan.
--   4. Al final, un resumen. La lista de lo que no se ha podido enlazar está
--      en la consulta del final del archivo.
-- Se puede ejecutar varias veces.
-- ============================================================================

begin;

-- 1. Sitios quitados a mano ---------------------------------------------------------
alter table public.places
  add column if not exists web_hidden boolean not null default false;

create or replace function public.web_quitar_sitio(p_nombre text, p_ciudad text)
returns int
language sql
set search_path = public
as $$
  with u as (
    update places set show_on_web = false, web_hidden = true
    where lower(name) = lower(trim(p_nombre))
      and lower(coalesce(location, '')) like lower(trim(p_ciudad)) || '%'
    returning 1
  )
  select count(*)::int from u;
$$;
revoke all on function public.web_quitar_sitio(text, text) from public, anon, authenticated;

-- Si vuelves a publicar uno con web_publicar_sitio(), deja de estar oculto.
create or replace function public.places_web_unhide()
returns trigger
language plpgsql
as $$
begin
  if new.show_on_web and not coalesce(old.show_on_web, false) then
    new.web_hidden := false;
  end if;
  return new;
end;
$$;

drop trigger if exists places_web_unhide on public.places;
create trigger places_web_unhide
  before update of show_on_web on public.places
  for each row execute function public.places_web_unhide();

-- 2. Enlazar planes de los itinerarios de la web con su sitio -------------------------
create schema if not exists backup;
create table if not exists backup.itinerary_places_113 (
  plan_id      uuid primary key,
  place_id     uuid not null,
  metodo       text not null,
  enlazado_at  timestamptz not null default now()
);

create temp table _plans on commit drop as
select ip.id,
       ip.place_name,
       ip.lat::float8 as lat,
       ip.lng::float8 as lng,
       nullif(trim(ip.geo_city), '') as city,
       yoka_slugify(ip.place_name) as full_key,
       yoka_slugify(regexp_replace(ip.place_name, '\s*[(·].*$', '')) as short_key
from itinerary_places ip
join itinerary_days d   on d.id = ip.day_id
join user_itineraries ui on ui.id = d.itinerary_id
where ui.show_on_web
  and ip.catalog_place_id is null
  and nullif(trim(ip.place_name), '') is not null
  and coalesce(ip.category, '') not in ('Transport', 'Hotel', 'Lodging', 'Accommodation');

create temp table _places on commit drop as
select p.id, p.lat, p.lng, p.location, yoka_slugify(p.name) as key
from places p;

create index on _places (key);

-- a) por nombre
create temp table _by_name on commit drop as
select pl.id as plan_id, min(c.id::text)::uuid as place_id
from _plans pl
join _places c
  on c.key in (pl.full_key, pl.short_key)
 and (
      (pl.lat is not null and c.lat is not null
       and 111320 * sqrt( power(c.lat - pl.lat, 2)
                        + power((c.lng - pl.lng) * cos(radians(pl.lat)), 2)) < 500)
   or (pl.lat is null and pl.city is not null
       and lower(coalesce(c.location, '')) like lower(pl.city) || '%')
 )
group by pl.id
having count(*) = 1;

-- b) por coordenadas: un único sitio a menos de 40 m
create temp table _by_coords on commit drop as
select pl.id as plan_id, min(c.id::text)::uuid as place_id
from _plans pl
join _places c
  on pl.lat is not null and c.lat is not null
 and abs(c.lat - pl.lat) < 0.001
 and 111320 * sqrt( power(c.lat - pl.lat, 2)
                  + power((c.lng - pl.lng) * cos(radians(pl.lat)), 2)) < 40
where not exists (select 1 from _by_name b where b.plan_id = pl.id)
group by pl.id
having count(*) = 1;

insert into backup.itinerary_places_113 (plan_id, place_id, metodo)
select plan_id, place_id, 'nombre' from _by_name
union all
select plan_id, place_id, 'coordenadas' from _by_coords
on conflict (plan_id) do nothing;

update itinerary_places ip
set catalog_place_id = x.place_id
from (select * from _by_name union all select * from _by_coords) x
where ip.id = x.plan_id
  and ip.catalog_place_id is null;

-- 3. JSON para la web (sustituye al del 111) -------------------------------------------
-- Pasa a plpgsql porque antes de devolver nada crea los slugs que falten.
drop function if exists public.web_places();

create function public.web_places()
returns jsonb
language plpgsql
volatile
security definer
set search_path = public
as $$
declare
  r      record;
  v_base text;
  v_slug text;
  v_n    int;
  v_res  jsonb;
begin
  -- Slugs de los sitios que salen por primera vez
  for r in
    select p.id, p.name, trim(split_part(coalesce(p.location, ''), ',', 1)) as city
    from places p
    where p.slug is null
      and not p.web_hidden
      and (p.show_on_web
           or exists (
             select 1
             from itinerary_places ip
             join itinerary_days d   on d.id = ip.day_id
             join user_itineraries ui on ui.id = d.itinerary_id
             where ip.catalog_place_id = p.id and ui.show_on_web))
    order by p.created_at
  loop
    v_base := yoka_slugify(r.name || ' ' || r.city);
    v_slug := v_base;
    v_n := 1;
    while exists (select 1 from places where slug = v_slug and id <> r.id) loop
      v_n := v_n + 1;
      v_slug := v_base || '-' || v_n;
    end loop;
    update places set slug = v_slug where id = r.id;
  end loop;

  with links as (
    select ip.catalog_place_id as place_id,
           ui.slug as it_slug,
           to_jsonb(ui) ->> 'title' as it_title,
           ip.price_per_person,
           ip.currency,
           ip.price_is_estimate
    from itinerary_places ip
    join itinerary_days d   on d.id = ip.day_id
    join user_itineraries ui on ui.id = d.itinerary_id
    where ui.show_on_web and ip.catalog_place_id is not null
  ),
  per_place as (
    select place_id,
           jsonb_agg(distinct jsonb_build_object('slug', it_slug, 'title', it_title)) as itineraries,
           (array_agg(price_per_person order by price_per_person)
              filter (where price_per_person is not null))[1] as price_pp,
           (array_agg(currency order by price_per_person)
              filter (where price_per_person is not null))[1] as currency,
           bool_or(coalesce(price_is_estimate, false)) as price_is_estimate
    from links
    group by place_id
  )
  select coalesce(jsonb_agg(x order by x->>'city', x->>'name'), '[]'::jsonb)
  into v_res
  from (
    select jsonb_build_object(
      'slug',        p.slug,
      'name',        p.name,
      'city',        trim(split_part(coalesce(p.location, ''), ',', 1)),
      'city_slug',   yoka_slugify(split_part(coalesce(p.location, ''), ',', 1)),
      'country',     nullif(trim(split_part(coalesce(p.location, ''), ',', 2)), ''),
      'flag',        p.country_flag,
      'category',    p.category,
      'address',     p.address,
      'lat',         p.lat,
      'lng',         p.lng,
      -- veredicto: el de la web; si no, la primera nota pública de la app
      'note',        coalesce(nullif(trim(p.web_note), ''), v.note),
      'price',       p.web_price,
      'price_pp',    pp.price_pp,
      'currency',    pp.currency,
      'price_is_estimate', pp.price_is_estimate,
      'order',       p.web_order,
      'zone',        p.web_zone,
      'rating',      coalesce(v.rating, p.avg_rating),
      'saves',       p.favorites_count,
      'itineraries', coalesce(pp.itineraries, '[]'::jsonb),
      'photo',       coalesce(p.user_photo_url, p.community_photo_url, p.stock_photo_url),
      'photo_credit',
        case when p.user_photo_url is null and p.community_photo_url is null
             then p.stock_photo_credit end,
      'photo_credit_url',
        case when p.user_photo_url is null and p.community_photo_url is null
             then p.stock_photo_credit_url end
    ) as x
    from places p
    left join per_place pp on pp.place_id = p.id
    left join lateral (
      select nullif(trim(pv.note), '') as note, pv.rating
      from place_visits pv
      where pv.place_id = p.id
        and pv.is_public
        and nullif(trim(pv.note), '') is not null
      order by pv.created_at
      limit 1
    ) v on true
    where p.slug is not null
      and not p.web_hidden
      and (p.show_on_web or pp.place_id is not null)
  ) s;

  return v_res;
end;
$$;

revoke all on function public.web_places() from public;
grant execute on function public.web_places() to anon, authenticated;

-- 4. Resumen ---------------------------------------------------------------------------
drop table if exists _resumen;
create temp table _resumen on commit preserve rows as
select 'Planes de itinerarios de la web que faltaban por enlazar' as que,
       (select count(*) from _plans) as cuantos
union all select 'Enlazados ahora por nombre',      (select count(*) from _by_name)
union all select 'Enlazados ahora por coordenadas', (select count(*) from _by_coords)
union all select 'Siguen sin enlazar',
       (select count(*) from _plans) - (select count(*) from _by_name) - (select count(*) from _by_coords);

commit;

select * from _resumen;

-- ============================================================================
-- DESPUÉS
-- ============================================================================
-- Cuántos sitios saldrían en la web y de qué ciudades:
--   select x->>'city' as ciudad, count(*) as sitios
--   from jsonb_array_elements(web_places()) x
--   group by 1 order by 2 desc;
--
-- Planes de los itinerarios de la web que siguen sin sitio (para revisarlos):
--   select ui.slug as itinerario, d.day_number as dia, ip.place_name, ip.category,
--          ip.lat, ip.lng
--   from itinerary_places ip
--   join itinerary_days d   on d.id = ip.day_id
--   join user_itineraries ui on ui.id = d.itinerary_id
--   where ui.show_on_web and ip.catalog_place_id is null
--     and coalesce(ip.category, '') not in ('Transport', 'Hotel', 'Lodging', 'Accommodation')
--   order by ui.slug, d.day_number, ip.position;
--
-- Deshacer los enlaces que hizo este archivo:
--   update itinerary_places ip set catalog_place_id = null
--   from backup.itinerary_places_113 b
--   where ip.id = b.plan_id and ip.catalog_place_id = b.place_id;
