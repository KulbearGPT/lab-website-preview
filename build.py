#!/usr/bin/env python3
"""Build the static lab website from a LabHub export. See FORMAT.md.

    python3 build.py initial out --base-url https://example.github.io
"""
import argparse
import html
import json
import re
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
LAB = "Vision and Learning Lab"
LAB_FULL = "Vision and Learning Lab, University of Alberta"
ABOUT = (
    "The Vision and Learning Lab at the University of Alberta, led by Dr. Li Cheng, "
    "conducts research in computer vision and its applications."
)
HOME_DESCRIPTION = (
    "Explore computer vision research on human motion, 3D generation and medical imaging "
    "at Dr. Li Cheng’s Vision and Learning Lab, University of Alberta."
)
OPENINGS = "We have open positions for Postdoctoral Fellows, PhD/MSc students, and on-site research interns."
LAB_PHOTOS = (
    ("lab/dinner-2026", "Lab members at dinner in December 2026"),
    ("lab/seattle-2024", "The group at dinner during CVPR 2024 in Seattle"),
    ("lab/dinner-2025", "Lab members around a round table in December 2025"),
    ("group-lunch", "Lab members smiling at the camera from both sides of a long lunch table"),
    ("lab/dinner-2026-b", "The December 2026 dinner seen from the end of the table"),
    ("lab/lunch-2023", "Lab members at lunch in December 2023"),
    ("lab/dinner-2025-b", "The group gathered under a lantern at the December 2025 dinner"),
)
GITHUB = "https://github.com/Vision-and-Learning-Lab-UAlberta"
AREAS = (
    "Human pose and motion",
    "3D and image generation",
    "Segmentation and saliency",
    "Video, tracking and scenes",
    "Biomedical imaging",
    "Learning methods",
)
KINDS = ("Papers", "People", "Awards")
POSITIONS = {
    "postdoc": "Postdoctoral Fellow",
    "phd": "PhD Student",
    "visiting_phd": "Visiting PhD Student",
    "msc": "MSc Student",
    "engineer": "Research Engineer",
    "intern": "Research Intern",
}
MEMBER_GROUPS = (
    ("Postdoctoral Fellows", ("postdoc",)),
    ("PhD Students", ("phd", "visiting_phd")),
    ("MSc Students", ("msc",)),
    ("Research Engineers", ("engineer",)),
    ("Research Interns", ("intern",)),
)
ALUMNI_GROUPS = (
    ("Postdoctoral Fellows", ("postdoc",)),
    ("PhD and Visiting PhD Students", ("phd", "visiting_phd")),
    ("MSc Students", ("msc",)),
    ("Research Engineers", ("engineer",)),
    ("Research Interns", ("intern",)),
)
LINKS = {
    "homepage": "Homepage",
    "scholar": "Google Scholar",
    "github": "GitHub",
    "linkedin": "LinkedIn",
}
NAV = (
    ("publications", "Publications"),
    ("people", "People"),
    ("journal-club", "Journal Club"),
    ("news", "News"),
)
# Papers before this year predate the current lab, so a matching name is someone else.
NAMES_FROM = 2018
KEY = re.compile(r"[a-z0-9_-]+\Z")
IMAGE = re.compile(r"(people|publications)/[A-Za-z0-9_-]+\.(jpg|png|webp)\Z")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


class Invalid(Exception):
    pass


def e(value):
    return html.escape(str(value), quote=True)


def web(url):
    """The address if it is a plain web link, else an empty string."""
    try:
        parts = urlsplit(str(url).strip())
    except ValueError:
        return ""
    return str(url).strip() if parts.scheme in ("http", "https") and parts.netloc else ""


def day(value):
    d = date.fromisoformat(value)
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def short(text, limit=155):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:.") + "…"


def check(data, images):
    """Refuse bad input before anything is written."""
    if data.get("version") != 1:
        raise Invalid("site.json is not version 1")

    def need(ok, message):
        if not ok:
            raise Invalid(message)

    for key in ("people", "publications", "talks", "news"):
        need(isinstance(data.get(key), list) and data[key], f"{key} is missing or empty")
    for kind, records, fields in (
        ("person", data["people"], ("id", "slug")),
        ("publication", data["publications"], ("id",)),
    ):
        for field in fields:
            seen = set()
            for r in records:
                value = r[field]
                need(isinstance(value, str) and KEY.match(value), f"Bad {kind} {field}: {value!r}")
                need(value not in seen, f"Duplicate {kind} {field}: {value}")
                seen.add(value)
    need(sum(p["group"] == "director" for p in data["people"]) == 1, "Expected one director")
    for p in data["people"]:
        need(p["name"].strip(), f"No name for {p['id']}")
        need(p["group"] in ("director", "member", "alumni"), f"Bad group for {p['id']}")
        need(p["group"] == "director" or p["position"] in POSITIONS, f"Bad position for {p['id']}")
        need(len(p["topics"]) <= 3, f"More than three topics for {p['id']}")
        for item in p.get("education") or []:
            ok = all(isinstance(item.get(k), str) for k in ("degree", "institution", "years"))
            need(ok and item["degree"].strip() and item["institution"].strip(), f"Bad education for {p['id']}")
    for r in data["publications"]:
        need(r["area"] in AREAS, f"Bad area for {r['id']}")
        need(isinstance(r["year"], int) and r["title"].strip(), f"Bad publication {r['id']}")
    for r in data["news"]:
        need(r["kind"] in KINDS, f"Bad kind of news: {r['kind']!r}")
    for r in data["talks"] + data["news"]:
        date.fromisoformat(r["date"])
    for path in [p["portrait"] for p in data["people"]] + [r["image"] for r in data["publications"]]:
        if path:
            need(IMAGE.match(path), f"Bad image path: {path!r}")
            need((images / path).is_file(), f"Missing image: {path}")


