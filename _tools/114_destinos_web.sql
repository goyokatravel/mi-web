-- ============================================================================
-- 114_destinos_web.sql · YOKA · Destinos de la web (/sitios/<destino>)
-- ----------------------------------------------------------------------------
-- Necesita el 113.
-- Las páginas de la web se agrupan por DESTINO, como los itinerarios:
-- /sitios/tenerife lleva Teide, Masca, Garachico…; /sitios/lisboa lleva Sintra.
-- Una ciudad que no esté en esta tabla es su propio destino (Madrid, Roma…).
--
-- Tabla web_destinos (solo para la web; la app no la usa):
--   city        = la ciudad tal como sale en el sitio (lo de antes de la coma
--                 en places.location)
--   destino     = la página donde sale ("Tenerife")
--   city_label  = opcional, nombre que se enseña en vez de city
--                 ("New York" -> "Nueva York")
-- Para un destino nuevo: insert into web_destinos values ('Ciudad', 'Destino', null);
--
-- web_places() devuelve además: destino, destino_slug, country_slug.
-- La regla de cuántos sitios hacen falta para tener página la pone el script
-- de la web (6), no la base de datos.
-- Se puede ejecutar varias veces: rehace la tabla entera.
-- ============================================================================

begin;

create table if not exists public.web_destinos (
  city       text primary key,
  destino    text not null,
  city_label text
);

-- Nadie de fuera la lee ni la toca: solo web_places() (security definer).
alter table public.web_destinos enable row level security;
revoke all on table public.web_destinos from anon, authenticated;

truncate public.web_destinos;

