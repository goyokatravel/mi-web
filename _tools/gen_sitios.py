"""Genera las páginas de sitios de goyokatravel.com a partir de los datos de la app.

Entrada: _tools/data/web_places.json (lo que devuelve la función web_places() de Supabase,
         SQL 110–114: los sitios de los itinerarios de la web y los marcados a mano)
Salida:  sitios/<slug>.html          ficha de cada sitio
         sitios/<destino>.html       página de cada destino con MIN_DESTINO sitios o más
         sitios/index.html           todos los destinos, por país
         sitios/sitios.css
         y las entradas de /sitios/ en sitemap.xml

Uso (desde la raíz de mi-web): python3 _tools/gen_sitios.py
Va después de gen_web.py (usa su cabecera, menú, pie y botón ES/EN).
"""
import datetime, glob, json, os, re, sys, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_web as W  # noqa: E402

e, t, tx, BASE = W.e, W.t, W.tx, W.BASE

# Menú con «Sitios» marcado (en gen_web.py el marcado es «Itinerarios»)
NAV = (W.NAV.replace('class="js-lang current" href="/itinerarios/"', 'class="js-lang" href="/itinerarios/"')
            .replace('class="js-lang" href="/sitios/"', 'class="js-lang current" href="/sitios/"'))

DATA = "_tools/data/web_places.json"
OUT = "sitios"
MIN_DESTINO = 6          # sitios que necesita un destino para tener página propia
MAS_SITIOS = 6           # «Más sitios en …» en cada ficha

# Grupos de categorías de la app (las claves de la base de datos no se tocan)
GROUPS = [  # (id, es, en, categorías de la app, color)
    ("comer", "Comer", "Food", ("Restaurants", "Cafés"), "#FF6B57"),
    ("noche", "Noche", "Nightlife", ("Nightlife", "Bars"), "#14213D"),
    ("ver", "Qué ver", "Sights", ("Activities", "Sights"), "#0174D9"),
    ("museos", "Museos", "Museums", ("Museums",), "#7A5AF8"),
    ("naturaleza", "Naturaleza", "Nature", ("Nature", "Parks"), "#1D9E75"),
    ("compras", "Compras", "Shopping", ("Shopping",), "#E6A100"),
]
GROUP_OF = {c: g for g in GROUPS for c in g[3]}
DEFAULT_GROUP = GROUPS[2]  # categorías desconocidas → «Qué ver»

COUNTRY_ES = {"USA": "Estados Unidos", "EE. UU.": "Estados Unidos", "EEUU": "Estados Unidos"}
COUNTRY_EN = dict(W.COUNTRY_EN, **{"Estados Unidos": "United States", "Austria": "Austria", "Chile": "Chile",
                                   "Argentina": "Argentina", "China": "China", "Vietnam": "Vietnam",
                                   "Portugal": "Portugal", "Suiza": "Switzerland", "Noruega": "Norway",
                                   "Suecia": "Sweden", "Turquía": "Türkiye", "Indonesia": "Indonesia",
                                   "Colombia": "Colombia", "Cuba": "Cuba", "Jordania": "Jordan",
                                   "Filipinas": "Philippines", "Corea del Sur": "South Korea", "India": "India",
                                   "Egipto": "Egypt", "Canadá": "Canada", "Malta": "Malta", "Escocia": "Scotland"})


def group(p):
    return GROUP_OF.get(p.get("category") or "", DEFAULT_GROUP)


def country(p):
    c = (p.get("country") or "").strip()
    return COUNTRY_ES.get(c, c)


def country_t(c):
    return t(c, COUNTRY_EN.get(c, c)) if c else ""


def slugify(s):
    s = (s or "").lower()
    s = s.translate(str.maketrans("áàâäãåéèêëíìîïóòôöõúùûüñç", "aaaaaaeeeeiiiiooooouuuunc"))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def num(n):
    return int(n) if float(n).is_integer() else round(float(n), 1)


def price_es_en(p):
    """Precio: el escrito para la web; si no, el del plan del itinerario."""
    if p.get("price"):
        return p["price"], p["price"]
    if p.get("price_pp"):
        cur = p.get("currency") or "€"
        pre = "~" if p.get("price_is_estimate") else ""
        return f"{pre}{num(p['price_pp'])} {cur}/persona", f"{pre}{num(p['price_pp'])} {cur}/person"
    return None, None


