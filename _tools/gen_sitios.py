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

COUNTRY_ES = {"USA": "Estados Unidos", "EE. UU.": "Estados Unidos", "EEUU": "Estados Unidos",
              "Italy": "Italia", "Spain": "España", "France": "Francia", "Germany": "Alemania", "Portugal": "Portugal",
              "United Kingdom": "Reino Unido", "Greece": "Grecia", "Croatia": "Croacia", "Japan": "Japón", "Mexico": "México"}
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
    info = p.get("info") or {}
    if info.get("phone"):
        item["telephone"] = info["phone"]
    if info.get("website"):
        item["sameAs"] = info["website"]
    if info.get("price_level"):
        item["priceRange"] = "€" * int(info["price_level"])
    if info.get("about") and not p.get("note"):
        item["description"] = info["about"]
    if info.get("hours"):
        item["openingHoursSpecification"] = [
            {"@type": "OpeningHoursSpecification", "dayOfWeek": SCHEMA_DAY[k], "opens": a, "closes": b}
            for k in ("mo", "tu", "we", "th", "fr", "sa", "su") for a, b in (info["hours"].get(k) or [])]
    if p.get("rating") and (p.get("ratings_count") or 0) > 0:
        item["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": num(p["rating"]),
                                   "ratingCount": p["ratings_count"], "bestRating": 5}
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


DAYS = [("mo", "Lunes", "Monday"), ("tu", "Martes", "Tuesday"), ("we", "Miércoles", "Wednesday"),
        ("th", "Jueves", "Thursday"), ("fr", "Viernes", "Friday"), ("sa", "Sábado", "Saturday"),
        ("su", "Domingo", "Sunday")]
SCHEMA_DAY = {"mo": "Monday", "tu": "Tuesday", "we": "Wednesday", "th": "Thursday",
              "fr": "Friday", "sa": "Saturday", "su": "Sunday"}

# Zona horaria del sitio, para «Abierto ahora» (si no se sabe, no se enseña)
COUNTRY_TZ = {
    "España": "Europe/Madrid", "Portugal": "Europe/Lisbon", "Francia": "Europe/Paris", "Italia": "Europe/Rome",
    "Alemania": "Europe/Berlin", "Austria": "Europe/Vienna", "Bélgica": "Europe/Brussels",
    "Países Bajos": "Europe/Amsterdam", "Holanda": "Europe/Amsterdam", "Suiza": "Europe/Zurich",
    "Reino Unido": "Europe/London", "Inglaterra": "Europe/London", "Escocia": "Europe/London",
    "Irlanda": "Europe/Dublin", "Dinamarca": "Europe/Copenhagen", "Suecia": "Europe/Stockholm",
    "Noruega": "Europe/Oslo", "Finlandia": "Europe/Helsinki", "Islandia": "Atlantic/Reykjavik",
    "Polonia": "Europe/Warsaw", "Chequia": "Europe/Prague", "República Checa": "Europe/Prague",
    "Hungría": "Europe/Budapest", "Croacia": "Europe/Zagreb", "Grecia": "Europe/Athens",
    "Malta": "Europe/Malta", "Turquía": "Europe/Istanbul", "Marruecos": "Africa/Casablanca",
    "Egipto": "Africa/Cairo", "Jordania": "Asia/Amman", "Tailandia": "Asia/Bangkok",
    "Vietnam": "Asia/Ho_Chi_Minh", "Japón": "Asia/Tokyo", "China": "Asia/Shanghai",
    "Corea del Sur": "Asia/Seoul", "India": "Asia/Kolkata", "Filipinas": "Asia/Manila",
    "Perú": "America/Lima", "Colombia": "America/Bogota", "Cuba": "America/Havana",
    "Argentina": "America/Argentina/Buenos_Aires", "Chile": "America/Santiago",
}


def place_tz(p):
    c = country(p)
    if p.get("city") in ("Tenerife", "Los Gigantes", "La Laguna", "Garachico", "Masca", "Puerto de la Cruz") \
            or (c == "España" and p.get("lng") is not None and p["lng"] < -13):
        return "Atlantic/Canary"
    if c == "Estados Unidos" and p.get("lng") is not None:
        lng = p["lng"]
        return ("America/New_York" if lng > -87 else "America/Chicago" if lng > -101
                else "America/Denver" if lng > -115 else "America/Los_Angeles")
    return COUNTRY_TZ.get(c)


def dist_m(a, b):
    import math
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def nearby(p, others, n=MAS_SITIOS):
    """Sitios del mismo destino a menos de 2,5 km, del más cercano al más lejano."""
    if p.get("lat") is None or p.get("lng") is None:
        return []
    out = []
    for o in others:
        if o.get("lat") is None or o.get("lng") is None:
            continue
        d = dist_m(p, o)
        if 20 < d < 2500:
            out.append((d, o))
    return sorted(out, key=lambda x: x[0])[:n]


def walk(d):
    mins = max(1, round(d * 1.3 / 80))  # 80 m/min, con 30 % de rodeo por las calles
    return t(f"a {mins} min andando", f"{mins} min walk")


def fmt_h(h):
    return h[1:] if h.startswith("0") and len(h) == 5 else h


def hours_html(info, tz):
    hours = info.get("hours") or {}
    if not hours:
        if info.get("hours_note"):
            return (f'<div class="irow">{ICON["clock"]}<div>{t(info["hours_note"], info["hours_note"], "span", "imain hnote1")}'
                    f'{t("Horario", "Opening hours", "span", "isub")}</div></div>')
        return ""
    rows = []
    for k, es_, en_ in DAYS:
        if k not in hours:
            val_es, val_en = "—", "—"
        elif not hours[k]:
            val_es, val_en = "Cerrado", "Closed"
        else:
            v = ", ".join(f"{fmt_h(a)}–{fmt_h(b)}" for a, b in hours[k])
            val_es, val_en = v, v
        rows.append(f'<li data-day="{k}">{t(es_, en_)}{t(val_es, val_en)}</li>')
    note = t(info["hours_note"], info["hours_note"], "p", "hnote") if info.get("hours_note") else ""
    data = e(json.dumps(hours, separators=(",", ":")))
    tz_attr = f' data-tz="{e(tz)}"' if tz else ""
    return (f'<details class="irow hours" data-hours="{data}"{tz_attr}>'
            f'<summary>{ICON["clock"]}<span class="hnow">{t("Horario", "Opening hours")}</span>'
            f'<span class="chev" aria-hidden="true">▾</span></summary>'
            f'<ul>{"".join(rows)}</ul>{note}</details>')