insert into public.web_destinos (city, destino, city_label) values
  ('Teide', 'Tenerife', null),
  ('Anaga', 'Tenerife', null),
  ('Masca', 'Tenerife', null),
  ('Garachico', 'Tenerife', null),
  ('La Orotava', 'Tenerife', null),
  ('La Laguna', 'Tenerife', null),
  ('Los Gigantes', 'Tenerife', null),
  ('Taganana', 'Tenerife', null),
  ('Bajamar', 'Tenerife', null),
  ('La Matanza', 'Tenerife', null),
  ('Palma', 'Mallorca', null),
  ('Deià', 'Mallorca', null),
  ('Sóller', 'Mallorca', null),
  ('Valldemossa', 'Mallorca', null),
  ('Santanyí', 'Mallorca', null),
  ('Campos', 'Mallorca', null),
  ('Menorca', 'Menorca', null),
  ('Ciutadella', 'Menorca', null),
  ('Maó', 'Menorca', null),
  ('Es Castell', 'Menorca', null),
  ('Es Mercadal', 'Menorca', null),
  ('Fornells', 'Menorca', null),
  ('Ibiza', 'Ibiza y Formentera', null),
  ('Sant Josep de sa Talaia', 'Ibiza y Formentera', null),
  ('Sant Antoni de Portmany', 'Ibiza y Formentera', null),
  ('Sant Joan de Labritja', 'Ibiza y Formentera', null),
  ('Sant Carles de Peralta', 'Ibiza y Formentera', null),
  ('Formentera', 'Ibiza y Formentera', null),
  ('Santander', 'Cantabria', null),
  ('Liébana', 'Cantabria', null),
  ('Potes', 'Cantabria', null),
  ('Comillas', 'Cantabria', null),
  ('Santillana del Mar', 'Cantabria', null),
  ('San Vicente de la Barquera', 'Cantabria', null),
  ('Liencres', 'Cantabria', null),
  ('Rionansa', 'Cantabria', null),
  ('Caviedes', 'Cantabria', null),
  ('Cangas de Onís', 'Asturias', null),
  ('Llanes', 'Asturias', null),
  ('Cabrales', 'Asturias', null),
  ('Ribadesella', 'Asturias', null),
  ('Santiago de Compostela', 'Galicia', null),
  ('Vigo', 'Galicia', null),
  ('Rías Baixas', 'Galicia', null),
  ('Cambados', 'Galicia', null),
  ('Combarro', 'Galicia', null),
  ('Pontevedra', 'Galicia', null),
  ('Fisterra', 'Galicia', null),
  ('Muxía', 'Galicia', null),
  ('Carnota', 'Galicia', null),
  ('Costa da Morte', 'Galicia', null),
  ('Bermeo', 'Bilbao', null),
  ('Mundaka', 'Bilbao', null),
  ('Elantxobe', 'Bilbao', null),
  ('Sopela', 'Bilbao', null),
  ('Bizkaia', 'Bilbao', null),
  ('Hondarribia', 'San Sebastián', null),
  ('Pasaia', 'San Sebastián', null),
  ('Estrasburgo', 'Estrasburgo y Alsacia', null),
  ('Colmar', 'Estrasburgo y Alsacia', null),
  ('Eguisheim', 'Estrasburgo y Alsacia', null),
  ('Riquewihr', 'Estrasburgo y Alsacia', null),
  ('Füssen', 'Múnich', null),
  ('Humlebæk', 'Copenhague', null),
  ('Zaandam', 'Ámsterdam', null),
  ('Wieliczka', 'Cracovia', null),
  ('Sintra', 'Lisboa', null),
  ('Vila Nova de Gaia', 'Oporto', null),
  ('Matosinhos', 'Oporto', null),
  ('Pinhão', 'Oporto', null),
  ('Howth', 'Dublín', null),
  ('Sunión', 'Atenas', null),
  ('Santorini', 'Cícladas', null),
  ('Naxos', 'Cícladas', null),
  ('Palermo', 'Sicilia', null),
  ('Siracusa', 'Sicilia', null),
  ('Noto', 'Sicilia', null),
  ('Agrigento', 'Sicilia', null),
  ('Taormina', 'Sicilia', null),
  ('Castelmola', 'Sicilia', null),
  ('Catania', 'Sicilia', null),
  ('Etna', 'Sicilia', null),
  ('Marzamemi', 'Sicilia', null),
  ('Modica', 'Sicilia', null),
  ('Monreale', 'Sicilia', null),
  ('Ragusa', 'Sicilia', null),
  ('Florencia', 'Florencia y Toscana', null),
  ('Val d''Orcia', 'Florencia y Toscana', null),
  ('San Gimignano', 'Florencia y Toscana', null),
  ('Siena', 'Florencia y Toscana', null),
  ('Nápoles', 'Nápoles y Costa Amalfitana', null),
  ('Costa Amalfitana', 'Nápoles y Costa Amalfitana', null),
  ('Ravello', 'Nápoles y Costa Amalfitana', null),
  ('Amalfi', 'Nápoles y Costa Amalfitana', null),
  ('Positano', 'Nápoles y Costa Amalfitana', null),
  ('Praiano', 'Nápoles y Costa Amalfitana', null),
  ('Herculano', 'Nápoles y Costa Amalfitana', null),
  ('Pompeya', 'Nápoles y Costa Amalfitana', null),
  ('Burano', 'Venecia', null),
  ('Torcello', 'Venecia', null),
  ('Split', 'Croacia', null),
  ('Hvar', 'Croacia', null),
  ('Dubrovnik', 'Croacia', null),
  ('Krka', 'Croacia', null),
  ('Ston', 'Croacia', null),
  ('Mali Ston', 'Croacia', null),
  ('Trogir', 'Croacia', null),
  ('Reikiavik', 'Islandia', null),
  ('Círculo Dorado', 'Islandia', null),
  ('Costa sur', 'Islandia', null),
  ('Jökulsárlón', 'Islandia', null),
  ('Höfn', 'Islandia', null),
  ('Vík', 'Islandia', null),
  ('Grindavík', 'Islandia', null),
  ('Kirkjubæjarklaustur', 'Islandia', null),
  ('Skaftafell', 'Islandia', null),
  ('Bruselas', 'Bruselas y Brujas', null),
  ('Brujas', 'Bruselas y Brujas', null),
  ('New York', 'Nueva York', 'Nueva York'),
  ('Bariloche', 'Patagonia argentina', null),
  ('El Calafate', 'Patagonia argentina', null),
  ('El Chaltén', 'Patagonia argentina', null),
  ('Torres del Paine', 'Patagonia chilena', null),
  ('Puerto Natales', 'Patagonia chilena', null),
  ('Puerto Varas', 'Patagonia chilena', null),
  ('Puerto Iguazú', 'Cataratas del Iguazú', null),
  ('Foz do Iguaçu', 'Cataratas del Iguazú', null),
  ('Valparaíso', 'Santiago de Chile', null),
  ('Pirque', 'Santiago de Chile', null),
  ('San Pedro de Atacama', 'Desierto de Atacama', null),
  ('Teotihuacán', 'Ciudad de México', null),
  ('Mitla', 'Oaxaca', null),
  ('San Lorenzo Albarradas', 'Oaxaca', null),
  ('Santa María del Tule', 'Oaxaca', null),
  ('Santiago Matatlán', 'Oaxaca', null),
  ('Tulum', 'Yucatán y Riviera Maya', null),
  ('Chichén Itzá', 'Yucatán y Riviera Maya', null),
  ('Akumal', 'Yucatán y Riviera Maya', null),
  ('Valladolid', 'Yucatán y Riviera Maya', null),
  ('Cusco', 'Cusco y Valle Sagrado', null),
  ('Machu Picchu', 'Cusco y Valle Sagrado', null),
  ('Maras', 'Cusco y Valle Sagrado', null),
  ('Aguas Calientes', 'Cusco y Valle Sagrado', null),
  ('Chinchero', 'Cusco y Valle Sagrado', null),
  ('Ollantaytambo', 'Cusco y Valle Sagrado', null),
  ('Pisac', 'Cusco y Valle Sagrado', null),
  ('Marrakech', 'Marrakech y el desierto', null),
  ('Ait Ben Haddou', 'Marrakech y el desierto', null),
  ('Alto Atlas', 'Marrakech y el desierto', null),
  ('Ouarzazate', 'Marrakech y el desierto', null),
  ('Kelaat M''Gouna', 'Marrakech y el desierto', null),
  ('Tinghir', 'Marrakech y el desierto', null),
  ('Merzouga', 'Marrakech y el desierto', null),
  ('Rissani', 'Marrakech y el desierto', null),
  ('Azrou', 'Fez', null),
  ('Ifrane', 'Fez', null),
  ('Tánger', 'Tánger y Chefchaouen', null),
  ('Chefchaouen', 'Tánger y Chefchaouen', null),
  ('Fujikawaguchiko', 'Tokio', null),
  ('Nara', 'Kioto', null),
  ('Osaka', 'Osaka e Hiroshima', null),
  ('Hiroshima', 'Osaka e Hiroshima', null),
  ('Miyajima', 'Osaka e Hiroshima', null),
  ('Zhujiajiao', 'Shanghái', null),
  ('Leshan', 'Chengdu', null),
  ('Yangshuo', 'Guilin y Yangshuo', null),
  ('Longsheng', 'Guilin y Yangshuo', null),
  ('Samut Songkhram', 'Bangkok', null),
  ('Mae Taeng', 'Chiang Mai', null),
  ('Krabi', 'Krabi y Phi Phi', null),
  ('Ko Phi Phi', 'Krabi y Phi Phi', null),
  ('Ha Long', 'Ha Long y Ninh Binh', null),
  ('Ninh Binh', 'Ha Long y Ninh Binh', null),
  ('Ho Chi Minh', 'Ho Chi Minh y el Mekong', null),
  ('Ben Tre', 'Ho Chi Minh y el Mekong', null),
  ('Cu Chi', 'Ho Chi Minh y el Mekong', null),
  ('Da Nang', 'Hoi An', null),
  ('Duy Xuyên', 'Hoi An', null),
  ('Santiago', 'Santiago de Chile', 'Santiago de Chile');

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
      'city',        coalesce(dc.city_label, trim(split_part(coalesce(p.location, ''), ',', 1))),
      'city_slug',   yoka_slugify(coalesce(dc.city_label, split_part(coalesce(p.location, ''), ',', 1))),
      'country',     nullif(trim(split_part(coalesce(p.location, ''), ',', 2)), ''),
      'country_slug', yoka_slugify(split_part(coalesce(p.location, ''), ',', 2)),
      -- destino = página /sitios/<destino_slug>; si la ciudad no está en web_destinos, la propia ciudad
      'destino',     coalesce(dc.destino, dc.city_label, trim(split_part(coalesce(p.location, ''), ',', 1))),
      'destino_slug', yoka_slugify(coalesce(dc.destino, dc.city_label, split_part(coalesce(p.location, ''), ',', 1))),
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
    left join web_destinos dc
      on lower(dc.city) = lower(trim(split_part(coalesce(p.location, ''), ',', 1)))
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

commit;

-- ============================================================================
-- DESPUÉS
-- ============================================================================
-- Destinos y cuántos sitios tiene cada uno (página propia si tiene 6 o más):
--   select x->>'country' as pais, x->>'destino' as destino, count(*) as sitios
--   from jsonb_array_elements(web_places()) x
--   group by 1, 2 order by 3 desc
--   limit 300;