def photo_figure(p, alt):
    if not p.get("photo"):
        return ""
    credit = ""
    if p.get("photo_credit"):
        link = p.get("photo_credit_url") or "https://unsplash.com"
        credit = (f'<figcaption>{t("Foto", "Photo")}: <a href="{e(link)}" rel="noopener nofollow" target="_blank">{e(p["photo_credit"])}</a>'
                  f' {t("en", "on")} <a href="https://unsplash.com" rel="noopener nofollow" target="_blank">Unsplash</a></figcaption>')
    return f'<figure class="hero-photo"><img src="{e(p["photo"])}" alt="{e(alt)}" loading="eager">{credit}</figure>'


def thumb(p, cls="thumb"):
    g = group(p)
    if p.get("photo"):
        return f'<span class="{cls}" style="background-image:url(\'{e(p["photo"])}\')" aria-hidden="true"></span>'
    return f'<span class="{cls} nophoto" style="background:{g[4]}" aria-hidden="true"></span>'


def maps_url(p):
    if p.get("lat") is not None and p.get("lng") is not None:
        q = f"{p['lat']},{p['lng']}"
    else:
        q = ", ".join(x for x in (p["name"], p.get("address") or p.get("city")) if x)
    return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(q)


def row(p, show_city=True):
    """Fila de un sitio en las listas (página de destino, «más sitios», índice)."""
    g = group(p)
    where = []
    if show_city and p.get("city"):
        where.append(e(p["city"]))
    if p.get("zone"):
        where.append(e(p["zone"]))
    where_html = f'<span class="rwhere">{" · ".join(where)}</span>' if where else ""
    note = f'<span class="rnote">{e(p["note"])}</span>' if p.get("note") else ""
    return (f'<a class="srow js-lang" href="/sitios/{e(p["slug"])}" data-g="{g[0]}">{thumb(p)}'
            f'<span class="rbody"><span class="rname">{e(p["name"])}</span>'
            f'<span class="rcat">{t(g[1], g[2])}</span>{where_html}{note}</span></a>')


def seo_title(p):
    city = p.get("city") or ""
    g = group(p)[0]
    tail = {"comer": "qué pedir, precio y cómo llegar", "noche": "ambiente, precio y cómo llegar",
            "museos": "horarios, entradas y consejos", "naturaleza": "cómo llegar y consejos"}.get(g, "qué ver y cómo llegar")
    return f"{p['name']}{', ' + city if city else ''}: {tail} | YOKA"


def seo_desc(p):
    base = (p.get("note") or "").strip()
    city = p.get("city") or ""
    extra = f"{group(p)[1]} en {city}" if city else group(p)[1]
    full = f"{base.rstrip('.')}. {extra}: dirección, cómo llegar y en qué itinerarios sale." if base else \
        f"{extra}: dirección, cómo llegar y en qué itinerarios sale. Guárdalo en YOKA para tu viaje con amigos."
    if len(full) <= 160:
        return full
    cut = full[:157]
    return cut[:cut.rfind(" ")].rstrip(",.;:") + "…"


def place_ld(p, url, dest_url, dest_name):
    typ = {"comer": "Restaurant", "noche": "BarOrPub", "museos": "Museum"}.get(group(p)[0], "TouristAttraction")
    item = {"@type": typ, "name": p["name"], "url": url}
    if p.get("note"):
        item["description"] = p["note"]
    if p.get("photo"):
        item["image"] = p["photo"]
    if p.get("lat") is not None:
        item["geo"] = {"@type": "GeoCoordinates", "latitude": p["lat"], "longitude": p["lng"]}
    if p.get("address") or p.get("city"):
        item["address"] = {"@type": "PostalAddress", "streetAddress": p.get("address") or "",
                           "addressLocality": p.get("city") or "", "addressCountry": country(p)}
    crumbs = [{"@type": "ListItem", "position": 1, "name": "YOKA", "item": BASE + "/"},
              {"@type": "ListItem", "position": 2, "name": "Sitios", "item": BASE + "/sitios/"}]
    if dest_url:
        crumbs.append({"@type": "ListItem", "position": 3, "name": dest_name, "item": dest_url})
    crumbs.append({"@type": "ListItem", "position": len(crumbs) + 1, "name": p["name"], "item": url})
    return {"@context": "https://schema.org", "@graph": [item, {"@type": "BreadcrumbList", "itemListElement": crumbs}]}