JOURNALS = {
    "ACM TOMM": "ACM Transactions on Multimedia Computing, Communications, and Applications",
    "IJCV": "International Journal of Computer Vision",
    "JoVE": "Journal of Visualized Experiments",
    "MIA": "Medical Image Analysis",
    "MedIA": "Medical Image Analysis",
    "TCSVT": "IEEE Transactions on Circuits and Systems for Video Technology",
    "TIP": "IEEE Transactions on Image Processing",
    "TMI": "IEEE Transactions on Medical Imaging",
    "TMM": "IEEE Transactions on Multimedia",
    "TNNLS": "IEEE Transactions on Neural Networks and Learning Systems",
    "TPAMI": "IEEE Transactions on Pattern Analysis and Machine Intelligence",
    **{x: x for x in ("Nature Methods", "Pattern Recognition", "PLoS Computational Biology",
                       "IEEE Transactions on Big Data")},
}
CONFERENCES = {"AAAI", "ACL", "ACM Multimedia", "BMVC", "CVPR", "ECCV", "EMNLP",
               "ICCV", "ICLR", "ICME", "MICCAI", "NeurIPS"}

# Only patch these exact, misassigned legacy links. Later LabHub edits take precedence.
LEGACY_LINKS = {
    ("li-et-al-nature-23", "https://link.springer.com/book/10.1007/978-3-031-16876-5"):
        "https://www.nature.com/articles/s41592-023-01848-5",
    ("li-et-al-nature-23", "https://doi.org/https://doi.org/10.1101/2022.05.10.491406"):
        "https://doi.org/10.1038/s41592-023-01848-5",
    ("li-et-al-springer-22", "https://doi.org/10.1109/TNNLS.2020.3045082"):
        "https://doi.org/10.1007/978-3-031-16876-5",
    ("shihao_eventhpe_2021", "https://openaccess.thecvf.com/content/ICCV2021/papers/"
     "Badamdorj_Joint_Visual_and_Audio_Learning_for_Video_Highlight_Detection_ICCV_2021_paper.pdf"):
        "https://openaccess.thecvf.com/content/ICCV2021/papers/"
        "Zou_EventHPE_Event-Based_3D_Human_Pose_and_Shape_Estimation_ICCV_2021_paper.pdf",
}


def publication_venue(paper):
    name = paper["venue"].split(",", 1)[0].strip()
    name = re.sub(r"\s+\d{4}\b", "", name)
    if paper["id"] == "li-et-al-springer-22":
        return "proceedings", name
    if name in JOURNALS:
        return "article", JOURNALS[name]
    if name.removesuffix(" workshop") in CONFERENCES:
        return "inproceedings", name
    return "misc", name


def publication_doi(url):
    # The legacy BibTeX entry supplies the DOI for this IEEE document.
    if url == "https://ieeexplore.ieee.org/document/9743297":
        return "10.1109/TMM.2022.3162469"
    match = re.fullmatch(
        r"https?://(?:(?:dx\.)?doi\.org|dl\.acm\.org/doi(?:/abs)?|link\.springer\.com/(?:article|book))/"
        r"(10\.\d{4,9}/[-\w.;()/]+)(?:[?#].*)?", url, re.I
    )
    # A preprint DOI must not be assigned to the published version.
    return match[1] if match and not match[1].startswith("10.48550/") else ""


def local_pdf(page, url):
    # Scholar only accepts a full-text PDF in the abstract page's own directory.
    if not url.startswith(page) or "/" in url[len(page):].split("?")[0]:
        return False
    return bool(re.fullmatch(r"[\w.-]+\.pdf", urlsplit(url[len(page):]).path, re.I))