ICON = {
    "pin": '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>',
    "clock": '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    "money": '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16v10H4z"/><circle cx="12" cy="12" r="2.5"/></svg>',
    "web": '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>',
    "phone": '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/></svg>',
    "go": '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11l18-8-8 18-2-8z"/></svg>',
    "share": '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v13M7 8l5-5 5 5M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"/></svg>',
    "save": '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h12v18l-6-4-6 4z"/></svg>',
    "map": '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/></svg>',
}


def host(url):
    h = urllib.parse.urlparse(url).netloc or url
    return h[4:] if h.startswith("www.") else h


def gallery(p, alt):
    photos = [u for u in (p.get("photos") or []) if u]
    if len(photos) < 2:
        return photo_figure(p, alt)
    n = len(photos)
    imgs = "".join(f'<img src="{e(u)}" alt="{e(alt)} ({i + 1}/{n})" loading="{"eager" if i == 0 else "lazy"}">'
                   for i, u in enumerate(photos))
    return (f'<figure class="hero-photo gallery"><div class="gtrack" tabindex="0" aria-label="{e(alt)}: {n} fotos">{imgs}</div>'
            f'<span class="gcount" aria-hidden="true"><span class="gi">1</span> / {n}</span></figure>')


def stars(r):
    r = int(round(float(r or 0)))
    return "★" * r + "☆" * (5 - r)


def month_txt(ym):
    try:
        y, m = ym.split("-")
        es_m = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                "octubre", "noviembre", "diciembre"][int(m) - 1]
        en_m = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
                "October", "November", "December"][int(m) - 1]
        return f"{es_m} {y}", f"{en_m} {y}"
    except Exception:
        return "", ""


AV_COLORS = ["#FFDC01", "#0174D9", "#FF6B57", "#1D9E75", "#7A5AF8"]


def reviews_html(p):
    revs = [r for r in (p.get("reviews") or []) if r.get("note")]
    cta = (f'<a class="js-lang rv-cta" href="/descarga" data-goatcounter-click="sitio-opinar">'
           f'{t("¿Has estado? Deja tu opinión en la app →", "Been there? Leave your review in the app →")}</a>')
    if not revs:
        return ""
    cards = []
    for r in revs[:4]:
        nm = (r.get("name") or "").strip()
        name_html = e(nm) if nm else t("Viajero de YOKA", "YOKA traveller")
        col = r.get("color") or AV_COLORS[sum(map(ord, r.get("note", ""))) % len(AV_COLORS)]
        if not str(col).startswith("#"):
            col = AV_COLORS[0]
        ink = "#14213D" if col.upper() in ("#FFDC01",) else "#FFFFFF"
        initial = e((r.get("name") or "Y")[:1].upper())
        m_es, m_en = month_txt(r.get("date") or "")
        meta = []
        if r.get("rating"):
            meta.append(f'<span class="rvstars" aria-label="{num(r["rating"])} de 5">{stars(r["rating"])}</span>')
        if m_es:
            meta.append(t(m_es, m_en))
        cards.append(f'<article class="rv"><div class="rvhead"><span class="rvav" style="background:{e(col)};color:{ink}" aria-hidden="true">{initial}</span>'
                     f'<div><span class="rvname">{name_html}</span><span class="rvmeta">{" · ".join(meta)}</span></div></div>'
                     f'<p>{e(r["note"])}</p></article>')
    total = p.get("reviews_count") or len(revs)
    head = t("Lo que dice la gente en YOKA", "What people say on YOKA", "h2")
    count = t(f"{total} opiniones" if total != 1 else "1 opinión", f"{total} reviews" if total != 1 else "1 review", "span", "rvcount")
    return f'<section class="reviews"><div class="sechead">{head}{count}</div>{"".join(cards)}{cta}</section>'


