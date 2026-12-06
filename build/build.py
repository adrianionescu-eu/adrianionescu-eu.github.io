#!/usr/bin/env python3
"""
Static site generator for adrianionescu.eu.

Reads the editable content (maintained through Pages CMS):
  content/home.yml              home page text, English and Romanian
  content/analyses/*.yml        one file per analysis

Writes the finished site into an output folder (default: _site):
  index.html, ro/index.html                     home pages
  analysis/index.html, ro/analize/index.html    analysis index pages
  analysis/<slug>/, ro/analize/<slug>/          generated pages for analyses without a custom page
  sitemap.xml
and copies every static file (assets, custom dossiers, uploads) unchanged.

Run locally:   python3 build/build.py            (writes ./_site)
GitHub Actions runs the same command on every commit.
"""
from __future__ import annotations

import html
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "_site"
SITE_URL = "https://adrianionescu.eu"

# Repository items that are sources, not part of the published site
EXCLUDE = {".git", ".github", "_site", "build", "content", ".pages.yml", "README.md"}
# Pages produced by this script; old hand-made copies in the repository are ignored
GENERATED = {"index.html", "ro", "analysis", "sitemap.xml"}

E = html.escape

# Interface labels that are not content (kept here so the CMS form stays short)
UI = {
    "en": dict(
        lang="en", other="ro", other_label="Română", nav_label="Main",
        nav=["Advisory", "Analysis", "Track record", "About & contact"],
        email_btn="Email me", cv_btn="Request full CV", cv_subject="CV%20request", linkedin_label="LinkedIn profile",
        about="About", contact="Contact",
        analysis_title="Analysis and briefs", analysis_dir="analysis",
        open="Open the analysis", prep="In preparation", in_progress="Work in progress",
        downloads="Downloads", contents="Contents",
        portrait_alt="Portrait of Adrian Ionescu", speaking_alt="Adrian Ionescu speaking at a public event",
        map_alt="Map of the Republic of Moldova: 891 current local government units and the 225 units proposed in the analysis. Opens the analysis.",
        footer=("Analyses on this site are written in a personal capacity and do not represent the views of any organization "
                "the author works or has worked with. Text and data are available under "
                '<a href="https://creativecommons.org/licenses/by/4.0/" rel="license noopener">CC BY 4.0</a> '
                "unless stated otherwise. © 2026 Adrian Ionescu."),
        title_home="Adrian Ionescu: adviser on decentralization, local public finance and public administration reform",
        desc_home="Adviser on fiscal decentralization, territorial-administrative reform and public administration reform, with over 30 years across Eastern Europe, Central Asia and Africa.",
    ),
    "ro": dict(
        lang="ro", other="en", other_label="English", nav_label="Principal",
        nav=["Consultanță", "Analize", "Experiență", "Despre și contact"],
        email_btn="Trimite un email", cv_btn="Solicită CV-ul complet", cv_subject="Solicitare%20CV", linkedin_label="Profil LinkedIn",
        about="Despre", contact="Contact",
        analysis_title="Analize", analysis_dir="ro/analize",
        open="Deschide analiza", prep="În pregătire", in_progress="În lucru",
        downloads="Descărcări", contents="Conținut",
        portrait_alt="Portretul lui Adrian Ionescu", speaking_alt="Adrian Ionescu vorbind la un eveniment public",
        map_alt="Harta Republicii Moldova: 891 de unități actuale și cele 225 de unități propuse în analiză. Deschide analiza.",
        footer=("Analizele publicate pe acest site sunt redactate în nume personal și nu reprezintă punctul de vedere al vreunei "
                "organizații cu care autorul colaborează sau a colaborat. Textele și datele sunt disponibile sub licența "
                '<a href="https://creativecommons.org/licenses/by/4.0/deed.ro" rel="license noopener">CC BY 4.0</a>, '
                "cu excepția cazului în care se specifică altfel. © 2026 Adrian Ionescu."),
        title_home="Adrian Ionescu: consultant în descentralizare, finanțe publice locale și reforma administrației publice",
        desc_home="Consultant în descentralizare fiscală, reformă administrativ-teritorială și reforma administrației publice, cu peste 30 de ani de experiență în Europa de Est, Asia Centrală și Africa.",
    ),
}
HOME_DIR = {"en": "", "ro": "ro"}