def tex(text):
    parts = {"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(parts.get(c, "\\" + c if c in "{}%#&_$" else c) for c in " ".join(text.split()))


def bibtex(paper, kind, name, url, doi):
    people = " and ".join("others" if a == "et al." else tex(a) for a in paper["authors"])
    fields = {"title": "{" + tex(paper["title"]) + "}",
              "editor" if kind == "proceedings" else "author": people,
              "year": str(paper["year"])}
    if kind != "proceedings" and name:
        fields[{"article": "journal", "inproceedings": "booktitle"}.get(kind, "howpublished")] = tex(name)
    if doi:
        fields["doi"] = doi
    fields["url"] = url
    values = ",\n".join(f"  {key} = {{{value}}}" for key, value in fields.items())
    return f"@{kind}{{{paper['id']},\n{values}\n}}\n"


class Site:
    def __init__(self, data, out, base, *, noindex=False):
        self.d, self.out, self.base = data, out, base.rstrip("/")
        self.noindex = noindex or self.base == "https://kulbeargpt.github.io/lab-website-preview"
        self.icons = json.loads((HERE / "template/icons.json").read_text())
        self.urls = []
        people = data["people"]
        self.director = next(p for p in people if p["group"] == "director")
        self.names = {}
        for p in people:
            for name in {p["name"], p["name_on_papers"] or p["name"]}:
                if name in self.names:
                    raise Invalid(f"Two people are called {name}")
                self.names[name] = p
        # Also accept earlier LabHub exports, which included the full archive.
        self.pubs = sorted((r.copy() for r in data["publications"] if r["year"] >= 2018), key=lambda r: -r["year"])
        for paper in self.pubs:
            paper["links"] = [
                {**link, "url": LEGACY_LINKS.get((paper["id"], link["url"]), link["url"])}
                for link in paper["links"]
            ]
            paper["venue"] = re.sub(r"\s*(?:,\s*oral(?: presentation)?|\(oral(?: presentation)?\))$", "",
                                    paper["venue"].strip(), flags=re.I)
        self.talks = sorted(data["talks"], key=lambda r: r["date"], reverse=True)
        self.news = sorted((r.copy() for r in data["news"]), key=lambda r: r["date"], reverse=True)
        for item in self.news:
            if item["kind"] == "Papers":
                item["text"] = re.sub(r" (?:\(oral\)|for oral presentation)(?=[.!?]|$)", "", item["text"], flags=re.I)
        self.papers = {p["id"]: [] for p in people}
        for r in self.pubs:
            for p in self.authors(r):
                self.papers[p["id"]].append(r)

    # Shared pieces

    def author(self, name, year):
        p = self.names.get(name)
        return p if p and (year >= NAMES_FROM or p["group"] == "director") else None

    def authors(self, r):
        found = (self.author(name, r["year"]) for name in r["authors"])
        return list({p["id"]: p for p in found if p}.values())

    def byline(self, r, root):
        parts = []
        for name in r["authors"]:
            p = self.author(name, r["year"])
            parts.append(
                f'<a class="name" href="{root}author/{p["slug"]}/">{e(name)}</a>' if p else e(name)
            )
        return ", ".join(parts)

    def links(self, links, *, bib=False):
        good = [(x["label"], web(x["url"])) for x in links]
        body = "".join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in good if u)
        if bib:
            body += '<a href="cite.bib" download>BibTeX</a>'
        return f'<div class="links">{body}</div>' if body else ""

    def profile_links(self, p):
        body = ""
        for key, label in LINKS.items():
            url = web(p["links"].get(key) or "")
            if url:
                body += (
                    f'<a href="{e(url)}" title="{label}" aria-label="{label}, {e(p["name"])}">'
                    f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{self.icons[key]}"/></svg></a>'
                )
        return f'<div class="icons">{body}</div>' if body else ""

    def portrait(self, p, root, lazy=True):
        src = f"img/{p['portrait']}" if p["portrait"] else "img/person.jpg"
        return f'<img src="{root}{src}" alt=""{" loading=\"lazy\"" if lazy else ""}>'

    @staticmethod
    def title(p):
        if p["group"] == "director":
            return "Professor, Lab Director"
        if p["group"] == "alumni" and p["degree"]:
            text = p["degree"] + (f", {p['graduation_year']}" if p["graduation_year"] else "")
            return text + (f" ({p['degree_note']})" if p["degree_note"] else "")
        return POSITIONS[p["position"]]

    @staticmethod
    def topics(p):
        spans = "".join(f"<span>{e(t)}</span>" for t in p["topics"])
        return f'<p class="sub tops">{spans}</p>' if spans else ""

    def grouped(self, group):
        people = [p for p in self.d["people"] if p["group"] == group]
        if group == "alumni":
            people.sort(key=lambda p: (-(p["graduation_year"] or 0), p["name"].casefold()))
            headings = ALUMNI_GROUPS
        else:
            people.sort(key=lambda p: p["name"].casefold())
            headings = MEMBER_GROUPS
        for heading, positions in headings:
            chosen = [p for p in people if p["position"] in positions]
            if chosen:
                yield heading, chosen

    def pub_row(self, r, root, level="h3"):
        fit = "" if r["featured"] == 1 else " c"
        image = (
            f'<img class="fig{fit}" src="{root}img/{r["image"]}" alt="" loading="lazy">' if r["image"] else ""
        )
        who = " ".join(p["slug"] for p in self.authors(r))
        return (
            f'<article class="row" data-pick="{e(r["area"])}" data-who="{who}"><div>'
            f'<p class="venue">{e(r["venue"])}</p>'
            f'<{level}><a class="name" href="{root}publication/{r["id"]}/">{e(r["title"])}</a></{level}>'
            f'<p class="sub">{self.byline(r, root)}</p>{self.links(r["links"])}</div>{image}</article>'
        )

    @staticmethod
    def by_year(rows, year, render):
        years = {}
        for r in rows:
            years.setdefault(year(r), []).append(render(r))
        return "".join(
            f'<section class="yr"><h2>{y}</h2><div>{"".join(items)}</div></section>'
            for y, items in years.items()
        )

    @staticmethod
    def chips(label, first, names):
        buttons = f'<button type="button" value="" aria-pressed="true">{first}</button>' + "".join(
            f'<button type="button" value="{e(n)}" aria-pressed="false">{e(n)}</button>' for n in names
        )
        return f'<div class="chips" id="chips" role="group" aria-label="{label}">{buttons}</div>'

    @staticmethod
    def filtered(tools, word, n, rows):
        return (
            f'<div class="g tools" hidden>{tools}</div><div class="g list light">'
            f'<p class="count" id="count" role="status" data-word="{word}">{n} {word}s</p>'
            f'<div id="list">{rows}</div>'
            '<p id="none" hidden>Nothing matches. Try a shorter search or clear the filters.</p></div>'
        )

    # Page shell

    def page(self, path, title, description, body, section="", ld=None, meta="", image="img/group-lunch.jpg"):
        """Write one page. `path` is "" for the homepage, else "people/"."""
        root = "../" * path.count("/")
        url = f"{self.base}/{path}"
        full = LAB_FULL if not path else f"{title} | {LAB_FULL}"
        nav = "".join(
            f'<a href="{root}{key}/"{" aria-current=\"page\"" if key == section else ""}>{label}</a>'
            for key, label in NAV
        )
        share = f'<meta property="og:image" content="{e(self.base)}/{image}">\n' if image else ""
        if image:
            share += f'<meta name="twitter:image" content="{e(self.base)}/{image}">\n'
        data = ""
        if ld:
            text = json.dumps({"@context": "https://schema.org", **ld}, ensure_ascii=False)
            data = f'<script type="application/ld+json">{text.replace("<", chr(92) + "u003c")}</script>\n'
        line = f"<b>Join the lab</b> {e(OPENINGS)}"
        copy = f'<span aria-hidden="true">{line}</span>'
        notice = (
            '<aside class="notice" aria-label="Openings"><a class="run" href="mailto:lcheng5@ualberta.ca">'
            f"<p><span>{line}</span>{copy * 2}</p><p aria-hidden=\"true\">{copy * 3}</p></a>"
            '<label><input type="checkbox" aria-label="Pause the scrolling notice"><i></i></label></aside>\n'
        )
        text = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(full)}</title>