def ficha(p, dest, dest_pages, by_dest):
    slug = p["slug"]
    url = f"{BASE}/sitios/{slug}"
    g = group(p)
    dname = dest["name"]
    dpage = dest_pages.get(dest["slug"])
    dest_link = f'<a class="js-lang" href="/sitios/{e(dpage)}">{e(dname)}</a>' if dpage else e(dname)
    info = p.get("info") or {}
    tz = place_tz(p)

    # Cabecera
    kick_es = [g[1]]
    kick_en = [g[2]]
    if info.get("since"):
        kick_es.append(info["since"])
        kick_en.append(info["since"].replace("Desde", "Since"))
    kick_es.append(p.get("city") or "")
    kick_en.append(p.get("city") or "")
    meta = []
    if p.get("rating") and (p.get("ratings_count") or 0) > 0:
        n = p["ratings_count"]
        meta.append(f'<span class="srating">★ {str(num(p["rating"])).replace(".", ",")}</span>'
                    + t(f"{n} valoraciones en YOKA" if n != 1 else "1 valoración en YOKA",
                        f"{n} ratings on YOKA" if n != 1 else "1 rating on YOKA", "span", "rcount"))
    pr_es, pr_en = price_es_en(p)
    lvl = "€" * int(info["price_level"]) if info.get("price_level") else ""
    if info.get("price_range") or lvl:
        txt = " · ".join(x for x in (lvl, info.get("price_range")) if x)
        meta.append(t(txt, txt.replace("por persona", "per person").replace("Gratis", "Free").replace("Entrada", "Ticket"), "span", "sprice"))
    elif pr_es:
        meta.append(t(pr_es, pr_en, "span", "sprice"))
    meta_html = f'<p class="smeta">{"".join(meta)}</p>' if meta else ""
    open_now = '<p class="opennow" hidden></p>' if info.get("hours") and tz else ""

    # Botones
    btns = [f'<a class="act primary" href="{e(maps_url(p))}" target="_blank" rel="noopener" data-goatcounter-click="sitio-como-llegar">'
            f'<span class="aicon">{ICON["go"]}</span>{t("Cómo llegar", "Directions")}</a>']
    if info.get("website"):
        btns.append(f'<a class="act" href="{e(info["website"])}" target="_blank" rel="noopener nofollow" data-goatcounter-click="sitio-web">'
                    f'<span class="aicon">{ICON["web"]}</span>{t("Web", "Website")}</a>')
    if info.get("phone"):
        tel = re.sub(r"[^+0-9]", "", info["phone"])
        btns.append(f'<a class="act" href="tel:{e(tel)}" data-goatcounter-click="sitio-llamar">'
                    f'<span class="aicon">{ICON["phone"]}</span>{t("Llamar", "Call")}</a>')
    btns.append(f'<button class="act js-share" type="button" data-goatcounter-click="sitio-compartir" data-title="{e(p["name"])}">'
                f'<span class="aicon">{ICON["share"]}</span>{t("Compartir", "Share")}</button>')
    actions = f'<nav class="actions" aria-label="Acciones">{"".join(btns)}</nav>'

    save = (f'<div class="openapp"><a class="btn save js-lang" id="open-in-app" href="/descarga" data-app-path="/sitios/{e(slug)}" data-goatcounter-click="sitio-guardar">'
            f'{ICON["save"]}{t("Guárdalo en tu viaje", "Save it to your trip")}</a>'
            + t(f"Gratis en iPhone (beta en Android). En la app: Explorar → Sitios → «{p['name']}».",
                f"Free on iPhone (beta on Android). In the app: Explore → Places → “{p['name']}”.", "p") + "</div>")

    verdict = ""
    if p.get("note"):
        verdict = (f'<section class="verdict">{t("El veredicto", "The verdict", "span", "vlabel")}'
                   f'<p>{e(p["note"])}</p></section>')

    # Información
    rows = []
    addr = p.get("address") or ""
    if addr or p.get("zone") or info.get("transit"):
        sub = " · ".join(x for x in (p.get("zone"), info.get("transit")) if x)
        rows.append(f'<div class="irow">{ICON["pin"]}<div><span class="imain">{e(addr or p.get("city") or "")}</span>'
                    + (f'<span class="isub">{e(sub)}</span>' if sub else "") + "</div></div>")
    rows.append(hours_html(info, tz))
    if info.get("price_range"):
        sub_es = "Precio aproximado"
        rows.append(f'<div class="irow">{ICON["money"]}<div>{t(info["price_range"], info["price_range"].replace("por persona", "per person").replace("Gratis", "Free").replace("Entrada", "Ticket"), "span", "imain")}'
                    f'{t(sub_es, "Approximate price", "span", "isub")}</div></div>')
    elif pr_es:
        rows.append(f'<div class="irow">{ICON["money"]}<div>{t(pr_es, pr_en, "span", "imain")}'
                    f'{t("Precio del plan en el itinerario", "Price from the itinerary plan", "span", "isub")}</div></div>')
    if info.get("website"):
        rows.append(f'<div class="irow">{ICON["web"]}<a class="imain" href="{e(info["website"])}" target="_blank" rel="noopener nofollow">{e(host(info["website"]))}</a></div>')
    if info.get("phone"):
        tel = re.sub(r"[^+0-9]", "", info["phone"])
        rows.append(f'<div class="irow">{ICON["phone"]}<a class="imain" href="tel:{e(tel)}">{e(info["phone"])}</a></div>')
    mapbox = ""
    if p.get("lat") is not None and p.get("lng") is not None:
        la, lo = float(p["lat"]), float(p["lng"])
        bbox = f"{lo - 0.006},{la - 0.0035},{lo + 0.006},{la + 0.0035}"
        src = f"https://www.openstreetmap.org/export/embed.html?bbox={bbox}&layer=mapnik&marker={la},{lo}"
        mapbox = (f'<div class="smap" data-src="{e(src)}"><button type="button" class="js-map">{ICON["map"]}'
                  f'{t("Ver en el mapa", "Show on map")}</button></div>')
    rows = [r for r in rows if r]
    info_html = ""
    if rows or mapbox:
        info_html = f'<section class="info">{t("Información", "Information", "h2")}{"".join(rows)}{mapbox}</section>'

    # Lo que hay que saber
    chips = []
    if p.get("order"):
        chips.append(t(f"Qué pedir: {p['order']}", f"What to order: {p['order']}", "span", "chip food"))
    for i, tip in enumerate(info.get("tips") or []):
        en_tip = (info.get("tips_en") or [])[i] if i < len(info.get("tips_en") or []) else tip
        cls = "chip food" if tip.lower().startswith(("qué pedir", "pide", "prueba")) else "chip"
        chips.append(t(tip, en_tip, "span", cls))
    know = ""
    if info.get("about") or chips:
        about = t(info["about"], info.get("about_en") or info["about"], "p") if info.get("about") else ""
        know = (f'<section class="know">{t("Lo que hay que saber", "Good to know", "h2")}{about}'
                + (f'<div class="chips">{"".join(chips)}</div>' if chips else "") + "</section>")

    its = [i for i in (p.get("itineraries") or []) if i.get("slug")]
    its_html = ""
    if its:
        its_html = (f'<section class="inits">{t("Sale en estos itinerarios", "Featured in these itineraries", "h2")}<ul>'
                    + "".join(f'<li><a class="js-lang" href="/itinerarios/{e(i["slug"])}">{tx(i.get("title") or i["slug"])} →</a></li>' for i in its)
                    + "</ul></section>")

    # Cerca de aquí (si hay coordenadas); si no, más sitios del destino
    others = [o for o in by_dest.get(dest["slug"], []) if o["slug"] != slug]
    near = nearby(p, others)
    more_html = ""
    all_link = (f'<a class="js-lang more-all" href="/sitios/{e(dpage)}">{t(f"Ver los {len(others) + 1} sitios de {dname} →", f"See all {len(others) + 1} places in {dname} →")}</a>'
                if dpage else "")
    if len(near) >= 2:
        rows_n = "".join(row(o, show_city=False).replace('<span class="rcat">', f'<span class="rwalk">{walk(d)}</span><span class="rcat">', 1)
                         for d, o in near)
        more_html = (f'<section class="more">{t("Cerca de aquí", "Nearby", "h2")}'
                     f'<div class="slist">{rows_n}</div>{all_link}</section>')
    elif others:
        k = sum(map(ord, slug)) % len(others)
        others = others[k:] + others[:k]
        more = sorted(others, key=lambda o: group(o)[0] == g[0])[:MAS_SITIOS]
        more_html = (f'<section class="more">{t(f"Más sitios en {dname}", f"More places in {dname}", "h2")}'
                     f'<div class="slist">{"".join(row(o) for o in more)}</div>{all_link}</section>')

    checked = ""
    if info.get("checked"):
        try:
            d = datetime.date.fromisoformat(info["checked"])
            ck_es, ck_en = d.strftime("%d/%m/%Y"), d.strftime("%d %b %Y")
        except Exception:
            ck_es = ck_en = info["checked"]
        checked = t(f"Horario, teléfono y web revisados el {ck_es}. Pueden cambiar: confírmalos en la web del sitio antes de ir.",
                    f"Hours, phone and website checked on {ck_en}. They may change: check the place's website before you go.", "span")
    if info.get("osm"):
        checked += (' ' + t("Datos de", "Data from", "span") + ' <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener nofollow">© OpenStreetMap</a>'
                    ' · <a href="https://www.geoapify.com/" target="_blank" rel="noopener nofollow">Powered by Geoapify</a>.')
    report = (f'<p class="checked">{checked} <a class="js-lang" href="/contacto">{t("¿Algo mal? Avísanos", "Something wrong? Let us know")}</a>.</p>')

    flag = (p.get("flag") or "") + " " if p.get("flag") else ""
    return W.head(seo_title(p), seo_desc(p), url, (p.get("photos") or [None])[0] or p.get("photo") or f"{BASE}/og-image.png",
                  place_ld(p, url, f"{BASE}/sitios/{dpage}" if dpage else None, dname), "article",
                  '<link rel="stylesheet" href="/sitios/sitios.css">\n') + f"""
<body class="sitio">
{NAV}
<main class="wrap">
  <p class="crumbs"><a class="js-lang" href="/">YOKA</a> › <a class="js-lang" href="/sitios/">{t("Sitios", "Places")}</a> › {dest_link}</p>
  {gallery(p, p["name"])}
  <p class="kicker">{t(" · ".join(x for x in kick_es if x), " · ".join(x for x in kick_en if x))}</p>
  <h1>{e(flag)}{e(p["name"])}</h1>
  {meta_html}
  {open_now}
  {actions}
  {save}
  {verdict}
  {info_html}
  {know}
  {reviews_html(p)}
  {its_html}
  {why(dname)}
  {more_html}
  {report}
</main>
{W.footer(" · <a class='js-lang' href='/sitios/'>" + t("Más sitios", "More places") + "</a>")}
{W.LANG_JS}
<script>{FICHA_JS}</script>
</body>
</html>
"""


