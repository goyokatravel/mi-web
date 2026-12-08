-- ============================================================================
-- 119 · Información automática de los sitios con Geoapify (08-12-2026)
-- ============================================================================
-- Va con la Edge Function place-enrich (supabase/functions/place-enrich).
-- La función, cada vez que la llama el Cron:
--   1. pide a enrich_queue() los siguientes sitios sin revisar
--      (primero los de la web, después los nuevos de la app);
--   2. busca cada uno en Geoapify por nombre a menos de 300 m;
--   3. guarda con enrich_save(): SOLO rellena lo vacío (horario, teléfono,
--      web; dirección y coordenadas si no había). Si la dirección no
--      coincide con la que ya hay, NO la cambia: queda para revisar en
--      la vista enrich_revisar_direcciones.
-- Lo escrito a mano (web_info_set, SQL 116-118) siempre gana.
--
-- Ejecutar DESPUÉS del 115. Seguro de repetir.
-- ============================================================================

begin;

-- 1. Columnas ------------------------------------------------------------------
alter table public.places
  add column if not exists info_geo_place_id      text,         -- id de Geoapify
  add column if not exists info_auto_at           timestamptz,  -- última vez que lo miró place-enrich
  add column if not exists info_auto_status       text,         -- ok | no_match | error
  add column if not exists info_hours_raw         text,         -- horario tal cual viene de OpenStreetMap
  add column if not exists info_address_suggested text,         -- dirección de Geoapify distinta de la nuestra
  add column if not exists info_lat_suggested     double precision,
  add column if not exists info_lng_suggested     double precision;

create index if not exists places_info_auto_idx
  on public.places (info_auto_at nulls first);

-- 2. Cola ----------------------------------------------------------------------
create or replace function public.enrich_queue(p_limit int default 15)
returns table (id uuid, name text, lat double precision, lng double precision, address text)
language sql
volatile
security definer
set search_path = public
as $$
  select p.id, p.name, p.lat::double precision, p.lng::double precision, p.address
  from places p
  where p.lat is not null and p.lng is not null
    and coalesce(trim(p.name), '') <> ''
    and not coalesce(p.web_hidden, false)
    and (p.info_auto_at is null
         or (p.info_auto_status = 'error' and p.info_auto_at < now() - interval '1 day'))
  order by (p.slug is not null) desc,   -- primero los que salen en la web
           p.created_at desc             -- después los más nuevos de la app
  limit greatest(1, least(p_limit, 40))
$$;

-- 3. Guardar -------------------------------------------------------------------
create or replace function public.yoka_addr_key(p text)
returns text
language sql
immutable
as $$
  -- primera parte de la dirección (calle y número), sin tildes, sin
  -- "calle/carrer/c/" y solo letras y números: para comparar
  select regexp_replace(
           regexp_replace(
             translate(lower(split_part(coalesce(p, ''), ',', 1) || split_part(coalesce(p, ''), ',', 2)),
                       'áàâäãåéèêëíìîïóòôöõúùûüñçšžčćđ', 'aaaaaaeeeeiiiiooooouuuuncszccd'),
             '^(calle|carrer|cl|c/|avenida|avda|av|ulica|ul|via|rua|rue|street|st)\.?\s+', ''),
           '[^a-z0-9]+', '', 'g')
$$;

create or replace function public.enrich_save(p_id uuid, p jsonb)
returns text
language plpgsql
security definer
set search_path = public
as $$
declare
  r        places%rowtype;
  v_status text := coalesce(p->>'status', 'ok');
  v_filled boolean := false;
  v_review boolean := false;
  v_addr   text := nullif(trim(p->>'address'), '');