<meta name="description" content="{e(short(description))}">
<link rel="canonical" href="{e(url)}">
<meta name="twitter:card" content="{"summary_large_image" if image else "summary"}">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(short(description))}">
<meta property="og:type" content="{"article" if section == "publications" and ld else "website"}">
<meta property="og:site_name" content="{LAB_FULL}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(short(description))}">
<meta property="og:url" content="{e(url)}">
{share}{meta}{data}<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo+Narrow:wght@600;700&amp;family=Archivo:wght@400;500;600;700&amp;display=swap">
<link rel="stylesheet" href="{root}style.css">
</head>
<body>
{notice}<header class="g"><a class="brand" href="{root or "./"}">{LAB}</a>
<nav aria-label="Main">{nav}</nav></header>
<main>
{body}
</main>
<footer class="g"><div><h2>Join the lab</h2><p>{e(OPENINGS)}</p></div><div>Department of Electrical and Computer Engineering<br>University of Alberta<br><a href="{GITHUB}">GitHub</a></div></footer>
<script src="{root}site.js"></script>
</body>
</html>
"""
        self.write(f"{path}index.html", text)
        self.urls.append(url)

    def write(self, path, text):
        target = self.out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if self.noindex and path.endswith(".html") and 'name="robots"' not in text:
            text = text.replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta name="robots" content="noindex">', 1)
        target.write_text(text, encoding="utf-8")

    # Pages

    def home(self):
        featured = sorted((r for r in self.pubs if r["featured"]), key=lambda r: r["featured"])
        top, rest = (featured[:1], featured[1:9])
        news = lambda rows, tag: "".join(  # noqa: E731
            f'<{tag}><time datetime="{r["date"]}">{day(r["date"])}</time>{e(r["text"])}</{tag}>' for r in rows
        )
        lead = ""
        for r in top:
            figure = (
                f'<figure><img src="img/{r["image"]}" alt="{e(r["image_alt"])}"></figure>' if r["image"] else ""
            )
            lead = (
                f'<div class="top">{figure}<div><p class="venue">{e(r["venue"])}</p>'
                f'<h3><a class="name" href="publication/{r["id"]}/">{e(r["title"])}</a></h3>'
                f'<p class="sub">{self.byline(r, "")}</p>{self.links(r["links"])}</div></div>'
            )
        pubs = "".join(
            '<article class="pub">'
            + (f'<img class="fig c" src="img/{r["image"]}" alt="{e(r["image_alt"])}">' if r["image"] else "")
            + f'<div><p class="venue">{e(r["venue"])}</p>'
            f'<h3><a class="name" href="publication/{r["id"]}/">{e(r["title"])}</a></h3>'
            f'<p class="sub" style="margin-top:7px;font-size:16px">{self.byline(r, "")}</p>'
            f"{self.links(r['links'])}</div></article>"
            for r in rest
        )
        talks = ""
        for t in self.talks[:6]:
            d = date.fromisoformat(t["date"])
            talks += (
                f'<div class="talk"><div class="date">{d.day}<small>{MONTHS[d.month - 1]}</small></div>'
                f'<div><b>{e(t["title"])}</b><span class="sub">{e(t["speakers"])}</span>'
                f"{self.links(t['links'])}</div></div>"
            )
        small = lambda p, tag: (  # noqa: E731
            f'<div>{self.portrait(p, "")}<{tag}><b><a class="name" href="author/{p["slug"]}/">{e(p["name"])}</a></b>'
            f"<span>{e(self.title(p))}</span></{tag}></div>"
        )
        team = "".join(small(p, "span") for _, group in self.grouped("member") for p in group)
        alumni = "".join(
            f'<div>{self.portrait(p, "")}<b><a class="name" href="author/{p["slug"]}/">{e(p["name"])}</a></b>'
            f"<span>{e(self.title(p))}</span></div>"
            for _, group in self.grouped("alumni")
            for p in group
        )
        photos = "".join(
            f'<img src="img/{name}.jpg" alt="{e(alt)}" '
            + ('aria-hidden="true" fetchpriority="low">' if i else 'fetchpriority="high">')
            for i, (name, alt) in enumerate(LAB_PHOTOS)
        )
        pi = self.director
        body = f"""<section class="hero">