FICHA_JS = r"""
(function(){
var L=function(){return document.documentElement.lang==='en'?'en':'es'};
// Abierto ahora / cerrado (en la hora del sitio)
var h=document.querySelector('.hours[data-tz]'),o=document.querySelector('.opennow');
function nowIn(tz){var f=new Intl.DateTimeFormat('en-GB',{timeZone:tz,weekday:'short',hour:'2-digit',minute:'2-digit',hour12:false}).formatToParts(new Date()),r={};f.forEach(function(x){r[x.type]=x.value});return {d:['mo','tu','we','th','fr','sa','su'][['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].indexOf(r.weekday)],m:(+r.hour%24)*60+(+r.minute)}}
function mins(s){var a=s.split(':');return +a[0]*60+(+a[1])}
function paint(){
 if(!h||!o)return;var hs;try{hs=JSON.parse(h.dataset.hours)}catch(e){return}
 var n;try{n=nowIn(h.dataset.tz)}catch(e){return}
 var ks=['mo','tu','we','th','fr','sa','su'],i=ks.indexOf(n.d),prev=ks[(i+6)%7],en=L()==='en',st=null,txt='';
 // tramo de ayer que pasa de medianoche
 (hs[prev]||[]).forEach(function(t){var a=mins(t[0]),b=mins(t[1]);if(b<=a&&n.m<b){st='open';txt=(en?'closes at ':'cierra a las ')+t[1].replace(/^0/,'')}});
 (hs[n.d]||[]).forEach(function(t){if(st)return;var a=mins(t[0]),b=mins(t[1]);if(b<=a)b+=1440;if(n.m>=a&&n.m<b){st='open';txt=(en?'closes at ':'cierra a las ')+t[1].replace(/^0/,'')}});
 if(!st){if(!(n.d in hs)){return}
  var nx=null;(hs[n.d]||[]).forEach(function(t){if(!nx&&mins(t[0])>n.m)nx=t[0]});
  st='closed';txt=nx?((en?'opens at ':'abre a las ')+nx.replace(/^0/,'')):(en?'closed for today':'cerrado por hoy')}
 o.hidden=false;o.innerHTML='<strong class="'+st+'">'+(st==='open'?(en?'Open':'Abierto'):(en?'Closed':'Cerrado'))+'</strong> · '+txt;
 var s=h.querySelector('.hnow');if(s)s.innerHTML=o.innerHTML;
 h.querySelectorAll('li').forEach(function(li){li.classList.toggle('today',li.dataset.day===n.d)});
}
paint();document.querySelectorAll('.lang-switch button').forEach(function(b){b.addEventListener('click',function(){setTimeout(paint,0)})});
// Compartir
document.querySelectorAll('.js-share').forEach(function(b){b.addEventListener('click',function(){
 var u=location.href.split('#')[0];
 if(navigator.share){navigator.share({title:b.dataset.title,url:u}).catch(function(){})}
 else if(navigator.clipboard){navigator.clipboard.writeText(u).then(function(){var l=b.lastChild;var old=l.textContent;l.textContent=L()==='en'?'Copied':'Copiado';setTimeout(function(){l.textContent=old},1500)})}
})});
// Mapa: solo se carga si lo pides
document.querySelectorAll('.js-map').forEach(function(b){b.addEventListener('click',function(){
 var box=b.parentNode,f=document.createElement('iframe');f.src=box.dataset.src;f.title='Mapa';f.loading='lazy';box.innerHTML='';box.appendChild(f);box.classList.add('on')})});
// Galería: contador
document.querySelectorAll('.gtrack').forEach(function(tr){var c=tr.parentNode.querySelector('.gi');tr.addEventListener('scroll',function(){if(c)c.textContent=Math.round(tr.scrollLeft/tr.clientWidth)+1},{passive:true})});
})();
"""