def why(dest_name):
    return (f'<section class="why">{t(f"¿Vais a {dest_name} con amigos?", f"Going to {dest_name} with friends?", "h2")}'
            f'{t("Guardad los sitios que os gusten en vuestro viaje, votad qué hacer cada día y llevad las cuentas juntos.", "Save the places you like to your trip, vote on what to do each day and split the costs together.", "p")}'
            f'<a class="js-lang" href="/descarga" data-goatcounter-click="sitios-descargar">{t("Descargar YOKA gratis", "Download YOKA for free")}</a></section>')


def ficha(p, dest, dest_pages, by_dest):
    slug = p["slug"]
    url = f"{BASE}/sitios/{slug}"
    g = group(p)
    dname = dest["name"]
    dpage = dest_pages.get(dest["slug"])
    dest_link = f'<a class="js-lang" href="/sitios/{e(dpage)}">{e(dname)}</a>' if dpage else e(dname)

    verdict = ""
    if p.get("note"):
        verdict = (f'<section class="verdict">{t("El veredicto", "The verdict", "span", "vlabel")}'
                   f'<p>{e(p["note"])}</p></section>')

    facts = []
    pr_es, pr_en = price_es_en(p)
    if pr_es:
        facts.append((t("Precio", "Price"), t(pr_es, pr_en)))
    if p.get("zone"):
        facts.append((t("Zona", "Area"), e(p["zone"])))
    if p.get("order"):
        facts.append((t("Qué pedir", "What to order"), e(p["order"])))
    facts_html = ""
    if facts:
        facts_html = '<section class="sfacts">' + "".join(
            f'<div><span class="flabel">{a}</span><span class="fval">{b}</span></div>' for a, b in facts) + "</section>"

    its = [i for i in (p.get("itineraries") or []) if i.get("slug")]
    its_html = ""
    if its:
        its_html = (f'<section class="inits">{t("Sale en estos itinerarios", "Featured in these itineraries", "h2")}<ul>'
                    + "".join(f'<li><a class="js-lang" href="/itinerarios/{e(i["slug"])}">{tx(i.get("title") or i["slug"])} →</a></li>' for i in its)
                    + "</ul></section>")

    # Más sitios del mismo destino: primero de otra categoría para variar, empezando en un punto distinto por página
    others = [o for o in by_dest.get(dest["slug"], []) if o["slug"] != slug]
    k = sum(map(ord, slug)) % len(others) if others else 0
    others = others[k:] + others[:k]
    more = sorted(others, key=lambda o: group(o)[0] == g[0])[:MAS_SITIOS]
    more_html = ""
    if more:
        all_link = (f'<a class="js-lang more-all" href="/sitios/{e(dpage)}">{t(f"Ver los {len(others) + 1} sitios de {dname} →", f"See all {len(others) + 1} places in {dname} →")}</a>'
                    if dpage else "")
        more_html = (f'<section class="more">{t(f"Más sitios en {dname}", f"More places in {dname}", "h2")}'
                     f'<div class="slist">{"".join(row(o) for o in more)}</div>{all_link}</section>')

    addr = p.get("address") or ""
    rating = f'<span class="srating">★ {num(p["rating"])}</span>' if p.get("rating") else ""
    flag = (p.get("flag") or "") + " " if p.get("flag") else ""
    open_es = f"Gratis en iPhone (beta en Android). En la app, búscalo en Explorar → Sitios: «{p['name']}», y añádelo a un día de tu viaje."
    open_en = f"Free on iPhone (beta on Android). In the app, find it in Explore → Places: “{p['name']}”, and add it to a day of your trip."

    return W.head(seo_title(p), seo_desc(p), url, p.get("photo") or f"{BASE}/og-image.png",
                  place_ld(p, url, f"{BASE}/sitios/{dpage}" if dpage else None, dname), "article",
                  '<link rel="stylesheet" href="/sitios/sitios.css">\n') + f"""
<body class="sitio">
{NAV}
<main class="wrap">
  <p class="crumbs"><a class="js-lang" href="/">YOKA</a> › <a class="js-lang" href="/sitios/">{t("Sitios", "Places")}</a> › {dest_link}</p>
  {photo_figure(p, p["name"])}
  <p class="kicker">{t(g[1], g[2])} · {e(p.get("city") or "")}{" · " if country(p) else ""}{country_t(country(p))}</p>
  <h1>{e(flag)}{e(p["name"])}</h1>
  <p class="addr">{e(addr)}{rating}</p>
  {verdict}
  {facts_html}
  <div class="openapp">
    <a class="btn js-lang" id="open-in-app" href="/descarga" data-app-path="/sitios/{e(slug)}" data-goatcounter-click="sitio-guardar">{t("Guárdalo en YOKA", "Save it in YOKA")}</a>
    {t(open_es, open_en, "p")}
  </div>
  <a class="howto" href="{e(maps_url(p))}" target="_blank" rel="noopener" data-goatcounter-click="sitio-como-llegar">{t("Cómo llegar", "Get directions")} ↗</a>
  {its_html}
  {more_html}
  {why(dname)}
</main>
{W.footer(" · <a class='js-lang' href='/sitios/'>" + t("Más sitios", "More places") + "</a>")}
{W.LANG_JS}
</body>
</html>
"""