# ---------------------------------------------------------------- helpers
def depth_prefix(page_dir: str) -> str:
    """Relative prefix from a page folder back to the site root ('' for root, '../' for one level...)."""
    return "../" * len([p for p in page_dir.split("/") if p])


def url(path: str | None, root: str) -> str:
    """Turn a stored path into a link that works both online and when files are opened locally."""
    if not path:
        return ""
    if path.startswith(("http://", "https://", "mailto:", "#")):
        return path
    return root + path.lstrip("/")


def count_html(text: str) -> str:
    """'891 to 275' -> number, small connector word, number (as designed)."""
    parts = str(text or "").split()
    if len(parts) == 3:
        return f"{E(parts[0])} <small>{E(parts[1])}</small> {E(parts[2])}"
    return E(str(text or ""))


def inline(text: str) -> str:
    """Escape text and turn *words between asterisks* into italics (for titles of publications)."""
    import re
    return re.sub(r"\*([^*]+)\*", r"<i>\1</i>", E(str(text)))


def paragraphs(text: str | None) -> str:
    """Plain text with blank lines between paragraphs -> HTML paragraphs."""
    if not text:
        return ""
    return "\n".join(f"<p>{E(p.strip())}</p>" for p in str(text).split("\n\n") if p.strip())


def read_entry(path: Path) -> dict:
    """One analysis = one YAML file in content/analyses. The file name is the web address."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    data["slug"] = path.stem
    return data


def load_analyses() -> list[dict]:
    folder = ROOT / "content/analyses"
    items = [read_entry(p) for p in sorted(list(folder.glob("*.yml")) + list(folder.glob("*.yaml")))]
    for a in items:
        a["status"] = a.get("status") or "published"
        a["order"] = a.get("order") if a.get("order") is not None else 100
        for key in ("parts", "files"):
            a[key] = a.get(key) or []
    return sorted(items, key=lambda a: (a["order"], a["slug"]))


def analysis_href(a: dict, lang: str, root: str) -> str:
    """Custom dossier if one exists, otherwise the generated page."""
    if a.get("page_link"):
        return url(a["page_link"], root)
    return root + f"{UI[lang]['analysis_dir']}/{a['slug']}/index.html"


def header(lang: str, root: str, current: str, other_href: str) -> str:
    ui = UI[lang]
    home = root + (HOME_DIR[lang] + "/" if HOME_DIR[lang] else "") + "index.html"
    links = [
        (home + "#advisory", ui["nav"][0], False),
        (root + ui["analysis_dir"] + "/index.html", ui["nav"][1], current == "analysis"),
        (home + "#track-record", ui["nav"][2], False),
        (home + "#about", ui["nav"][3], False),
    ]
    nav = "\n".join(
        f'      <a href="{h}"' + (' aria-current="page"' if cur else "") + f">{E(t)}</a>" for h, t, cur in links
    )
    return f"""<header class="top">
  <div class="wrap">
    <a class="name" href="{home}">Adrian Ionescu</a>
    <nav aria-label="{ui['nav_label']}">
{nav}
      <a class="lang" href="{other_href}" hreflang="{ui['other']}" lang="{ui['other']}">{ui['other_label']}</a>
    </nav>
  </div>
</header>"""


def head(lang: str, root: str, title: str, desc: str, canonical: str, alternates: dict, image: str = "", noindex=False) -> str:
    alt = "\n".join(f'<link rel="alternate" hreflang="{k}" href="{v}">' for k, v in alternates.items())
    robots = '<meta name="robots" content="noindex, nofollow">\n' if noindex else ""
    og_img = f'<meta property="og:image" content="{image}">\n' if image else ""
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{robots}<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{canonical}">
{alt}
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{canonical}">
{og_img}<link rel="stylesheet" href="{root}assets/site.css">
</head>
<body>"""


def footer(lang: str) -> str:
    return f"""<footer>
  <div class="wrap">
    <p>{UI[lang]['footer']}</p>
  </div>
</footer>
</body>
</html>
"""