<div class="copy" style="padding-left:max(18px,min(5vw,72px),calc((100vw - 1480px)/2))"><h1>Teaching machines to see people, objects and scenes</h1>
<p>{e(ABOUT)}</p></div>
<div class="photo" id="lab-photos" role="region" aria-roledescription="carousel" aria-label="Lab photos">
{photos}
<div class="photo-controls" hidden><button type="button" class="photo-toggle"></button></div>
</div>
</section>
<section class="bar g"><div class="head"><h2>Latest news</h2><a href="news/">All news</a></div><ul>{news(self.news[:3], "li")}</ul></section>
<section class="g s lead"><div class="head"><h2>Recent highlighted publications</h2><a href="publications/">All {len(self.pubs)} publications</a></div>{lead}</section>
<div class="g s main light"><div id="pubs">{pubs}</div>
<aside><section><h2>Journal Club</h2><div class="box">{talks}<a class="more" href="journal-club/">Full talk archive</a></div></section>
<section class="news" style="margin-top:46px"><h2>Earlier news</h2>{news(self.news[3:8], "p")}</section></aside></div>
<section class="people g s"><div class="head"><h2>People</h2><a href="people/">Profiles and links</a></div><div class="pg"><div class="pi">{self.portrait(pi, "")}<h3><a class="name" href="author/{pi["slug"]}/">{e(pi["name"])}</a></h3><p class="sub">{self.title(pi)}</p></div><div class="team">{team}</div></div>
<div class="alum"><h3>Alumni</h3><div class="ag">{alumni}</div></div></section>"""
        ld = {
            "@type": "ResearchOrganization",
            "name": LAB,
            "alternateName": LAB_FULL,
            "url": f"{self.base}/",
            "description": HOME_DESCRIPTION,
            "image": f"{self.base}/img/group-lunch.jpg",
            "parentOrganization": {"@type": "CollegeOrUniversity", "name": "University of Alberta"},
            "sameAs": [GITHUB],
        }
        self.page("", LAB, HOME_DESCRIPTION, body, ld=ld)

    def publications(self):
        lab = sorted((p for p in self.d["people"] if self.papers[p["id"]]), key=lambda p: p["name"].casefold())
        options = "".join(f'<option value="{p["slug"]}">{e(p["name"])}</option>' for p in lab)
        tools = (
            '<div class="find"><label for="q">Search titles, authors or venues</label>'
            '<input id="q" type="search" autocomplete="off"></div>'
            '<div class="find"><label for="who">Lab author</label>'
            f'<select id="who"><option value="">Everyone</option>{options}</select></div>'
            + self.chips("Research area", "All areas", AREAS)
        )
        earlier = '<p id="earlier-work">This collection starts in 2018.'
        scholar = web(self.director["links"].get("scholar"))
        if scholar:
            earlier += f' <a href="{e(scholar)}">Find earlier work on Google Scholar</a>.'
        earlier += "</p>"
        first = min(r["year"] for r in self.pubs)
        lead = f"{len(self.pubs)} papers, books and edited volumes since {first}."
        rows = self.by_year(self.pubs, lambda r: r["year"], lambda r: self.pub_row(r, "../"))
        body = f'<div class="band g"><h1>Publications</h1><p>{lead}</p>{earlier}</div>' + self.filtered(
            tools, "publication", len(self.pubs), rows
        )
        about = f"{lead} Computer vision and machine learning research by the {LAB_FULL}."
        self.page("publications/", "Publications", about, body, "publications")
        for r in self.pubs:
            self.publication(r)

    def publication(self, r):
        root, path = "../../", f"publication/{r['id']}/"
        figure = (
            f'<figure><img src="{root}img/{r["image"]}" alt="{e(r["image_alt"])}"></figure>' if r["image"] else ""
        )
        abstract = f"<h2>Abstract</h2><p>{e(r['abstract'])}</p>" if r["abstract"] else ""
        url = f"{self.base}/{path}"
        kind, venue = publication_venue(r)
        sources = [address for link in r["links"] if link["label"].lower() in ("paper", "doi", "pdf")
                   and (address := web(link["url"]))]
        doi = next((d for link in sources if (d := publication_doi(link))), "")
        self.write(path + "cite.bib", bibtex(r, kind, venue, url, doi))
        links = self.links(r["links"], bib=True)
        body = (
            f'<article><div class="band paper g"><p>{e(r["venue"])}</p><h1>{e(r["title"])}</h1>'
            f"<p>{self.byline(r, root)}</p></div>"
            f'<div class="g s article light">{figure}{links}{abstract}'
            f'<p><a class="more" href="{root}publications/">All publications</a></p></div></article>'
        )
        about = r["abstract"] or f"{r['title']}. {', '.join(r['authors'])}. {r['venue']}."
        names = [a for a in r["authors"] if a != "et al."]
        meta = f'<meta name="citation_title" content="{e(r["title"])}">\n' + "".join(
            f'<meta name="citation_author" content="{e(a)}">\n' for a in names
        )
        meta += f'<meta name="citation_publication_date" content="{r["year"]}">\n'
        ld = {
            "@type": "ScholarlyArticle",
            "headline": r["title"],
            "author": [{"@type": "Person", "name": a} for a in names],
            "datePublished": str(r["year"]),
            "url": url,
        }
        if kind == "article":
            meta += f'<meta name="citation_journal_title" content="{e(venue)}">\n'
            ld["isPartOf"] = {"@type": "Periodical", "name": venue}
        elif kind in ("inproceedings", "proceedings"):
            meta += f'<meta name="citation_conference_title" content="{e(venue)}">\n'
            ld["isPartOf"] = {"@type": "CreativeWork", "name": venue}
        if kind == "proceedings":
            ld["@type"] = "Book"
            ld["editor"] = ld.pop("author")
        if doi:
            meta += f'<meta name="citation_doi" content="{e(doi)}">\n'
            ld["identifier"] = f"https://doi.org/{doi}"
        if sources:
            ld["sameAs"] = sources
        for link in sources:
            if local_pdf(url, link):
                meta += f'<meta name="citation_pdf_url" content="{e(link)}">\n'
        if r["abstract"]:
            ld["abstract"] = r["abstract"]
        image = f"img/{r['image']}" if r["image"] else "img/group-lunch.jpg"
        self.page(path, f"{r['title']} | {r['venue']}", about, body, "publications", ld, meta, image)

    def people(self):
        root, pi = "../", self.director
        bio = self.paragraphs(pi["biography"])
        name = lambda p: f'<a class="name" href="{root}author/{p["slug"]}/">{e(p["name"])}</a>'  # noqa: E731
        members = alumni = ""
        for heading, group in self.grouped("member"):
            cards = "".join(
                f'<article>{self.portrait(p, root)}<h4>{name(p)}</h4><p class="role">{e(self.title(p))}</p>'
                f"{self.topics(p)}{self.profile_links(p)}</article>"
                for p in group
            )
            members += f'<h3 class="grp">{heading}</h3><div class="cards">{cards}</div>'
        for heading, group in self.grouped("alumni"):
            cards = "".join(
                f"<div>{self.portrait(p, root)}<b>{name(p)}</b><span>{e(self.title(p))}</span>"
                + (f'<span class="now">Now: {e(p["current_role"])}</span>' if p["current_role"] else "")
                + f"{self.topics(p)}{self.profile_links(p)}</div>"
                for p in group
            )
            alumni += f'<h3 class="grp">{heading}</h3><div class="ag big">{cards}</div>'
        body = f"""<div class="band g"><h1>People</h1></div>