def destino_page(dest, places, dest_pages):
    slug = dest_pages[dest["slug"]]
    url = f"{BASE}/sitios/{slug}"
    name = dest["name"]
    n = len(places)
    cities = {}
    for p in places:
        cities.setdefault(p.get("city") or name, []).append(p)
    city_order = sorted(cities, key=lambda c: (c != name, -len(cities[c]), c))
    multi = len(city_order) > 1

    counts = {g[0]: sum(1 for p in places if group(p)[0] == g[0]) for g in GROUPS}
    chips = (f'<button type="button" class="chip on" data-f="todos">{t(f"Todo ({n})", f"All ({n})")}</button>'
             + "".join(f'<button type="button" class="chip" data-f="{g[0]}"><span class="dot" style="background:{g[4]}"></span>'
                       f'{t(f"{g[1]} ({counts[g[0]]})", f"{g[2]} ({counts[g[0]]})")}</button>' for g in GROUPS if counts[g[0]]))

    def order(ps):  # comer y noche primero, como en el diseño; dentro, alfabético
        return sorted(ps, key=lambda p: ([g[0] for g in GROUPS].index(group(p)[0]), p["name"].lower()))

    if multi:
        body = "".join(f'<section class="city">{"<h2>" + e(c) + "</h2>"}<div class="slist">'
                       f'{"".join(row(p, show_city=False) for p in order(cities[c]))}</div></section>' for c in city_order)
    else:
        body = f'<div class="slist">{"".join(row(p, show_city=False) for p in order(places))}</div>'

    its = {}
    for p in places:
        for i in p.get("itineraries") or []:
            if i.get("slug"):
                its.setdefault(i["slug"], i)
    its_html = ""
    if its:
        its_html = ('<div class="dest-its">' + "".join(
            f'<a class="js-lang" href="/itinerarios/{e(s)}"><span>{t("Itinerario", "Itinerary")}</span>{tx(i.get("title") or s)} →</a>'
            for s, i in list(its.items())[:3]) + "</div>")

    hero = next((p for p in places if p.get("photo") and not p.get("photo_credit")), None) or next((p for p in places if p.get("photo")), None)
    c = country(places[0])
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "ItemList", "name": f"Sitios de {name}", "numberOfItems": n,
         "itemListElement": [{"@type": "ListItem", "position": k + 1, "url": f"{BASE}/sitios/{p['slug']}", "name": p["name"]}
                             for k, p in enumerate(order(places))]},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "YOKA", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Sitios", "item": BASE + "/sitios/"},
            {"@type": "ListItem", "position": 3, "name": name, "item": url}]}]}
    desc = (f"Qué ver, dónde comer y dónde salir en {name}: {n} sitios elegidos de nuestros itinerarios, "
            "con notas, precios y cómo llegar.")
    if len(desc) > 160:
        desc = desc[:157].rsplit(" ", 1)[0] + "…"
    lead_es = f"{n} sitios que salen en nuestros itinerarios: dónde comer, qué ver y dónde tomarse algo. Sin trampas para turistas."
    lead_en = f"{n} places from our itineraries: where to eat, what to see and where to grab a drink. No tourist traps."

    return W.head(f"Qué ver y dónde comer en {name}: {n} sitios | YOKA", desc, url,
                  (hero or {}).get("photo") or f"{BASE}/og-image.png", ld, "website",
                  '<link rel="stylesheet" href="/sitios/sitios.css">\n') + f"""
<body class="destino">
{NAV}
<main class="wrap">
  <p class="crumbs"><a class="js-lang" href="/">YOKA</a> › <a class="js-lang" href="/sitios/">{t("Sitios", "Places")}</a> › {country_t(c)}</p>
  {photo_figure(hero, name) if hero else ""}
  <h1><span data-es="Qué ver y dónde comer en" data-en="What to see and where to eat in">Qué ver y dónde comer en</span> <mark>{e(name)}</mark></h1>
  {t(lead_es, lead_en, "p", "lead")}
  <div class="openapp">
    <a class="btn js-lang" href="/descarga" data-app-path="/sitios/{e(slug)}" data-goatcounter-click="destino-guardar">{t("Llévatelos todos en YOKA", "Take them all with YOKA")}</a>
    {t("Gratis en iPhone (beta en Android). Guarda los que te gusten en tu viaje y votadlos con el grupo.", "Free on iPhone (beta on Android). Save the ones you like to your trip and vote on them with your group.", "p")}
  </div>
  {its_html}
  <nav class="filters" aria-label="{e('Categorías')}">{chips}</nav>
  {body}
  {why(name)}
</main>
{W.footer(" · <a class='js-lang' href='/sitios/'>" + t("Más destinos", "More destinations") + "</a>")}
<script>
document.querySelectorAll('.filters .chip').forEach(function(b){{
  b.addEventListener('click', function(){{
    var f = b.dataset.f;
    document.querySelectorAll('.filters .chip').forEach(function(x){{ x.classList.toggle('on', x===b); }});
    document.querySelectorAll('.srow').forEach(function(r){{ r.hidden = f!=='todos' && r.dataset.g!==f; }});
    document.querySelectorAll('section.city').forEach(function(s){{ s.hidden = !s.querySelector('.srow:not([hidden])'); }});
  }});
}});
</script>
{W.LANG_JS}
</body>
</html>
"""