# ---------------------------------------------------------------- home page
def home_page(lang: str, data: dict, analyses: list[dict]) -> str:
    ui, c = UI[lang], data[lang]
    page_dir = HOME_DIR[lang]
    r = depth_prefix(page_dir)
    other_href = r + (HOME_DIR[ui["other"]] + "/" if HOME_DIR[ui["other"]] else "") + "index.html"
    email, li = data["email"], data["linkedin"]
    f = c["featured"]
    featured = next((a for a in analyses if a["slug"] == "moldova-territorial-reform"), None)
    feat_href = analysis_href(featured, lang, r) if featured else r + ui["analysis_dir"] + "/index.html"

    areas = "\n".join(f'        <li><b>{E(a["title"])}</b><span>{E(a["text"])}</span></li>' for a in c["areas"])
    flist = "\n".join(f"          <li>{E(x)}</li>" for x in f.get("items") or [])
    rows = "\n".join(
        "            <tr>" + "".join(f"<td>{E(str(t.get(k, '')))}</td>" for k in ("years", "role", "organization", "focus")) + "</tr>"
        for t in c["track_record"]
    )
    th = ("Years", "Role", "Organization", "Focus") if lang == "en" else ("Perioadă", "Rol", "Organizație", "Domeniu / Rezultate")
    head_row = "".join(f"<th>{h}</th>" for h in th)
    side = "\n".join(
        f"        <dt>{E(s['title'])}</dt>\n" + "\n".join(f"        <dd>{inline(i)}</dd>" for i in s.get("items") or [])
        for s in c["side"]
    )
    about = "\n".join(f"        <p>{E(p)}</p>" for p in c["about"])
    note = f'\n        <p class="fnote">{E(f["note"])}</p>' if f.get("note") else ""
    hl = ' hreflang="ro"' if lang == "en" else ""

    canonical = SITE_URL + "/" + (page_dir + "/" if page_dir else "")
    out = head(lang, r, ui["title_home"], ui["desc_home"], canonical,
               {"en": SITE_URL + "/", "ro": SITE_URL + "/ro/"}, SITE_URL + "/assets/img/adrian-ionescu.jpg")
    out += "\n" + header(lang, r, "home", other_href) + f"""

<main>
  <div class="wrap lead">
    <div>
      <div class="who">
        <img class="portrait" src="{r}assets/img/adrian-ionescu.jpg" width="120" height="120" alt="{E(ui['portrait_alt'])}">
        <div>
          <h1>Adrian Ionescu</h1>
          <p class="role">{E(c['role'])}</p>
        </div>
      </div>
      <p class="summary">{E(c['summary'])}</p>
      <div class="reach top-reach">
        <a class="button" href="mailto:{email}">{E(ui['email_btn'])}</a>
        <a class="button line" href="{li}" rel="noopener">LinkedIn</a>
        <a class="button line" href="mailto:{email}?subject={ui['cv_subject']}">{E(ui['cv_btn'])}</a>
      </div>

      <ul class="areas" id="advisory">
{areas}
      </ul>
      <p class="formats">{E(c['formats'])}</p>
    </div>

    <figure class="featured" id="analysis">
      <a class="maplink" href="{feat_href}" title="{E(f.get('button', ''))}"><img src="{r}assets/img/moldova-891-225.svg" width="600" height="750" alt="{E(ui['map_alt'])}"></a>
      <figcaption>
        <p class="count">{count_html(f.get('count1', ''))}</p>
        <p class="count-label">{E(f.get('count1_label', ''))}</p>
        <p class="count second">{count_html(f.get('count2', ''))}</p>
        <p class="count-label">{E(f.get('count2_label', ''))}</p>
        <h2>{E(f['title'])}</h2>
        <p>{E(f['description'])}</p>
        <div class="legend"><span><i class="o"></i>{E(f.get('legend_current', ''))}</span><span><i class="n"></i>{E(f.get('legend_proposed', ''))}</span></div>
        <ul>
{flist}
        </ul>
        <a class="button" href="{feat_href}"{hl}>{E(f.get('button', ui['open']))}</a>{note}
        <p class="fnote"><a href="{r}{ui['analysis_dir']}/index.html">{E(f.get('all_link', ''))}</a></p>
      </figcaption>
    </figure>
  </div>

  <section class="block" id="track-record">
    <div class="wrap split">
      <div>
        <h2>{E(c['track_record_title'])}</h2>
        <p class="note">{E(c['track_record_intro'])}</p>
        <table class="record">
          <thead><tr>{head_row}</tr></thead>
          <tbody>
{rows}
          </tbody>
        </table>
      </div>
      <dl class="facts">
{side}
      </dl>
    </div>
  </section>

  <section class="block" id="about">
    <div class="wrap split">
      <div class="bio">
        <h2>{E(ui['about'])}</h2>
        <img class="bio-photo" src="{r}assets/img/adrian-ionescu-speaking.jpg" width="320" height="320" alt="{E(ui['speaking_alt'])}">
{about}
      </div>
      <div>
        <h2>{E(ui['contact'])}</h2>
        <p class="note">{E(c['contact_intro'])}</p>
        <p><a href="mailto:{email}">{email}</a><br><a href="{li}" rel="noopener">{E(ui['linkedin_label'])}</a></p>
        <p class="note">{E(c['location'])}</p>
      </div>
    </div>
  </section>
</main>

"""
    return out + footer(lang)