GICON = {
    "comer": '<path d="M7 3v8M4 3v5a3 3 0 0 0 6 0V3M7 11v10M17 3c-2 2-3 5-3 8h3v10"/>',
    "noche": '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
    "ver": '<path d="M3 21h18M5 21V10l7-6 7 6v11M10 21v-6h4v6"/>',
    "museos": '<path d="M3 21h18M4 10h16M12 3l9 5H3zM6 10v8M10 10v8M14 10v8M18 10v8"/>',
    "naturaleza": '<path d="M12 21V11M12 11c-4 0-7-3-7-8 5 0 7 3 7 8zM12 14c3 0 6-2 6-7-4 0-6 3-6 7z"/>',
    "compras": '<path d="M5 8h14l-1 13H6zM9 8V6a3 3 0 0 1 6 0v2"/>',
}
CAM_SVG = '<svg aria-hidden="true" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="6" width="18" height="14" rx="2"/><circle cx="12" cy="13" r="3.5"/><path d="M8 6l2-3h4l2 3"/></svg>'
SHOW_PER_GROUP = 6


def card_media(p):
    g = group(p)
    if p.get("photo") and not p.get("_generic"):
        if p.get("photo_credit"):
            lab, cls = t("Referencia", "Reference"), "lab"
        else:
            lab, cls = t("Viajero", "Traveller"), "lab user"
        return (f'<span class="cimg"><img src="{e(p["photo"])}" alt="" loading="lazy">'
                f'<span class="{cls}">{CAM_SVG}{lab}</span></span>')
    return (f'<span class="cimg noimg" style="background:{g[4]}">'
            f'<svg aria-hidden="true" width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round">{GICON.get(g[0], GICON["ver"])}</svg></span>')


def card(p, show_city):
    g = group(p)
    info = p.get("info") or {}
    lines = []
    if show_city and p.get("city"):
        lines.append(f'<span class="cmeta">{e(p["city"])}</span>')
    bits = []
    if p.get("rating") and (p.get("ratings_count") or 0) > 0:
        bits.append(f'★ {str(num(p["rating"])).replace(".", ",")}')
    if info.get("price_level"):
        bits.append("€" * int(info["price_level"]))
    elif info.get("price_range") and len(info["price_range"]) <= 14:
        bits.append(info["price_range"].replace("Entrada ", ""))
    if bits:
        lines.append(f'<span class="cmeta">{e(" · ".join(bits))}</span>')
    tz = place_tz(p)
    if info.get("hours") and tz:
        lines.append(f'<span class="cstat" data-hours="{e(json.dumps(info["hours"], separators=(",", ":")))}" data-tz="{e(tz)}"></span>')
    return (f'<a class="pcard js-lang" href="/sitios/{e(p["slug"])}" data-g="{g[0]}">{card_media(p)}'
            f'<span class="cbar" style="background:{g[4]}"></span>'
            f'<span class="cbody"><span class="cname">{e(p["name"])}</span>{"".join(lines)}</span></a>')


