-- ============================================================================
-- 115 · Ficha completa de los sitios en la web (08-12-2026)
-- ============================================================================
-- Qué cambia:
--   1. Salen en la web los sitios que tengan AL MENOS UNA de estas cosas:
--        · foto propia (del autor o de la comunidad; Unsplash no cuenta)
--        · una review (nota pública en place_visits o una valoración con estrellas)
--        · estar en un itinerario de la web (como hasta ahora)
--      Siguen saliendo los marcados a mano (show_on_web) y no salen los quitados
--      con web_quitar_sitio() (web_hidden).
--   2. Columnas info_* en places con lo recopilado de internet (horario,
--      teléfono, web, precio aproximado, descripción, qué pedir, metro…).
--      Se rellenan con web_info_set() (archivos 116_info_<destino>.sql).
--   3. web_places() devuelve además: info, fotos (autor + comunidad),
--      opiniones públicas (nombre de pila, estrellas, comentario, fecha),
--      número de valoraciones y nota media.
--
-- Seguro de ejecutar varias veces. Se ejecuta entero en el SQL Editor.
-- ============================================================================

begin;

-- 1. Columnas con la información de internet ---------------------------------
alter table public.places
  add column if not exists info_hours       jsonb,     -- {"mo":[["09:00","02:00"]],"tu":[],...}; [] = cerrado; sin la clave = no se sabe
  add column if not exists info_hours_note  text,      -- "Cerrado en agosto", "Última entrada 45 min antes"
  add column if not exists info_phone       text,      -- formato internacional: +34 915 21 49 79
  add column if not exists info_website     text,      -- web oficial
  add column if not exists info_price_level smallint,  -- 1 a 4 (€ a €€€€); null = no aplica / no se sabe
  add column if not exists info_price_range text,      -- "10–25 € por persona", "Entrada 15 €", "Gratis"
  add column if not exists info_transit     text,      -- "Metro Tribunal (L1, L10)"
  add column if not exists info_about       text,      -- 2-3 frases con nuestras palabras
  add column if not exists info_about_en    text,
  add column if not exists info_tips        text[],    -- etiquetas: "Qué pedir: tortilla", "Curioso: …"
  add column if not exists info_tips_en     text[],
  add column if not exists info_since       text,      -- "Desde 1892"
  add column if not exists info_checked_at  date,      -- cuándo se revisó
  add column if not exists info_sources     text[];    -- de dónde salió (no se enseña en la web)

-- 2. Guardar la información de un sitio (por slug) ----------------------------
-- p: {"hours":{...},"hours_note":"","phone":"","website":"","price_level":1,
--     "price_range":"","transit":"","about":"","about_en":"","tips":[],"tips_en":[],
--     "since":"","sources":[],
--     "address":"","lat":0,"lng":0}   ← address/lat/lng solo si hay que CORREGIR la de la app
-- Lo que no venga en p no se toca. Devuelve un texto con lo que hizo.
create or replace function public.web_info_set(p_slug text, p jsonb)
returns text
language plpgsql
set search_path = public
as $$
declare
  v_id   uuid;
  v_old  text;
  v_msg  text := '';
begin
  select id, address into v_id, v_old from places where slug = p_slug;
  if v_id is null then
    return 'NO ENCONTRADO: ' || p_slug;
  end if;

  update places set
    info_hours       = case when p ? 'hours'       then p->'hours'                          else info_hours end,
    info_hours_note  = case when p ? 'hours_note'  then nullif(p->>'hours_note', '')        else info_hours_note end,
    info_phone       = case when p ? 'phone'       then nullif(p->>'phone', '')             else info_phone end,
    info_website     = case when p ? 'website'     then nullif(p->>'website', '')           else info_website end,
    info_price_level = case when p ? 'price_level' then (p->>'price_level')::smallint       else info_price_level end,
    info_price_range = case when p ? 'price_range' then nullif(p->>'price_range', '')       else info_price_range end,
    info_transit     = case when p ? 'transit'     then nullif(p->>'transit', '')           else info_transit end,
    info_about       = case when p ? 'about'       then nullif(p->>'about', '')             else info_about end,
    info_about_en    = case when p ? 'about_en'    then nullif(p->>'about_en', '')          else info_about_en end,
    info_tips        = case when p ? 'tips'        then array(select jsonb_array_elements_text(p->'tips'))    else info_tips end,
    info_tips_en     = case when p ? 'tips_en'     then array(select jsonb_array_elements_text(p->'tips_en')) else info_tips_en end,
    info_since       = case when p ? 'since'       then nullif(p->>'since', '')             else info_since end,
    info_sources     = case when p ? 'sources'     then array(select jsonb_array_elements_text(p->'sources')) else info_sources end,
    info_checked_at  = current_date
  where id = v_id;

  -- Corrección de dirección / ubicación (también cambia en la app, a propósito)
  if p ? 'address' and coalesce(p->>'address', '') <> '' and p->>'address' is distinct from v_old then
    update places set address = p->>'address' where id = v_id;
    v_msg := v_msg || ' · dirección: «' || coalesce(v_old, '—') || '» → «' || (p->>'address') || '»';
  end if;
  if p ? 'lat' and p ? 'lng' then
    update places set lat = (p->>'lat')::double precision, lng = (p->>'lng')::double precision where id = v_id;
    v_msg := v_msg || ' · ubicación corregida';
  end if;

  return 'ok: ' || p_slug || v_msg;
end;
$$;

revoke all on function public.web_info_set(text, jsonb) from public, anon, authenticated;

-- 3. ¿Sale en la web? ---------------------------------------------------------
create or replace function public.web_place_eligible(p_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1 from places p
    where p.id = p_id
      and not coalesce(p.web_hidden, false)
      and (
        p.show_on_web
        or p.user_photo_url is not null
        or p.community_photo_url is not null
        or exists (select 1 from place_photos ph where ph.place_id = p.id)
        or exists (select 1 from place_visits pv
                   where pv.place_id = p.id and pv.is_public
                     and (nullif(trim(pv.note), '') is not null or pv.rating is not null))
        or exists (select 1 from place_ratings pr where pr.place_id = p.id)
        or exists (select 1
                   from itinerary_places ip
                   join itinerary_days d    on d.id = ip.day_id
                   join user_itineraries ui on ui.id = d.itinerary_id
                   where ip.catalog_place_id = p.id and ui.show_on_web)
      )
  )
$$;

revoke all on function public.web_place_eligible(uuid) from public, anon, authenticated;

-- 4. web_places() -------------------------------------------------------------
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
        'checked',     p.info_checked_at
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
-- Cuántos sitios salen ahora y cuántos tienen ya la información de internet:
--   select count(*) as sitios,
--          count(*) filter (where x->'info' is not null) as con_info
--   from jsonb_array_elements(web_places()) x;
--
-- Por destino, los que faltan por rellenar (para preparar los 116_info_*.sql):
--   select x->>'destino' as destino, count(*) as faltan
--   from jsonb_array_elements(web_places()) x
--   where x->'info' is null
--   group by 1 order by 2 desc;