<section class="g s dir light">{self.portrait(pi, root, False)}<div><h2>{name(pi)}</h2><p class="role">{self.title(pi)}</p>{bio}{self.education(pi, "h3")}{self.profile_links(pi)}</div></section>
<section class="g members"><h2>Members</h2><div>{members}</div></section>
<section class="people g s"><h2>Alumni</h2><div>{alumni}</div></section>
<section class="g photos"><h2>Group photos</h2><div><img src="../img/group-lunch.jpg" width="2000" height="1500" alt="Lab members at a long lunch table" loading="lazy"><img src="../img/group-table.jpg" width="1400" height="1050" alt="The same lunch, photographed from the other end of the table" loading="lazy"><img src="../img/group-dinner.jpg" width="1400" height="1050" alt="Lab members around a wooden table at a restaurant" loading="lazy"></div></section>"""
        about = f"Researchers, students and alumni of the {LAB_FULL}, led by Dr. {pi['name']}."
        self.page("people/", "People", about, body, "people")
        for p in self.d["people"]:
            self.person(p)

    @staticmethod
    def education(p, tag):
        rows = "".join(
            f'<li><b>{e(x["degree"])}</b><span>{e(x["institution"])}{", " + e(x["years"]) if x["years"] else ""}</span></li>'
            for x in p.get("education") or []
        )
        return f'<{tag} class="edh">Education</{tag}><ul class="edu">{rows}</ul>' if rows else ""

    @staticmethod
    def paragraphs(text):
        # Old biographies contain Markdown links; keep only their words.
        text = re.sub(r"\[([^\]]*)\]\([^)\s]*\)", r"\1", text).replace("\r", "")
        return "".join(f"<p>{e(' '.join(x.split()))}</p>" for x in re.split(r"\n\s*\n", text) if x.strip())

    def person(self, p):
        root, path = "../../", f"author/{p['slug']}/"
        title, papers = self.title(p), self.papers[p["id"]]
        former = "Alumni, " if p["group"] == "alumni" else ""
        now = f'<p class="now">Now: {e(p["current_role"])}</p>' if p["current_role"] else ""
        shown = papers[:30]
        more = (
            f'<p><a class="more" href="{root}publications/?author={p["slug"]}">All publications by {e(p["name"])}</a></p>'
            if len(papers) > len(shown)
            else ""
        )
        rows = self.by_year(shown, lambda r: r["year"], lambda r: self.pub_row(r, root))
        body = (
            f'<section class="g s dir light">{self.portrait(p, root, False)}<div><h1>{e(p["name"])}</h1>'
            f'<p class="role">{former}{e(title)}</p>{now}{self.topics(p)}{self.paragraphs(p["biography"])}'
            f"{self.education(p, 'h2')}{self.profile_links(p)}</div></section>"
        )
        if rows:
            body += f'<section class="g list light"><h2>Publications with the lab</h2>{rows}{more}</section>'
        role = f"{title}, {LAB_FULL}." if p["group"] != "alumni" else f"{title}, alumni of the {LAB_FULL}."
        about = f"{p['name']}. {role}"
        if p["topics"]:
            about += f" Research: {', '.join(p['topics'])}."
        me = {"@type": "Person", "name": p["name"], "url": f"{self.base}/{path}"}
        org = {"@type": "ResearchOrganization", "name": LAB_FULL, "url": f"{self.base}/"}
        if p["group"] == "alumni":
            me["alumniOf"] = org
        else:
            me.update(jobTitle=title, affiliation=org)
        if p["portrait"]:
            me["image"] = f"{self.base}/img/{p['portrait']}"
        if p["topics"]:
            me["knowsAbout"] = p["topics"]
        same = [web(u) for u in p["links"].values() if u and web(u)]
        if same:
            me["sameAs"] = same
        image = f"img/{p['portrait']}" if p["portrait"] else "img/group-lunch.jpg"
        self.page(path, p["name"], about, body, "people", {"@type": "ProfilePage", "mainEntity": me}, image=image)

    def dated(self, r, pick, text):
        d = date.fromisoformat(r["date"])
        return (
            f'<article class="row plain" data-pick="{e(pick)}"><time datetime="{r["date"]}">'
            f"{MONTHS[d.month - 1]} {d.day}</time><div>{text}</div></article>"
        )

    def journal_club(self):
        year = lambda t: t["date"][:4]  # noqa: E731
        years = list(dict.fromkeys(year(t) for t in self.talks))
        tools = (
            '<div class="find"><label for="q">Search talks or speakers</label>'
            '<input id="q" type="search" autocomplete="off"></div>' + self.chips("Year", "All years", years)
        )
        rows = self.by_year(
            self.talks,
            year,
            lambda t: self.dated(
                t,
                year(t),
                f'<h3>{e(t["title"])}</h3><p class="sub">{e(t["speakers"])}'
                f"{', ' + e(t['note']) if t['note'] else ''}</p>{self.links(t['links'])}",
            ),
        )
        lead = "Lab members present recent papers and share their slides."
        body = f'<div class="band g"><h1>Journal Club</h1><p>{lead}</p></div>' + self.filtered(
            tools, "talk", len(self.talks), rows
        )
        about = f"Talks and slides on recent computer vision papers from the {LAB_FULL}."
        self.page("journal-club/", "Journal Club", about, body, "journal-club")

    def news_page(self):
        rows = self.by_year(
            self.news, lambda r: r["date"][:4], lambda r: self.dated(r, r["kind"], e(r["text"]))
        )
        body = '<div class="band g"><h1>News</h1></div>' + self.filtered(
            self.chips("Kind of news", "All news", KINDS), "item", len(self.news), rows
        )
        about = f"Accepted papers, new members and awards at the {LAB_FULL}."
        self.page("news/", "News", about, body, "news")

    def redirects(self):
        """Old Hugo addresses that have no page of their own any more."""
        for old, new in json.loads((HERE / "template/redirects.json").read_text()).items():
            if (self.out / old / "index.html").exists():
                continue
            to = "../" * (old.count("/") + 1) + (f"{new}/" if new else "")
            if old.startswith("publication/") and new == "publications":
                to += "#earlier-work"
            url = f"{self.base}/{new + '/' if new else ''}"
            self.write(
                f"{old}/index.html",
                f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{LAB}</title>'
                f'<link rel="canonical" href="{e(url)}"><meta http-equiv="refresh" content="0; url={e(to)}">'
                f'</head><body><a href="{e(to)}">This page has moved</a></body></html>\n',
            )

    def extras(self):
        urls = "".join(f"<url><loc>{e(u)}</loc></url>\n" for u in self.urls)
        self.write(
            "sitemap.xml",
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n',
        )
        self.write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {self.base}/sitemap.xml\n")
        self.write(".nojekyll", "")
        b = e(self.base)
        self.write(
            "404.html",
            '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
            f'<title>Page not found | {LAB_FULL}</title><link rel="stylesheet" href="{b}/style.css"></head>'
            f'<body><main class="g s"><h1>Page not found</h1><p><a class="more" href="{b}/">Go to the homepage</a></p>'
            "</main></body></html>\n",
        )

    def build(self, images):
        self.home()
        self.publications()
        self.people()
        self.journal_club()
        self.news_page()
        self.redirects()
        self.extras()
        for name in ("style.css", "site.js"):
            shutil.copy(HERE / "template" / name, self.out / name)
        shutil.copytree(HERE / "template/img", self.out / "img")
        for path in [p["portrait"] for p in self.d["people"]] + [r["image"] for r in self.pubs]:
            if path:
                target = self.out / "img" / path
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(images / path, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export", type=Path, help="folder with site.json and images/")
    parser.add_argument("out", type=Path, help="folder to create; must not exist unless built by this script")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--noindex", action="store_true", help="ask search engines to ignore this copy; for test sites")
    args = parser.parse_args()
    marker = ".built-by-lab-website"
    if args.out.exists() and not (args.out / marker).exists():
        sys.exit(f"{args.out} exists and was not built by this script")
    if not web(args.base_url):
        sys.exit("--base-url must be an http or https address")
    try:
        data = json.loads((args.export / "site.json").read_text(encoding="utf-8"))
        check(data, args.export / "images")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
            work = Path(tmp) / "site"
            work.mkdir()
            site = Site(data, work, args.base_url, noindex=args.noindex)
            site.build(args.export / "images")
            (work / marker).touch()
            if args.out.exists():
                shutil.rmtree(args.out)
            work.rename(args.out)
    except (Invalid, OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Nothing was built. {type(error).__name__}: {error}")
    print(f"{len(site.urls)} pages in {args.out}")


if __name__ == "__main__":
    main()