def destino_page(dest, places, dest_pages):
    slug = dest_pages[dest["slug"]]
    url = f"{BASE}/sitios/{slug}"
    name = dest["name"]
    n = len(places)
    multi = len({p.get("city") or name for p in places}) > 1

    counts = {g[0]: sum(1 for p in places if group(p)[0] == g[0]) for g in GROUPS}
    chips = (f'<button type="button" class="chip on" data-f="todos">{t(f"Todos {n}", f"All {n}")}</button>'
             + "".join(f'<button type="button" class="chip" data-f="{g[0]}"><span class="dot" style="background:{g[4]}"></span>'
                       f'{t(f"{g[1]} {counts[g[0]]}", f"{g[2]} {counts[g[0]]}")}</button>' for g in GROUPS if counts[g[0]]))

    def order(ps):  # con foto propia y con opiniones primero; luego alfabético
        return sorted(ps, key=lambda p: (not (p.get("photo") and not p.get("_generic") and not p.get("photo_credit")),
                                         -(p.get("ratings_count") or 0), not p.get("info"), p["name"].lower()))

    secs = []
    for g in GROUPS:
        ps = order([p for p in places if group(p)[0] == g[0]])
        if not ps:
            continue
        cards = "".join(card(p, multi).replace('class="pcard', 'class="pcard extra', 1) if k >= SHOW_PER_GROUP else card(p, multi)
                        for k, p in enumerate(ps))
        more = ""
        if len(ps) > SHOW_PER_GROUP:
            more = (f'<button type="button" class="seeall" data-g="{g[0]}">'
                    f'{t(f"Ver los {len(ps)} sitios de {g[1].lower()}", f"See all {len(ps)} {g[2].lower()} places")}</button>')
        secs.append(f'<section class="gsec" data-g="{g[0]}"><div class="ghead"><span class="dot" style="background:{g[4]}"></span>'
                    f'{t(g[1], g[2], "h2")}<span class="gnum">{len(ps)}</span></div>'
                    f'<div class="pgrid">{cards}</div>{more}</section>')
    body = "".join(secs)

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
    lead_es = f"{n} sitios para comer, ver y salir. Sin trampas para turistas."
    lead_en = f"{n} places to eat, see and go out. No tourist traps."
    hero_img = (f'<img src="{e(hero["photo"])}" alt="{e(name)}" loading="eager">' if hero else "")

    return W.head(f"Qué ver y dónde comer en {name}: {n} sitios | YOKA", desc, url,
                  (hero or {}).get("photo") or f"{BASE}/og-image.png", ld, "website",
                  '<link rel="stylesheet" href="/sitios/sitios.css">\n') + f"""
<body class="destino">
{NAV}
<main class="wrap">
  <p class="crumbs"><a class="js-lang" href="/">YOKA</a> › <a class="js-lang" href="/sitios/">{t("Sitios", "Places")}</a> › {country_t(c)}</p>
  <div class="dhero">{hero_img}
    <div class="dtitle">{t("Sitios · " + c, "Places · " + COUNTRY_EN.get(c, c), "span", "kicker")}
      <h1>{e(dest.get("flag") or "")} {e(name)}</h1>{t(lead_es, lead_en, "p", "lead")}</div>
  </div>
  <a class="btn save js-lang" href="/descarga" data-app-path="/sitios/{e(slug)}" data-goatcounter-click="destino-guardar">{ICON["save"]}{t("Guárdalos en tu viaje", "Save them to your trip")}</a>
  {its_html}
  <nav class="filters" aria-label="Categorías">{chips}</nav>
  {body}
  {why(name)}
</main>
{W.footer(" · <a class='js-lang' href='/sitios/'>" + t("Más destinos", "More destinations") + "</a>")}
{W.LANG_JS}
<script>{DEST_JS}</script>
</body>
</html>
"""


DEST_JS = r"""
(function(){
var L=function(){return document.documentElement.lang==='en'?'en':'es'};
function f(sel){
 document.querySelectorAll('.filters:not(.countries) .chip').forEach(function(x){x.classList.toggle('on',x.dataset.f===sel)});
 document.querySelectorAll('.gsec').forEach(function(s){var on=sel==='todos'||s.dataset.g===sel;s.hidden=!on;s.classList.toggle('all',sel!=='todos')});
}
document.querySelectorAll('.filters:not(.countries) .chip').forEach(function(b){b.addEventListener('click',function(){f(b.dataset.f)})});
document.querySelectorAll('.seeall').forEach(function(b){b.addEventListener('click',function(){b.closest('.gsec').classList.add('all')})});
function mins(s){var a=s.split(':');return +a[0]*60+(+a[1])}
function now(tz){var r={};new Intl.DateTimeFormat('en-GB',{timeZone:tz,weekday:'short',hour:'2-digit',minute:'2-digit',hour12:false}).formatToParts(new Date()).forEach(function(x){r[x.type]=x.value});return {d:['mo','tu','we','th','fr','sa','su'][['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].indexOf(r.weekday)],m:(+r.hour%24)*60+(+r.minute)}}
function paint(){var en=L()==='en';document.querySelectorAll('.cstat').forEach(function(el){
 var hs,n;try{hs=JSON.parse(el.dataset.hours);n=now(el.dataset.tz)}catch(e){return}
 if(!(n.d in hs)){el.textContent='';return}
 var ks=['mo','tu','we','th','fr','sa','su'],prev=ks[(ks.indexOf(n.d)+6)%7],open=null;
 (hs[prev]||[]).forEach(function(t){var a=mins(t[0]),b=mins(t[1]);if(b<=a&&n.m<b)open=t[1]});
 (hs[n.d]||[]).forEach(function(t){if(open)return;var a=mins(t[0]),b=mins(t[1]);if(b<=a)b+=1440;if(n.m>=a&&n.m<b)open=t[1]});
 if(open){el.className='cstat open';el.textContent=(en?'Open · until ':'Abierto · hasta las ')+open.replace(/^0/,'')}
 else{var nx=null;(hs[n.d]||[]).forEach(function(t){if(!nx&&mins(t[0])>n.m)nx=t[0]});el.className='cstat closed';
  el.textContent=nx?((en?'Closed · opens ':'Cerrado · abre a las ')+nx.replace(/^0/,'')):(en?'Closed today':'Cerrado hoy')}
})}
paint();document.querySelectorAll('.lang-switch button').forEach(function(b){b.addEventListener('click',function(){setTimeout(paint,0)})});
})();
"""


