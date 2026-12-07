-- ============================================================================
-- 112_madrid_notas_web.sql · YOKA · Notas y barrios de Madrid para la web
-- ----------------------------------------------------------------------------
-- Necesita el 110 y el 111.
-- Contexto: en Supabase hay 124 sitios de Madrid pero casi ninguno tiene
-- publicación con nota. Las notas buenas están en el doc demo-madrid.md.
-- Qué hace:
--   1. web_publicar_ciudad() ahora también publica los sitios que tengan
--      veredicto propio para la web (web_note), no solo los que tienen nota
--      pública en la app.
--   2. Copia a web_note y web_zone la nota y el barrio de los 42 sitios del doc
--      (+ Takos al Pastor). Busca cada sitio por su nombre dentro de Madrid;
--      solo escribe si encuentra UNO. No pisa un veredicto o barrio que ya
--      tuviera.
--   3. Al final enseña una tabla: qué sitio del doc se ha encontrado y cuál no.
-- Se puede ejecutar varias veces. No publica nada: eso lo hace luego
--   select web_publicar_ciudad('Madrid');
-- ============================================================================

begin;

-- 1. Publicar ciudad: nota pública en la app O veredicto de la web -------------------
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
      and (
        nullif(trim(p.web_note), '') is not null
        or exists (
          select 1 from place_visits pv
          where pv.place_id = p.id
            and pv.is_public
            and nullif(trim(pv.note), '') is not null
        )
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

-- 2. Notas del doc ------------------------------------------------------------------
create temp table _madrid (nombre text, zona text, nota text) on commit drop;

insert into _madrid (nombre, zona, nota) values
  ('Plaza Mayor', 'Austrias', 'Entra por el Arco de Cuchilleros. Mejor de mañana, sin terrazas llenas.'),
  ('Palacio Real', 'Austrias', 'Compra la entrada online. El cambio de guardia es los miércoles y sábados.'),
  ('Catedral de la Almudena', 'Austrias', 'Justo enfrente del Palacio. Sube a la cúpula por las vistas.'),
  ('Templo de Debod', 'Plaza de España', 'EL atardecer de Madrid. Llega 30 min antes, se llena.'),
  ('Puerta del Sol', 'Centro', 'Foto con el Oso y el Madroño y el kilómetro cero. No te quedes mucho.'),
  ('Edificio Metrópolis', 'Gran Vía', 'La foto típica del principio de Gran Vía. Mejor al anochecer.'),
  ('Azotea del Círculo de Bellas Artes', 'Gran Vía', 'Entrada barata y las mejores vistas del centro. Tómate algo arriba.'),
  ('Palacio de Cibeles (mirador)', 'Cibeles', 'Mirador en lo alto del Ayuntamiento, muy poca gente lo conoce.'),
  ('Puerta de Alcalá', 'Retiro', 'Al lado de la entrada del Retiro, combínalos.'),
  ('Plaza de España', 'Plaza de España', 'Reformada, con zona verde. Paso de camino a Debod.'),
  ('Barrio de las Letras (calle Huertas)', 'Letras', 'Busca las frases de escritores en el suelo. Ambientazo por la noche.'),
  ('Cava Baja', 'La Latina', 'Calle entera de tabernas. Ideal para ir de tapas saltando de bar en bar.'),
  ('El Rastro', 'La Latina', 'Solo domingos y festivos por la mañana. Cuidado con el móvil.'),
  ('Plaza del Dos de Mayo', 'Malasaña', 'El corazón de Malasaña. Tiendas vintage alrededor.'),
  ('Estadio Santiago Bernabéu', 'Chamartín', 'El tour merece la pena aunque no seas del Madrid.'),
  ('Matadero Madrid', 'Arganzuela', 'Antiguo matadero convertido en centro cultural. Mira la agenda.'),
  ('Museo del Prado', 'Paseo del Prado', 'Gratis las últimas 2 h (lun–sáb 18–20, dom 17–19). Ve directa a Velázquez y El Bosco.'),
  ('Museo Reina Sofía', 'Atocha', 'El Guernica en persona impresiona. Mira el horario gratuito.'),
  ('Museo Thyssen-Bornemisza', 'Paseo del Prado', 'El más manejable de los tres grandes. Muy bueno si llueve.'),
  ('Museo Sorolla', 'Chamberí', 'Casa del pintor con jardín andaluz. Pequeñito y precioso.'),
  ('CaixaForum Madrid', 'Paseo del Prado', 'Fíjate en el jardín vertical de fuera. Expos temporales gratis o casi.'),
  ('Estanque del Retiro', 'Retiro', 'Alquila una barca, es un clásico por algo.'),
  ('Real Jardín Botánico', 'Paseo del Prado', 'Paz total al salir del Prado. Entrada muy barata.'),
  ('Madrid Río', 'Arganzuela', 'Paseo junto al Manzanares. Genial en bici o al atardecer.'),
  ('Parque del Oeste · Rosaleda', 'Moncloa', 'La rosaleda en mayo–junio es una pasada.'),
  ('Chocolatería San Ginés', 'Centro', 'Churros con chocolate, abierta casi siempre. Pide porras.'),
  ('Mercado de San Miguel', 'Austrias', 'Caro pero bonito. Para un vermut y un par de pinchos, no para comer.'),
  ('Sobrino de Botín', 'La Latina', 'El restaurante más antiguo del mundo. Cochinillo. Reserva.'),
  ('Casa Lucio', 'La Latina', 'Huevos rotos míticos. Reserva sí o sí.'),
  ('Casa Labra', 'Centro', 'Tajada de bacalao y croqueta de pie en la barra. Barato y auténtico.'),
  ('El Brillante', 'Atocha', 'Bocadillo de calamares al salir del Reina Sofía.'),
  ('Casa Alberto', 'Letras', 'Taberna de 1827. Callos y rabo de toro. Vermut de grifo.'),
  ('Taberna La Bola', 'Austrias', 'Cocido madrileño en puchero de barro. Perfecto después del Palacio.'),
  ('Lhardy', 'Centro', 'Entra a la tienda de abajo y tómate un consomé del samovar.'),
  ('Bodega de la Ardosa', 'Malasaña', 'Una de las mejores tortillas de Madrid. Agáchate para entrar a la barra de atrás.'),
  ('Casa Dani', 'Salamanca', 'Tortilla de premio dentro del Mercado de la Paz. Ve pronto.'),
  ('Mercado de San Antón', 'Chueca', 'Puestos abajo y terraza arriba para un vermut.'),
  ('Mercado de San Fernando', 'Lavapiés', 'Mercado de barrio con puestos de comida y ambiente joven.'),
  ('Café Comercial', 'Bilbao', 'Café clásico de 1887, perfecto para desayunar sin prisa.'),
  ('Toma Café', 'Malasaña', 'De los pioneros del café de especialidad en Madrid.'),
  ('La Venencia', 'Letras', 'Solo jerez, no se hacen fotos y no se deja propina. Una joya.'),
  ('Corral de la Morería', 'Austrias', 'Tablao flamenco histórico. Reserva el espectáculo con antelación.'),
  ('Takos al Pastor', 'Sol · Callao', 'Tacos al pastor de verdad en pleno centro y a precio de risa. Hay cola, pero va rápido.');

-- Busca cada nombre entre los sitios de Madrid comparando sin tildes ni signos:
-- primero el nombre completo; si no, el nombre sin lo de entre paréntesis
-- o detrás de "·" (p. ej. "Palacio de Cibeles"), también como inicio del nombre.
create temp table _match on commit drop as
select
  m.nombre,
  m.zona,
  m.nota,
  c.ids,
  c.nombres,
  coalesce(array_length(c.ids, 1), 0) as n
from _madrid m
left join lateral (
  with k as (
    select yoka_slugify(m.nombre) as full_key,
           yoka_slugify(regexp_replace(m.nombre, '\s*[(·].*$', '')) as short_key
  ),
  exact as (
    select p.id, p.name
    from places p, k
    where p.location ilike 'Madrid%'
      and yoka_slugify(p.name) = k.full_key
  ),
  loose as (
    select p.id, p.name
    from places p, k
    where p.location ilike 'Madrid%'
      and (yoka_slugify(p.name) = k.short_key
           or yoka_slugify(p.name) like k.short_key || '-%')
  )
  select array_agg(id) as ids, string_agg(name, ' | ') as nombres
  from (
    select * from exact
    union all
    select * from loose where not exists (select 1 from exact)
  ) x
) c on true;

update places p set
  web_note = coalesce(nullif(trim(p.web_note), ''), mt.nota),
  web_zone = coalesce(nullif(trim(p.web_zone), ''), mt.zona)
from _match mt
where mt.n = 1
  and p.id = mt.ids[1];

-- 3. Resultado (es lo que verás en el SQL Editor) ------------------------------------
drop table if exists _resultado;
create temp table _resultado on commit preserve rows as
select
  nombre as en_el_doc,
  case n when 0 then '❌ NO ENCONTRADO'
         when 1 then '✅ ' || nombres
         else '⚠️ VARIOS: ' || nombres end as en_supabase
from _match
order by n <> 1 desc, nombre;

commit;

select * from _resultado;