def index_page(countries, dest_pages, n_total):
    sections = []
    for c, dests in countries:
        big = [d for d in dests if d["slug"] in dest_pages]
        small = [d for d in dests if d["slug"] not in dest_pages]
        cards = ""
        if big:
            cards = '<div class="grid">' + "".join(
                f'<a class="card js-lang" href="/sitios/{e(dest_pages[d["slug"]])}">'
                + (f'<span class="cover" style="background-image:url(\'{e(d["photo"])}\')"></span>' if d.get("photo")
                   else f'<span class="cover nophoto"><span>{e(d.get("flag") or "📍")}</span></span>')
                + f'<span class="cbody"><h3>{e(d["name"])}</h3>'
                f'<span class="chips"><span>{t(f"{len(d["places"])} sitios", f"{len(d["places"])} places")}</span></span>'
                f'<span class="cta">{t("Ver los sitios →", "See the places →")}</span></span></a>'
                for d in big) + "</div>"
        extra = ""
        if small:
            extra = "".join(
                f'<div class="minidest"><h3>{e(d["name"])}</h3><div class="slist">{"".join(row(p) for p in d["places"])}</div></div>'
                for d in small)
        sections.append(f'<section class="pais" id="{e(slugify(c))}"><h2>{e(dests[0].get("flag") or "")} {country_t(c)}</h2>{cards}{extra}</section>')

    jump = "".join(f'<a class="chip js-lang" href="#{e(slugify(c))}">{country_t(c)}</a>' for c, _ in countries)
    n_dest = len(dest_pages)
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": "Destinos de YOKA",
          "itemListElement": [{"@type": "ListItem", "position": k + 1, "url": f"{BASE}/sitios/{s}"}
                              for k, s in enumerate(dest_pages.values())]}
    desc = (f"{n_total} sitios elegidos en {n_dest} destinos: dónde comer, qué ver y dónde salir, "
            "sacados de itinerarios reales para viajar con amigos.")
    return W.head("Sitios para viajar con amigos: dónde comer y qué ver | YOKA", desc, f"{BASE}/sitios/",
                  f"{BASE}/og-image.png", ld, "website", '<link rel="stylesheet" href="/sitios/sitios.css">\n') + f"""
<body class="index sitios-index">
{NAV}
<main class="wrap wide">
  <h1><span data-es="Sitios para viajar" data-en="Places to travel">Sitios para viajar</span> <mark data-es="con amigos" data-en="with friends">con amigos</mark></h1>
  {t(f"{n_total} sitios en {n_dest} destinos, sacados de nuestros itinerarios: dónde comer, qué ver y dónde tomarse algo.",
     f"{n_total} places in {n_dest} destinations, taken from our itineraries: where to eat, what to see and where to grab a drink.", "p", "lead")}
  <nav class="filters jump" aria-label="{e('Países')}">{jump}</nav>
  {"".join(sections)}
  <section class="why">
    {t("En la app hay muchos más", "There are many more in the app", "h2")}
    {t("Busca en Explorar → Sitios y guárdalos directamente en un día de tu viaje.", "Search in Explore → Places and save them straight to a day of your trip.", "p")}
    <a class="js-lang" href="/descarga">{t("Descargar YOKA", "Download YOKA")}</a>
  </section>
</main>
{W.footer(" · <a class='js-lang' href='/itinerarios/'>" + t("Itinerarios", "Itineraries") + "</a>")}
{W.LANG_JS}
</body>
</html>
"""