def index_page(countries, dest_pages, n_total):
    sections = []
    chips = [f'<button type="button" class="chip on" data-c="todos">{t("Todos", "All")}</button>']
    for c, dests in countries:
        cs = slugify(c)
        n_c = sum(len(d["places"]) for d in dests)
        flag = dests[0].get("flag") or ""
        chips.append(f'<button type="button" class="chip" data-c="{e(cs)}">{e(flag)} {country_t(c)}</button>')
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
                f'<div class="minidest"><div class="ghead"><h3>{e(d["name"])}</h3><span class="gnum">{len(d["places"])}</span></div>'
                f'<div class="pgrid">{"".join(card(p, len({q.get("city") for q in d["places"]}) > 1) for p in d["places"])}</div></div>'
                for d in small)
        n_lab = t(f"{n_c} sitios", f"{n_c} places", "span", "pcount")
        sections.append(f'<section class="pais" data-c="{e(cs)}"><h2>{e(flag)} {country_t(c)} {n_lab}</h2>{cards}{extra}</section>')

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
  {t(f"{n_total} sitios en {n_dest} destinos, sacados de nuestros itinerarios: dónde comer, qué ver y dónde tomarse algo. Elige un país:",
     f"{n_total} places in {n_dest} destinations, taken from our itineraries: where to eat, what to see and where to grab a drink. Pick a country:", "p", "lead")}
  <nav class="filters countries" aria-label="Países">{"".join(chips)}</nav>
  <div id="paises">{"".join(sections)}</div>
  <section class="why">
    {t("En la app hay muchos más", "There are many more in the app", "h2")}
    {t("Busca en Explorar → Sitios y guárdalos directamente en un día de tu viaje.", "Search in Explore → Places and save them straight to a day of your trip.", "p")}
    <a class="js-lang" href="/descarga">{t("Descargar YOKA", "Download YOKA")}</a>
  </section>