begin
  select * into r from places where id = p_id for update;
  if not found then
    return 'not_found';
  end if;

  update places set
    info_auto_at      = now(),
    info_auto_status  = v_status,
    info_geo_place_id = coalesce(nullif(p->>'place_id', ''), info_geo_place_id)
  where id = p_id;

  if v_status <> 'ok' then
    return v_status;
  end if;

  -- Horario, teléfono y web: solo si estaban vacíos
  if r.info_hours is null and jsonb_typeof(p->'hours') = 'object' then
    update places set info_hours = p->'hours' where id = p_id;
    v_filled := true;
  end if;
  if nullif(p->>'hours_raw', '') is not null then
    update places set info_hours_raw = p->>'hours_raw' where id = p_id;
  end if;
  if r.info_phone is null and nullif(p->>'phone', '') is not null then
    update places set info_phone = p->>'phone' where id = p_id;
    v_filled := true;
  end if;
  if r.info_website is null and nullif(p->>'website', '') is not null then
    update places set info_website = p->>'website' where id = p_id;
    v_filled := true;
  end if;

  -- Dirección: si no había, se pone; si había otra distinta, queda para revisar
  if v_addr is not null then
    if coalesce(trim(r.address), '') = '' then
      update places set address = v_addr where id = p_id;
    elsif yoka_addr_key(r.address) <> yoka_addr_key(v_addr)
          and r.info_checked_at is null then          -- las revisadas a mano no se tocan
      update places set
        info_address_suggested = v_addr,
        info_lat_suggested     = (p->>'lat')::double precision,
        info_lng_suggested     = (p->>'lng')::double precision
      where id = p_id;
      v_review := true;
    end if;
  end if;

  if v_filled then
    update places set
      info_checked_at = coalesce(info_checked_at, current_date),
      info_sources    = (select array_agg(distinct x)
                         from unnest(coalesce(info_sources, '{}') || array['geoapify']) x)
    where id = p_id;
  end if;

  return case when v_review then 'ok_revisar' else 'ok' end;
end;
$$;

revoke all on function public.enrich_queue(int)        from public, anon, authenticated;
revoke all on function public.enrich_save(uuid, jsonb) from public, anon, authenticated;

-- 4. Revisar direcciones -------------------------------------------------------
create or replace view public.enrich_revisar_direcciones as
select p.slug, p.name, p.location,
       p.address                as direccion_app,
       p.info_address_suggested as direccion_geoapify,
       round((6371000 * 2 * asin(sqrt(
         power(sin(radians(p.info_lat_suggested - p.lat) / 2), 2) +
         cos(radians(p.lat)) * cos(radians(p.info_lat_suggested)) *
         power(sin(radians(p.info_lng_suggested - p.lng) / 2), 2))))::numeric) as metros_de_diferencia
from places p
where p.info_address_suggested is not null
order by p.location, p.name;

revoke all on public.enrich_revisar_direcciones from public, anon, authenticated;

-- Aceptar la dirección (y coordenadas) de Geoapify para un sitio:
--   select enrich_aceptar_direccion('bodega-de-la-ardosa-madrid');
-- Descartarla:
--   select enrich_descartar_direccion('bodega-de-la-ardosa-madrid');
create or replace function public.enrich_aceptar_direccion(p_slug text)
returns text
language sql
security definer
set search_path = public
as $$
  update places set
    address = info_address_suggested,
    lat = coalesce(info_lat_suggested, lat),
    lng = coalesce(info_lng_suggested, lng),
    info_address_suggested = null, info_lat_suggested = null, info_lng_suggested = null
  where slug = p_slug and info_address_suggested is not null
  returning 'ok: ' || slug || ' → ' || address
$$;

create or replace function public.enrich_descartar_direccion(p_slug text)
returns text
language sql
security definer
set search_path = public
as $$
  update places set info_address_suggested = null, info_lat_suggested = null, info_lng_suggested = null
  where slug = p_slug
  returning 'descartada: ' || slug
$$;

revoke all on function public.enrich_aceptar_direccion(text)   from public, anon, authenticated;
revoke all on function public.enrich_descartar_direccion(text) from public, anon, authenticated;