CSS = """/* Páginas de sitios (generado por _tools/gen_sitios.py). Usa las variables de /itinerarios/itinerario.css */
.kicker{font-weight:800;font-size:.82rem;text-transform:uppercase;letter-spacing:.06em;color:var(--blue);margin-bottom:6px}
.addr{color:var(--soft);margin:-4px 0 18px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.srating{font-weight:800;background:var(--chip);border-radius:100px;padding:2px 10px;font-size:.88rem}
.verdict{background:var(--yellow);border:2px solid var(--ink);border-radius:20px;padding:18px 20px;margin-bottom:16px}
.verdict .vlabel{display:block;font-family:"Bagel Fat One",sans-serif;font-size:1rem;margin-bottom:6px}
.verdict p{font-family:"Bricolage Grotesque",sans-serif;font-weight:800;font-size:clamp(1.15rem,3.6vw,1.4rem);line-height:1.3}
.sfacts{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:20px}
.sfacts div{background:var(--card);border:2px solid var(--line);border-radius:16px;padding:12px 14px;display:grid;gap:4px}
.flabel{font-size:.75rem;font-weight:800;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.fval{font-weight:800}
.howto{display:block;text-align:center;border:2px solid var(--ink);border-radius:14px;padding:12px;font-weight:800;text-decoration:none;margin:-14px 0 28px;background:var(--card)}
.inits{margin-bottom:28px}
.inits h2,.more h2{font-size:1.3rem;margin-bottom:10px}
.inits ul{list-style:none;display:grid;gap:8px}
.inits a{display:block;background:var(--card);border:2px solid var(--line);border-radius:14px;padding:10px 14px;font-weight:800;text-decoration:none;color:var(--blue)}
.more{margin-bottom:24px}
.more-all{display:inline-block;margin-top:12px;font-weight:800;color:var(--coral);text-decoration:none}
.slist{display:grid;gap:8px}
.srow{display:flex;gap:12px;align-items:flex-start;background:var(--card);border:2px solid var(--line);border-radius:16px;padding:10px;text-decoration:none;color:inherit;transition:border-color .15s}
.srow:hover{border-color:var(--ink)}
.srow[hidden]{display:none}
.thumb{flex:none;width:60px;height:60px;border-radius:12px;background:var(--chip) center/cover no-repeat}
.rbody{display:flex;flex-direction:column;gap:1px;min-width:0}
.rname{font-weight:800;font-size:1rem;line-height:1.25}
.rcat{font-size:.72rem;font-weight:800;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.rwhere{font-size:.85rem;font-weight:700;color:var(--blue)}
.rnote{font-size:.9rem;color:var(--muted);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.dest-its{display:grid;gap:8px;margin:-10px 0 24px}
.dest-its a{display:block;background:var(--card);border:2px solid var(--ink);border-radius:16px;padding:10px 14px;text-decoration:none;font-weight:800}
.dest-its a span:first-child{display:block;font-size:.72rem;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.destino .filters{justify-content:flex-start;position:sticky;top:0;z-index:5;background:var(--bg);padding:10px 0;margin-bottom:14px}
.city{margin-bottom:24px}
.city[hidden]{display:none}
.city h2{font-size:1.35rem;margin:6px 0 10px}
.pais{margin-bottom:36px}
.pais>h2{font-size:1.6rem;margin-bottom:14px}
.pais .grid{margin-bottom:16px}
.pais .card h3{font-size:1.2rem;line-height:1.15}
.minidest{margin-bottom:16px}
.minidest h3{font-size:1.05rem;margin-bottom:8px;color:var(--soft)}
.jump{margin-bottom:26px}
.jump a{text-decoration:none}
"""