</main>
{W.footer(" · <a class='js-lang' href='/itinerarios/'>" + t("Itinerarios", "Itineraries") + "</a>")}
{W.LANG_JS}
<script>{INDEX_JS}</script>
<script>{DEST_JS}</script>
</body>
</html>
"""


INDEX_JS = r"""
(function(){
var nav=document.querySelector('.filters.countries');
function show(c,scroll){
 var ok=false;
 document.querySelectorAll('.pais').forEach(function(s){var on=c==='todos'||s.dataset.c===c;s.hidden=!on;if(on)ok=true});
 if(!ok){c='todos';document.querySelectorAll('.pais').forEach(function(s){s.hidden=false})}
 nav.querySelectorAll('.chip').forEach(function(b){var on=b.dataset.c===c;b.classList.toggle('on',on);if(on)nav.scrollLeft=b.offsetLeft-nav.offsetLeft-(nav.clientWidth-b.offsetWidth)/2});
 if(scroll){var top=document.getElementById('paises').getBoundingClientRect().top+window.scrollY-nav.offsetHeight-8;if(window.scrollY>top)window.scrollTo(0,top)}
}
nav.querySelectorAll('.chip').forEach(function(b){b.addEventListener('click',function(){
 var c=b.dataset.c;history.replaceState(null,'',c==='todos'?location.pathname+location.search:'#'+c);show(c,true)})});
var h=decodeURIComponent(location.hash.slice(1));if(h)show(h,false);
window.addEventListener('hashchange',function(){show(decodeURIComponent(location.hash.slice(1))||'todos',true)});
})();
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
.smeta{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin:2px 0 6px;color:var(--soft)}
.smeta .srating{color:var(--ink)}
.rcount{font-weight:700}
.sprice{font-weight:700}
.opennow{margin:0 0 6px;font-size:1rem}
.opennow .open,.hnow .open{color:#1A7F5A}
.opennow .closed,.hnow .closed{color:#C2410C}
.actions{display:grid;grid-template-columns:repeat(auto-fit,minmax(70px,1fr));gap:8px;margin:16px 0}
.act{display:flex;flex-direction:column;align-items:center;gap:6px;background:none;border:0;padding:0;font:inherit;font-weight:800;font-size:.85rem;color:var(--ink);text-decoration:none;cursor:pointer;min-height:44px}
.aicon{display:flex;align-items:center;justify-content:center;width:52px;height:52px;border-radius:100px;background:#E8F1FB;color:var(--blue)}
.act.primary .aicon{background:var(--blue);color:#fff}
.act:hover .aicon{outline:2px solid var(--ink)}
.openapp .btn.save{display:flex;align-items:center;justify-content:center;gap:10px;background:var(--yellow);color:var(--ink);border:2px solid var(--ink)}
.info,.know,.reviews{margin-bottom:28px}
.info h2,.know h2,.reviews h2{font-size:1.3rem;margin-bottom:6px}
.irow{display:flex;gap:14px;align-items:flex-start;padding:13px 0;border-bottom:1px solid var(--line)}
.irow>svg,.irow summary>svg{flex:none;color:var(--blue)}
.irow>div{display:flex;flex-direction:column;gap:2px;min-width:0}
.imain{font-weight:700;overflow-wrap:anywhere}
a.imain{color:var(--blue);text-decoration:none}
.isub{font-size:.9rem;color:var(--muted)}
.hours{display:block}
.hours summary{display:flex;gap:14px;align-items:center;cursor:pointer;list-style:none}
.hours summary::-webkit-details-marker{display:none}
.hours .hnow{flex:1}
.hours .chev{color:var(--muted);transition:transform .15s}
.hours[open] .chev{transform:rotate(180deg)}
.hours ul{list-style:none;padding:10px 0 0 36px;display:grid;gap:4px}
.hours li{display:flex;justify-content:space-between;gap:12px}
.hours li.today{font-weight:800}
.hnote1{font-weight:600}
.hnote{padding:6px 0 0 36px;font-size:.9rem;color:var(--muted)}
.smap{margin-top:14px;height:180px;border-radius:18px;overflow:hidden;background:#EEF2E6;display:flex;align-items:center;justify-content:center}
.smap button{display:flex;align-items:center;gap:8px;background:var(--card);border:2px solid var(--ink);border-radius:100px;padding:10px 18px;font:inherit;font-weight:800;cursor:pointer;min-height:44px}
.smap iframe{width:100%;height:100%;border:0}
.know p{line-height:1.55;margin-bottom:12px}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{background:#E8F1FB;border-radius:100px;padding:7px 12px;font-weight:700;font-size:.9rem}
.chip.food{background:#FFF1EE}
.sechead{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin-bottom:10px}
.rvcount{font-size:.85rem;font-weight:800;color:var(--muted)}
.rv{background:var(--card);border:2px solid var(--line);border-radius:18px;padding:14px 16px;margin-bottom:10px}
.rvhead{display:flex;gap:10px;align-items:center;margin-bottom:8px}
.rvhead>div{display:flex;flex-direction:column}
.rvav{flex:none;display:flex;align-items:center;justify-content:center;width:40px;height:40px;border-radius:100px;font-weight:800}
.rvname{font-weight:800}
.rvmeta{font-size:.85rem;color:var(--muted)}
.rvstars{color:#B45309;letter-spacing:1px}
.rv p{line-height:1.5}
.rv-cta{font-weight:800;color:var(--coral);text-decoration:none}
.rwalk{font-size:.8rem;font-weight:800;color:#1A7F5A}
.gallery{position:relative}
.gtrack{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;border-radius:inherit}
.gtrack::-webkit-scrollbar{display:none}
.gtrack img{flex:0 0 100%;scroll-snap-align:start;object-fit:cover}
.gcount{position:absolute;right:12px;bottom:12px;background:rgba(20,33,61,.85);color:#fff;font-weight:800;font-size:.85rem;padding:5px 11px;border-radius:100px}
.dhero{position:relative;margin:0 0 56px;border-radius:20px;background:var(--blue);min-height:200px}
.dhero>img{display:block;width:100%;height:clamp(200px,40vw,320px);object-fit:cover;border-radius:20px;border:2px solid var(--ink)}
.dtitle{position:absolute;left:14px;right:14px;bottom:-40px;background:var(--card);border-radius:18px;padding:14px 16px;box-shadow:0 6px 20px rgba(20,33,61,.12);display:grid;gap:2px}
.dtitle .kicker{margin:0}
.dtitle h1{font-size:clamp(1.9rem,6vw,2.4rem);line-height:1.05;margin:0}
.dtitle .lead{font-size:.95rem;color:var(--soft);margin:0}
.destino .btn.save{display:flex;align-items:center;justify-content:center;gap:10px;background:var(--yellow);color:var(--ink);border:2px solid var(--ink);border-radius:16px;min-height:54px;padding:12px;margin-bottom:12px;text-decoration:none;font-family:"Bricolage Grotesque",sans-serif;font-weight:800;font-size:1.15rem}
.destino .filters{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}
.destino .filters::-webkit-scrollbar{display:none}
.destino .chip{white-space:nowrap}
.dot{display:inline-block;width:10px;height:10px;border-radius:100px;flex:none}
.gsec{margin-bottom:30px}
.gsec[hidden]{display:none}
.ghead{display:flex;align-items:center;gap:8px;margin-bottom:12px}
.ghead h2{font-size:1.45rem;margin:0}
.gnum{font-weight:800;color:var(--muted)}
.pgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
@media(min-width:700px){.pgrid{grid-template-columns:repeat(3,minmax(0,1fr))}}
.pcard{display:flex;flex-direction:column;min-width:0;background:var(--card);border:1px solid #E3E7EF;border-radius:14px;overflow:hidden;color:var(--ink);text-decoration:none;transition:transform .15s,box-shadow .15s}
.pcard:hover{transform:translateY(-2px);box-shadow:0 6px 16px rgba(20,33,61,.1)}
.gsec:not(.all) .pcard.extra{display:none}
.gsec.all .seeall{display:none}
.cimg{position:relative;display:flex;align-items:center;justify-content:center;aspect-ratio:4/3;background:var(--chip)}
.cimg img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.cimg .lab{position:absolute;left:6px;bottom:6px;display:inline-flex;align-items:center;gap:4px;background:rgba(255,255,255,.92);border-radius:100px;padding:3px 8px;font-size:.68rem;font-weight:800;color:var(--ink)}
.cimg .lab.user{background:var(--yellow)}
.cbar{height:3px}
.cbody{display:flex;flex-direction:column;gap:2px;padding:8px 10px 10px;min-width:0}
.cname{font-weight:800;font-size:.95rem;line-height:1.25;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.cmeta{font-size:.8rem;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cstat{font-size:.8rem;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cstat:empty{display:none}
.cstat.open{color:#1A7F5A}
.cstat.closed{color:#C2410C}
.seeall{display:flex;align-items:center;justify-content:center;width:100%;min-height:46px;margin-top:12px;border-radius:14px;border:2px solid var(--ink);background:var(--card);font:inherit;font-weight:800;color:var(--ink);cursor:pointer}
.sitios-index .filters.countries{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;position:sticky;top:0;z-index:5;background:var(--bg);padding:10px 0;margin-bottom:18px}
.sitios-index .filters.countries::-webkit-scrollbar{display:none}
.sitios-index .filters.countries .chip{white-space:nowrap}
.pais[hidden]{display:none}
.pais>h2 .pcount{font-size:.95rem;font-weight:800;color:var(--muted);margin-left:6px;font-family:Nunito,system-ui,sans-serif}
@media(max-width:700px){.sitios-index .grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.sitios-index .grid .cover{height:110px}
.sitios-index .grid .cbody{padding:10px 12px 12px}
.sitios-index .grid h3{font-size:1.05rem}
.sitios-index .grid .cta{font-size:.85rem}}
.minidest{margin:22px 0 10px}
.minidest .ghead h3{font-size:1.2rem;margin:0}
.checked{font-size:.85rem;color:var(--muted);margin:8px 0 24px;line-height:1.5}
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
    from collections import Counter
    uses = Counter(p["photo"] for p in places if p.get("photo") and p.get("photo_credit"))
    for p in places:
        p["_generic"] = bool(p.get("photo") and p.get("photo_credit") and uses[p["photo"]] > 1)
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