-- 5. web_places(): añade info.osm (para poner «Datos © OpenStreetMap» en la ficha) -------------------------------------------------------------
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
    where p.slug is null and web_place_eligible(p.id)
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
  ),
  elig as (
    select p.id from places p where p.slug is not null and web_place_eligible(p.id)
  )
  select coalesce(jsonb_agg(x order by x->>'city', x->>'name'), '[]'::jsonb)
  into v_res
  from (
    select jsonb_build_object(
      'slug',        p.slug,
      'name',        p.name,
      'city',        coalesce(dc.city_label, trim(split_part(coalesce(p.location, ''), ',', 1))),
      'city_slug',   yoka_slugify(coalesce(dc.city_label, split_part(coalesce(p.location, ''), ',', 1))),
      'country',     nullif(trim(split_part(coalesce(p.location, ''), ',', 2)), ''),
      'country_slug', yoka_slugify(split_part(coalesce(p.location, ''), ',', 2)),
      'destino',     coalesce(dc.destino, dc.city_label, trim(split_part(coalesce(p.location, ''), ',', 1))),
      'destino_slug', yoka_slugify(coalesce(dc.destino, dc.city_label, split_part(coalesce(p.location, ''), ',', 1))),
      'flag',        p.country_flag,
      'category',    p.category,
      'address',     p.address,
      'lat',         p.lat,
      'lng',         p.lng,
      'note',        coalesce(nullif(trim(p.web_note), ''), v.note),
      'price',       p.web_price,
      'price_pp',    pp.price_pp,
      'currency',    pp.currency,
      'price_is_estimate', pp.price_is_estimate,
      'order',       p.web_order,
      'zone',        p.web_zone,
      'rating',      p.avg_rating,
      'ratings_count', coalesce(p.ratings_count, 0),
      'saves',       p.favorites_count,
      'itineraries', coalesce(pp.itineraries, '[]'::jsonb),
      'photo',       coalesce(p.user_photo_url, p.community_photo_url, p.stock_photo_url),
      'photo_credit',
        case when p.user_photo_url is null and p.community_photo_url is null
             then p.stock_photo_credit end,
      'photo_credit_url',
        case when p.user_photo_url is null and p.community_photo_url is null
             then p.stock_photo_credit_url end,
      -- Galería: foto del autor y después las de la comunidad (máx. 12)
      'photos', (
        select coalesce(jsonb_agg(u), '[]'::jsonb) from (
          select p.user_photo_url as u where p.user_photo_url is not null
          union all
          (select ph.url from place_photos ph
            where ph.place_id = p.id and ph.url is distinct from p.user_photo_url
            order by ph.created_at limit 12)
        ) g),
      -- Opiniones públicas: solo el nombre de pila
      'reviews', (
        select coalesce(jsonb_agg(jsonb_build_object(
                 'name',   split_part(trim(coalesce(pv.display_name, '')), ' ', 1),
                 'color',  to_jsonb(pv) ->> 'avatar_color',
                 'rating', pv.rating,
                 'note',   trim(pv.note),
                 'date',   to_char(pv.created_at, 'YYYY-MM')
               ) order by pv.created_at desc), '[]'::jsonb)
        from (
          select * from place_visits pv
          where pv.place_id = p.id and pv.is_public
            and nullif(trim(pv.note), '') is not null
          order by pv.created_at desc
          limit 6
        ) pv),
      'reviews_count', (
        select count(*) from place_visits pv
        where pv.place_id = p.id and pv.is_public and nullif(trim(pv.note), '') is not null),
      'info', case when p.info_checked_at is null then null else jsonb_strip_nulls(jsonb_build_object(
        'hours',       p.info_hours,
        'hours_note',  p.info_hours_note,
        'phone',       p.info_phone,
        'website',     p.info_website,
        'price_level', p.info_price_level,
        'price_range', p.info_price_range,
        'transit',     p.info_transit,
        'about',       p.info_about,
        'about_en',    p.info_about_en,
        'tips',        to_jsonb(p.info_tips),
        'tips_en',     to_jsonb(p.info_tips_en),
        'since',       p.info_since,
        'checked',     p.info_checked_at,
        'osm',         coalesce(p.info_sources @> array['geoapify'], false)
      )) end
    ) as x
    from elig
    join places p on p.id = elig.id
    left join per_place pp on pp.place_id = p.id
    left join web_destinos dc
      on lower(dc.city) = lower(trim(split_part(coalesce(p.location, ''), ',', 1)))
    left join lateral (
      select nullif(trim(pv.note), '') as note
      from place_visits pv
      where pv.place_id = p.id
        and pv.is_public
        and nullif(trim(pv.note), '') is not null
      order by pv.created_at
      limit 1
    ) v on true
  ) s;

  return v_res;
end;
$$;

revoke all on function public.web_places() from public;
grant execute on function public.web_places() to anon, authenticated;

commit;

-- ============================================================================
-- DESPUÉS
-- ============================================================================
-- Cómo va (cuántos sitios ha mirado y qué encontró):
--   select info_auto_status, count(*) from places group by 1 order by 2 desc;
--
-- Cuántos de los de la web tienen ya horario / teléfono / web:
--   select count(*) filter (where info_hours is not null)   as con_horario,
--          count(*) filter (where info_phone is not null)   as con_telefono,
--          count(*) filter (where info_website is not null) as con_web,
--          count(*) as total
--   from places where slug is not null;
--
-- Direcciones para revisar:
--   select * from enrich_revisar_direcciones;