# ---------------------------------------------------------------- analysis pages
def meta_line(a: dict, lang: str) -> str:
    country = a.get(f"country_{lang}") or a.get("country_en") or ""
    year = str(a.get("year") or "").strip()
    text = E(country + (f", {year}" if year else ""))
    if a["status"] == "in-progress":
        text += f' <span class="badge">{E(UI[lang]["in_progress"])}</span>'
    return text


def part_items(a: dict, lang: str, root: str) -> str:
    items = []
    for p in a["parts"]:
        label = p.get(f"label_{lang}") or p.get("label_en") or ""
        target = p.get("file") or p.get("link")
        items.append(f'            <li><a href="{url(target, root)}">{E(label)}</a></li>' if target
                     else f'            <li class="off">{E(label)}</li>')
    return "\n".join(items)


def analysis_index(lang: str, analyses: list[dict]) -> str:
    ui = UI[lang]
    page_dir = ui["analysis_dir"]
    r = depth_prefix(page_dir)
    other_href = r + UI[ui["other"]]["analysis_dir"] + "/index.html"
    cards, prep = [], []
    for a in analyses:
        title = a.get(f"title_{lang}") or a.get("title_en") or ""
        if a["status"] == "in-preparation":
            country = a.get(f"country_{lang}") or a.get("country_en") or ""
            prep.append(f"        <li><b>{E(country)}</b><span>{E(title)}</span></li>")
            continue
        href = analysis_href(a, lang, r)
        thumb = url(a.get("thumbnail"), r)
        img = (f'<a class="work-map" href="{href}"><img src="{thumb}" alt="{E(title)}"></a>' if thumb
               else '<span class="work-map"></span>')
        parts = part_items(a, lang, r)
        parts_html = f'\n          <ul class="work-parts">\n{parts}\n          </ul>' if parts else ""
        summary = a.get(f"summary_{lang}") or a.get("summary_en") or ""
        cards.append(f"""      <article class="work">
        {img}
        <div>
          <p class="work-meta">{meta_line(a, lang)}</p>
          <h3><a href="{href}">{E(title)}</a></h3>
          <p>{E(summary)}</p>{parts_html}
          <a class="button" href="{href}">{E(ui['open'])}</a>
        </div>
      </article>""")
    prep_html = ""
    if prep:
        prep_html = f"""
  <section class="block">
    <div class="wrap">
      <h2 class="group">{E(ui['prep'])}</h2>
      <ul class="areas prep">
{chr(10).join(prep)}
      </ul>
    </div>
  </section>"""
    canonical = f"{SITE_URL}/{page_dir}/"
    out = head(lang, r, f"{ui['analysis_title']} | Adrian Ionescu", ui["desc_home"], canonical,
               {"en": f"{SITE_URL}/analysis/", "ro": f"{SITE_URL}/ro/analize/"})
    out += "\n" + header(lang, r, "analysis", other_href) + f"""
<main>
  <div class="wrap page-head">
    <h1>{E(ui['analysis_title'])}</h1>
  </div>
  <section class="block">
    <div class="wrap">
{chr(10).join(cards)}
    </div>
  </section>{prep_html}
</main>
"""
    return out + footer(lang)