def load():
    raw = json.load(open(DATA, encoding="utf-8"))
    # el JSON copiado del SQL Editor viene como [{"web_places": [...]}]
    if isinstance(raw, list) and raw and isinstance(raw[0], dict) and "web_places" in raw[0]:
        raw = raw[0]["web_places"]
        if isinstance(raw, str):
            raw = json.loads(raw)
    return [p for p in raw if p.get("slug") and p.get("name")]


def main():
    places = load()
    if not places:
        sys.exit("web_places.json está vacío: no toco la web")
    by_slug = {p["slug"]: p for p in places}
    places = sorted(by_slug.values(), key=lambda p: p["name"].lower())

    dests = {}
    for p in places:
        ds = p.get("destino_slug") or slugify(p.get("destino") or p.get("city") or "otros")
        d = dests.setdefault(ds, {"slug": ds, "name": p.get("destino") or p.get("city") or "Otros",
                                  "flag": p.get("flag"), "country": country(p), "places": []})
        d["places"].append(p)
    for d in dests.values():
        d["photo"] = next((p["photo"] for p in d["places"] if p.get("photo") and not p.get("photo_credit")), None) \
            or next((p["photo"] for p in d["places"] if p.get("photo")), None)

    # Páginas de destino: las que tienen MIN_DESTINO sitios o más. Si su dirección
    # coincide con la de una ficha, se le añade «-guia» (no debería pasar: las fichas llevan la ciudad)
    dest_pages = {}
    for ds, d in sorted(dests.items(), key=lambda kv: -len(kv[1]["places"])):
        if len(d["places"]) >= MIN_DESTINO:
            dest_pages[ds] = ds if ds not in by_slug and ds != "index" else f"{ds}-guia"

    by_dest = {ds: d["places"] for ds, d in dests.items()}
    countries = {}
    for d in dests.values():
        countries.setdefault(d["country"] or "Otros", []).append(d)
    countries = sorted(((c, sorted(ds, key=lambda d: (-len(d["places"]), d["name"]))) for c, ds in countries.items()),
                       key=lambda kv: (-sum(len(d["places"]) for d in kv[1]), kv[0]))

    os.makedirs(OUT, exist_ok=True)
    keep = ({f"{OUT}/{p['slug']}.html" for p in places} | {f"{OUT}/{s}.html" for s in dest_pages.values()}
            | {f"{OUT}/index.html"})
    for old in glob.glob(f"{OUT}/*.html"):  # quita las páginas de sitios que ya no salen
        if old not in keep:
            os.remove(old)

    dest_of = {p["slug"]: dests[p.get("destino_slug") or slugify(p.get("destino") or p.get("city") or "otros")] for p in places}
    for p in places:
        open(f"{OUT}/{p['slug']}.html", "w", encoding="utf-8").write(ficha(p, dest_of[p["slug"]], dest_pages, by_dest))
    for ds, s in dest_pages.items():
        open(f"{OUT}/{s}.html", "w", encoding="utf-8").write(destino_page(dests[ds], dests[ds]["places"], dest_pages))
    open(f"{OUT}/index.html", "w", encoding="utf-8").write(index_page(countries, dest_pages, len(places)))
    open(f"{OUT}/sitios.css", "w", encoding="utf-8").write(CSS)
    update_sitemap(places, dest_pages)
    print(f"ok: {len(places)} sitios, {len(dest_pages)} destinos con página, {len(countries)} países")


def update_sitemap(places, dest_pages):
    path = "sitemap.xml"
    s = open(path, encoding="utf-8").read()
    s = re.sub(r"  <url><loc>https://www\.goyokatravel\.com/sitios/[^<]*</loc>.*?</url>\n", "", s)
    today = datetime.date.today().isoformat()
    block = (f"  <url><loc>{BASE}/sitios/</loc><lastmod>{today}</lastmod><priority>0.8</priority></url>\n"
             + "".join(f"  <url><loc>{BASE}/sitios/{d}</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>\n"
                       for d in dest_pages.values())
             + "".join(f"  <url><loc>{BASE}/sitios/{p['slug']}</loc><lastmod>{today}</lastmod><priority>0.5</priority></url>\n"
                       for p in places))
    s = s.replace("</urlset>", block + "</urlset>")
    open(path, "w", encoding="utf-8").write(s)


if __name__ == "__main__":
    main()