def analysis_detail(lang: str, a: dict) -> str:
    """Standard page for an analysis that has no custom dossier."""
    ui = UI[lang]
    page_dir = f"{ui['analysis_dir']}/{a['slug']}"
    r = depth_prefix(page_dir)
    other_href = r + f"{UI[ui['other']]['analysis_dir']}/{a['slug']}/index.html"
    title = a.get(f"title_{lang}") or a.get("title_en") or ""
    summary = a.get(f"summary_{lang}") or a.get("summary_en") or ""
    body = paragraphs(a.get(f"body_{lang}") or a.get("body_en"))
    thumb = url(a.get("thumbnail"), r)
    files = []
    for fobj in a["files"]:
        if fobj.get("file"):
            label = fobj.get(f"label_{lang}") or fobj.get("label_en") or Path(fobj["file"]).name
            files.append(f'          <li><a href="{url(fobj["file"], r)}">{E(label)}</a></li>')
    files_html = (f'\n        <h2>{E(ui["downloads"])}</h2>\n        <ul class="plain">\n' + "\n".join(files) + "\n        </ul>") if files else ""
    parts = part_items(a, lang, r)
    parts_html = (f'\n        <h2>{E(ui["contents"])}</h2>\n        <ul class="plain">\n{parts}\n        </ul>') if parts else ""
    img_html = f'<img class="detail-img" src="{thumb}" alt="{E(title)}">' if thumb else ""
    canonical = f"{SITE_URL}/{page_dir}/"
    out = head(lang, r, f"{title} | Adrian Ionescu", summary, canonical,
               {"en": f"{SITE_URL}/analysis/{a['slug']}/", "ro": f"{SITE_URL}/ro/analize/{a['slug']}/"})
    out += "\n" + header(lang, r, "analysis", other_href) + f"""
<main>
  <div class="wrap page-head">
    <p class="work-meta">{meta_line(a, lang)}</p>
    <h1>{E(title)}</h1>
    <p class="summary">{E(summary)}</p>
  </div>
  <section class="block">
    <div class="wrap split">
      <div class="bio">
{body}
      </div>
      <div>
        {img_html}{files_html}{parts_html}
      </div>
    </div>
  </section>
</main>
"""
    return out + footer(lang)


# ---------------------------------------------------------------- build
def copy_static() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for item in ROOT.iterdir():
        if item.name in EXCLUDE or item.name in GENERATED:
            continue
        dest = OUT / item.name
        if item.is_dir():
            shutil.copytree(item, dest)
        else:
            shutil.copy2(item, dest)


def write(rel: str, text: str) -> None:
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main() -> None:
    data = yaml.safe_load((ROOT / "content/home.yml").read_text(encoding="utf-8"))
    analyses = load_analyses()
    copy_static()

    write("index.html", home_page("en", data, analyses))
    write("ro/index.html", home_page("ro", data, analyses))
    write("analysis/index.html", analysis_index("en", analyses))
    write("ro/analize/index.html", analysis_index("ro", analyses))

    urls = ["/", "/ro/", "/analysis/", "/ro/analize/"]
    for a in analyses:
        if a["status"] == "in-preparation":
            continue
        if a.get("page_link"):
            urls.append("/" + a["page_link"].replace("index.html", ""))
        else:
            write(f"analysis/{a['slug']}/index.html", analysis_detail("en", a))
            write(f"ro/analize/{a['slug']}/index.html", analysis_detail("ro", a))
            urls += [f"/analysis/{a['slug']}/", f"/ro/analize/{a['slug']}/"]

    sitemap = "\n".join(f"  <url><loc>{SITE_URL}{u}</loc></url>" for u in dict.fromkeys(urls))
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + sitemap + "\n</urlset>\n")
    print(f"Built {len(analyses)} analyses into {OUT}")


if __name__ == "__main__":
    main()
