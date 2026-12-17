#!/usr/bin/env python3
"""Rebuild or byte-check the editable bilingual inventory. Reads only captured files."""
import argparse
import csv
from collections import Counter, defaultdict, deque
import hashlib
from functools import lru_cache
import json
from pathlib import Path
import re
from PIL import Image
from urllib.parse import parse_qs, urlsplit, urljoin, unquote
import xml.etree.ElementTree as ET

from lxml import html

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://porta-potty.ca"
BOOK = "archive/content/"
BLOCK = set(
    "address article aside blockquote br button caption dd details div dl dt fieldset figcaption figure footer form h1 h2 h3 h4 h5 h6 header hr label li main nav ol option p pre section summary table tbody td text th thead tr ul".split()
)
MARK = dict(
    h1="# ",
    h2="## ",
    h3="### ",
    h4="#### ",
    h5="##### ",
    h6="###### ",
    li="- ",
    summary="Q. ",
    dt="• ",
    dd="  ",
)
HEAD = "//h1|//h2|//h3|//h4|//h5|//h6"
SIMPLE = re.compile(r"(?:[a-z]+://)?(?:www\.)?porta-potty\.ca(?=$|/)")


def concise(s):
    return " ".join(s.split())


def label(n):
    return concise(n.text_content())


def lines(node):
    """Flatten the authored text in order. Keep inline punctuation, section boundaries and headings."""
    seq = []

    def visit(n):
        if isinstance(n.tag, str):
            if n.tag in BLOCK:
                seq.extend(["\n", MARK.get(n.tag, "")])
            if (
                n.tag in ("a", "span")
                and n.getprevious() is not None
                and n.getprevious().tag in ("a", "span")
                and not (n.text or "").startswith(".")
            ):
                seq.append(" ")
            if n.text:
                seq.append(n.text)
            for child in n:
                visit(child)
                if child.tail:
                    seq.append(child.tail)
            if n.tag in BLOCK:
                seq.append("\n")

    visit(node)
    return "\n".join(v for v in map(concise, "".join(seq).splitlines()) if v)


def route(u):
    if not u:
        return ""
    return SIMPLE.sub("", u, 1) or "/"


def jstr(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()


def grab(seq):
    return seq[0] if seq else ""


def language(path):
    return "fr" if path == "/embed/calculator?lang=fr" or path == "/fr" or path.startswith("/fr/") else "en"


def js_list(s):
    """Convert data literals only. Quoted values stay intact. Unsupported expressions must fail."""
    token = re.compile(
        r""""(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|![01]|(?:[A-Za-z_$][\w$]*|\d+)(?=\s*:)|,\s*(?=[}\]])"""
    )

    def fix(m):
        v = m[0]
        if v[0] == '"':
            return v
        if v[0] == "'":
            return json.dumps(v[1:-1].replace("\\'", "'"))
        if v in ("!0", "!1"):
            return "true" if v == "!0" else "false"
        if v[0] == ",":
            return ""
        return json.dumps(v)

    return json.loads(token.sub(fix, s))


@lru_cache(maxsize=None)
def intrinsic(url):
    if not url.startswith(ORIGIN + "/"):
        return ""
    p = ROOT / "site" / route(url).lstrip("/")
    if not p.is_file():
        return ""
    with Image.open(p) as im:
        return f"{im.width}x{im.height}"


def flight(raw):
    """Read serialized React props and length-prefixed UTF-8 text. Never evaluate JS."""
    stream = "".join(
        json.loads(v)[1] for v in re.findall(r"self\.__next_f\.push\((\[1,.*?\])\)</script>", raw, re.S)
    )
    data = stream.encode("utf8")
    texts = {}
    for m in re.finditer(rb"([0-9a-f]+):T([0-9a-f]+),", data):
        texts[m[1].decode()] = data[m.end() : m.end() + int(m[2], 16)].decode()

    def decode(obj):
        if isinstance(obj, list):
            return [decode(v) for v in obj]
        if isinstance(obj, dict):
            return {k: decode(v) for k, v in obj.items()}
        if isinstance(obj, str):
            if obj.startswith("$$"):
                return obj[1:]
            if re.fullmatch(r"\$[0-9a-f]+", obj):
                return texts[obj[1:]]
        return obj

    output = {}

    def fields(key):
        for m in re.finditer('"' + key + '":', stream):
            yield decode(json.JSONDecoder().raw_decode(stream, m.end())[0])

    for key in ("city", "product", "kp", "products", "relatedProducts", "faqs"):
        entries = list(fields(key))
        if entries:
            assert len(entries) == 1, (key, len(entries))
            output[key] = entries[0]
    cities = [row for block in fields("cities") for row in block]
    if cities:
        output["cities"] = cities
    cards = []
    for m in re.finditer(r'\{"name":"(?:[^"\\]|\\.)*","slug":"[a-z0-9-]+","description":', stream):
        card = decode(json.JSONDecoder().raw_decode(stream, m.start())[0])
        if "index" in card:
            cards.append(card)
    if cards:
        output["cards"] = cards
    return output


def client_data():
    chunks = sorted((ROOT / "site/_next/static/chunks").glob("*.js"))

    def find(marker):
        for file in chunks:
            js = file.read_text(encoding="utf8")
            if marker in js:
                return file.relative_to(ROOT).as_posix(), js
        raise ValueError(marker)

    path, js = find('[["about","a-propos"]')
    tables = re.findall(r'\[\["[a-z0-9-]+","[a-z0-9-]+"\](?:,\["[a-z0-9-]+","[a-z0-9-]+"\])*\]', js)
    assert len(tables) == 5
    groups = dict(zip(["pages", "products", "industries", "keywords", "articles"], map(json.loads, tables)))
    menu = [js_list(v) for v in re.findall(r'\[\{href:"/(?:fr)?",label:.*?\}\](?=,\w=\[\{href:|;)', js)]
    path2, home = find('new Set(["abbotsford"')
    photos = json.loads(re.search(r'new Set\((\["abbotsford".*?\])\)', home)[1])
    path3, calc = find("monthLow:125")
    prices = js_list(re.search(r"\{standard:\{en:.*?\}\}", calc)[0])
    durations = js_list(re.search(r"\{day:\{en:.*?\}\}", calc)[0])
    formula = re.search(r'switch\(\w\)\{case"day".*?high:Math.round\(.\)\}', calc)[0]
    assert len(prices) == 6 and len(durations) == 5 and [len(l) for l in menu] == [7, 7]
    return {
        "routesSource": path,
        "routePairs": groups,
        "menus": menu,
        "photosSource": path2,
        "cityPhotos": photos,
        "calculator": {"source": path3, "units": prices, "durations": durations, "formulaText": formula},
    }


def classify(p, client, props):
    s = p.removeprefix("/fr/").lstrip("/")
    if p in ["/", "/fr"]:
        return "home"
    if s.startswith(("locations/", "emplacements/")):
        return "local-products"
    if s.startswith(("blog/", "blogue/")):
        return "articles"
    if s in ["privacy", "terms", "confidentialite", "conditions"]:
        return "legal"
    if s in ["about", "a-propos"]:
        return "company"
    if s in ["contact", "faq"]:
        return s
    if s.startswith(("free-cost-calculator", "embed/calculator")):
        return "calculator"
    for key, value in [("city", "cities"), ("product", "products"), ("kp", "keywords")]:
        if key in props:
            return value
    for key in ("industries", "products", "keywords"):
        if any(s in pair for pair in client["routePairs"][key]):
            return key
    if s in [
        "best-porta-potty-rental-companies-canada",
        "meilleures-compagnies-toilettes-portatives-canada",
        "buy-portable-toilet-canada",
        "acheter-toilette-portative-canada",
    ]:
        return "guides"
    if s in [
        "locations",
        "emplacements",
        "products",
        "produits",
        "industries",
        "cities",
        "villes",
        "blog",
        "blogue",
    ]:
        return "directories"
    return "other"


def anchors(n):
    return [
        {
            **{"href": a.get("href"), "text": label(a)},
            **{k: a.get(k) for k in ["aria-label", "hreflang", "rel", "target"] if a.get(k)},
        }
        for a in n.xpath("descendant-or-self::a[@href]")
    ]


def controls(n):
    data = []
    for el in n.xpath(".//form|.//button|.//input|.//select|.//textarea|.//label"):
        record = {"tag": el.tag, "attributes": {k: v for k, v in el.items() if k != "style"}}
        if el.tag == "select":
            record["options"] = [dict(text=label(a), **a.attrib) for a in el.xpath(".//option")]
        elif el.tag != "form":
            record["label"] = label(el)
        data.append(record)
    return data


def media(n):
    for img in n.xpath(".//img|.//video|.//audio|.//picture/source|.//video/source"):
        attrs = {
            k: v
            for k, v in img.items()
            if k in ["src", "alt", "poster", "width", "height", "sizes", "srcset", "aria-hidden", "loading"]
        }
        attrs["tag"] = img.tag
        src = attrs.get("src", "")
        attrs["original"] = parse_qs(urlsplit(src).query).get("url", [src])[0]
        yield attrs


def extract_faq(doc, props):
    buttons = [label(n) for n in doc.xpath("//button//h3")]
    faqs = props.get("faqs", [])
    assert buttons == [concise(d["question"]) for d in faqs], (buttons, faqs)
    for item in faqs:
        yield dict(
            question=concise(item["question"]), answer=concise(item["answer"]), source="accordion props"
        )
    for n in doc.xpath('//h3[not(ancestor::button) and contains(.,"?")]'):
        if n.getnext() is not None and n.getnext().tag == "p":
            yield dict(question=label(n), answer=label(n.getnext()), source="static h3 and p")


def reviews(n):
    for card in n.xpath('//svg[contains(@class,"lucide-quote")]/../..'):
        quote, name, byline = map(label, card.xpath(".//p"))
        yield dict(
            quote=quote,
            name=name,
            byline=byline,
            stars=len(card.xpath('.//svg[contains(@class,"lucide-star")]')),
        )


def field_items(doc, headings):
    for n in doc.xpath("//h2|//h3"):
        if label(n) in headings:
            return [label(row).removeprefix("✓ ") for row in n.getnext()]
    return []


def original_link(p, href):
    u = urlsplit(urljoin(ORIGIN + p, href))
    if u.hostname not in ["porta-potty.ca", "www.porta-potty.ca"]:
        return "", ""
    return (u.path or "/") + (("?" + u.query.replace(chr(39), "%27")) if u.query else ""), unquote(
        u.fragment
    )


def section_key(piece, store):
    key = digest(jstr(piece))[:16]
    assert store.setdefault(key, piece) == piece
    return key


def page(p, file, client, shared):
    raw = (ROOT / file).read_text(encoding="utf8")
    doc = html.fromstring(raw)
    seo = {
        "title": grab(doc.xpath("//title/text()")),
        "htmlLang": doc.get("lang", ""),
        "meta": [dict(n.items()) for n in doc.xpath("//meta")],
        "canonical": grab(doc.xpath('//link[@rel="canonical"]/@href')),
        "alternates": {n.get("hreflang"): n.get("href") for n in doc.xpath("//link[@hreflang]")},
        "headings": [dict(level=int(n.tag[1]), text=label(n)) for n in doc.xpath(HEAD)],
    }
    schemas = [json.loads(x) for x in doc.xpath('//script[@type="application/ld+json"]/text()')]
    seo["structuredData"] = schemas
    ids = doc.xpath("//*[@id]/@id|//a[@name]/@name")
    props = flight(raw)
    kind = classify(p, client, props)
    for item in doc.xpath("//script|//style|//template"):
        item.drop_tree()
    switch = grab(doc.xpath('//header//a[text()="FR" or text()="EN"]/@href'))
    all_links = anchors(doc)
    parts = {}
    inert = [label(n) for n in doc.xpath("//a[not(@href)]")]
    details = list(extract_faq(doc, props))
    testimonials = list(reviews(doc))
    for item in doc.xpath("//svg[not(.//text)]"):
        item.drop_tree()
    for group, query in [
        ("header", "//body/header"),
        ("footer", "//body/footer"),
        ("skip", '//body/a[@href="#main"]'),
    ]:
        for n in doc.xpath(query):
            vals = {"text": lines(n), "links": anchors(n), "controls": controls(n), "media": list(media(n))}
            for a in vals["links"]:
                if a["href"] == switch and a["text"] in ["EN", "FR"]:
                    a["href"] = "{switch}"
            assert group not in parts, (p, group)
            parts[group] = section_key(vals, shared["components"])
            n.drop_tree()
    blocks = [
        {
            "rows": [[label(c) for c in r.xpath("./th|./td")] for r in t.xpath(".//tr")],
            "caption": grab(t.xpath("./caption/text()")),
        }
        for t in doc.xpath("//table")
    ]
    specs = field_items(doc, ["Features", "Caractéristiques", "What's Included", "Ce qui est inclus"])
    if kind not in ("products", "local-products"):
        specs = []
    book = {
        "path": p,
        "url": ORIGIN + p,
        "language": language(p),
        "type": kind,
        "source": file,
        "seo": seo,
        "inertAnchors": inert,
        "components": parts,
        "switch": switch,
        "copy": lines(doc.body),
        "links": anchors(doc),
        "media": list(media(doc)),
        "controls": controls(doc),
        "tables": blocks,
        "specifications": specs,
        "faq": details,
        "reviews": testimonials,
    }
    if kind == "industries":
        book["useCases"] = field_items(doc, ["Common Use Cases", "Cas d'utilisation courants"])
        book["recommended"] = field_items(doc, ["Recommended Units", "Unités recommandées"])
    if kind == "products" and "product" in props:
        assert props["product"]["features"] == specs, (p, specs)
        book["product"] = props["product"]
        book["relatedProducts"] = [v["slug"] for v in props["relatedProducts"]]
    return book, ids, all_links, schemas, props


def article_markdown(book):
    """Keep all body text in its original order while reassembling rectangular tables."""
    text = book["url"] + "\n\n" + book["copy"].replace("\n", "\n\n") + "\n"
    for table in book["tables"]:
        rows = table["rows"]
        plain = "\n\n".join(v for row in rows for v in row)
        assert text.count(plain) == 1 and "|" not in plain and len({len(row) for row in rows}) == 1
        md = ["| " + " | ".join(row) + " |" for row in rows]
        md.insert(1, "| " + " | ".join(["---"] * len(rows[0])) + " |")
        text = text.replace(plain, "\n".join(md))
    return text


def read_sitemaps():
    sm = {}
    for row in ET.parse(ROOT / "site/sitemap.xml").getroot():
        url = route(row.find("{*}loc").text)
        assert url not in sm
        sm[url] = {
            "lastmod": row.findtext("{*}lastmod"),
            "alternates": {el.get("hreflang"): route(el.get("href")) for el in row.findall("{*}link")},
        }
    return sm


def pairs(pages, sm, client):
    groups = client["routePairs"]
    mapping = {
        "/" + en: "/fr/" + fr for key, pairs in groups.items() if key != "articles" for en, fr in pairs
    }
    mapping["/"] = "/fr"
    mapping.update({"/blog/" + en: "/fr/blogue/" + fr for en, fr in groups["articles"]})
    primary = {p: r for p, r in pages.items() if not r["canonical"] or p == r["canonical"]}
    secondary = defaultdict(list)
    for p, r in pages.items():
        if p in primary:
            continue
        can = r["canonical"]
        assert can in primary and language(can) == language(p), (p, can)
        secondary[can].append(p)
    used = set()
    for en, row in primary.items():
        if language(en) == "fr":
            continue
        fr = mapping.get(en, "")
        basis = ["client route map"] if fr else []
        if row["type"] == "cities":
            fr = "/fr" + en
            basis.append("city slug")
        if row["type"] == "local-products":
            city, product = en.split("/")[-2:]
            fr = "/fr/emplacements/" + city + "/location-" + product.removesuffix("-rental")
            basis.append("city and unit slugs")
        if not fr and row["fr_CA"] in primary:
            fr = row["fr_CA"]
        if fr:
            assert fr in primary and fr not in used, (en, fr)
            used.add(fr)
            if row["fr_CA"] == fr and primary[fr]["en_CA"] == en:
                basis.append("cross hreflang")
            if row["switch"] == fr and primary[fr]["switch"] == en:
                basis.append("switches")
        yield dict(
            en_path=en,
            fr_path=fr,
            basis=", ".join(basis) or "no paired path",
            secondary_en=" ".join(secondary[en]),
            secondary_fr=" ".join(secondary[fr]),
        )
    for fr in primary:
        if language(fr) == "fr" and fr not in used:
            yield dict(
                en_path="",
                fr_path=fr,
                basis="no English counterpart",
                secondary_en="",
                secondary_fr=" ".join(secondary[fr]),
            )


def schema_type(x):
    name = x["@type"]
    return "+".join(name) if isinstance(name, list) else name


def metrics(book, sm, links, schemas):
    p = book["path"]
    seo = book["seo"]
    meta = {row.get("property", row.get("name", "")): row.get("content", "") for row in seo["meta"]}
    names = [schema_type(node) for node in schemas]
    hs = [row["text"] for row in seo["headings"] if row["level"] == 1]
    article = next((v for v in schemas if "BlogPosting" in schema_type(v)), {})
    crumb = next((v for v in schemas if v["@type"] == "BreadcrumbList"), {})
    tel = sorted({a["href"] for a in links if a["href"].startswith(("tel:", "mailto:"))})
    return dict(
        path=p,
        language=book["language"],
        type=book["type"],
        title=seo["title"],
        description=meta.get("description", ""),
        h1=" | ".join(hs),
        h1_count=len(hs),
        sitemap=p in sm,
        lastmod=sm.get(p, {}).get("lastmod", ""),
        canonical=route(seo["canonical"]),
        robots=meta.get("robots", ""),
        googlebot=meta.get("googlebot", ""),
        noindex="noindex" in meta.get("robots", ""),
        html_lang=seo["htmlLang"],
        en_CA=route(seo["alternates"].get("en-CA")),
        fr_CA=route(seo["alternates"].get("fr-CA")),
        x_default=route(seo["alternates"].get("x-default")),
        switch=book["switch"],
        og_locale=meta.get("og:locale", ""),
        og_url=route(meta.get("og:url")),
        og_image=meta.get("og:image", ""),
        og_size=meta.get("og:image:width", "") + "x" + meta.get("og:image:height", ""),
        og_intrinsic=intrinsic(meta.get("og:image", "")),
        twitter_image=meta.get("twitter:image", ""),
        social_complete=all(
            meta.get(k)
            for k in "og:title og:description og:url og:image og:image:alt twitter:title twitter:description twitter:image twitter:card".split()
        ),
        verification="google-site-verification" in meta,
        schemas=" | ".join(names),
        jsonld_scripts=len(seo["structuredData"]),
        breadcrumbs=" > ".join(x.get("name", "") for x in crumb.get("itemListElement", [])),
        article_author=article.get("author", {}).get("name", ""),
        published=article.get("datePublished", ""),
        modified=article.get("dateModified", ""),
        faq_markup=sum(len(x.get("mainEntity", [])) for x in schemas if x.get("@type") == "FAQPage"),
        faq_controls=len(book["faq"]),
        reviews=len(book["reviews"]),
        tables=len(book["tables"]),
        media=len(book["media"]),
        contacts=" | ".join(tel),
        links=len(links),
        h2=" | ".join(h["text"] for h in seo["headings"] if h["level"] == 2),
        og_title=meta.get("og:title", ""),
        og_description=meta.get("og:description", ""),
        og_image_alt=meta.get("og:image:alt", ""),
        og_type=meta.get("og:type", ""),
        twitter_card=meta.get("twitter:card", ""),
        twitter_title=meta.get("twitter:title", ""),
        twitter_description=meta.get("twitter:description", ""),
        copy_hash=digest(book["copy"]),
        source=book["source"],
    )


def faq_rows(book, schemas):
    ui = book["faq"]
    ld = [x for elem in schemas if elem.get("@type") == "FAQPage" for x in elem.get("mainEntity", [])]
    extra = list(ui)
    for node in ld:
        q = concise(node["name"])
        a = concise(node["acceptedAnswer"]["text"])
        screen = next((d for d in extra if d["question"] == q), {})
        if screen:
            extra.remove(screen)
        result = (
            "same" if screen.get("answer") == a else "answer differs" if screen else "no matching control"
        )
        yield dict(
            path=book["path"],
            question=q,
            schema_answer=a,
            control_answer=screen.get("answer", ""),
            source=screen.get("source", ""),
            comparison=result,
        )
    for d in extra:
        yield dict(
            path=book["path"],
            question=d["question"],
            schema_answer="",
            control_answer=d["answer"],
            source=d["source"],
            comparison="control only",
        )


def replacement(link, client):
    if link == "/fr/free-cost-calculator":
        return "/fr#calculator"
    for en, fr in client["routePairs"]["keywords"]:
        if link == "/fr/" + en:
            return "/fr/" + fr
    for en, fr in client["routePairs"]["products"]:
        if link.startswith("/fr/emplacements/") and link.endswith("/location-" + fr):
            return link.removesuffix(fr) + en
    return ""


def graph(pages, byurl, ids, edges, issues, client):
    paths = set(pages)
    count = Counter()
    destinations = set()
    inbound = defaultdict(set)
    neighbours = defaultdict(set)
    for p, links in edges.items():
        for href, n in links.items():
            to, hashid = original_link(p, href)
            if not to:
                continue
            count["internal_occurrences"] += n
            destinations.add(to)
            u = byurl.get(ORIGIN + to, {})
            code = u.get("status", "unchecked")
            effective = route(u.get("final_url", u.get("redirect") or ORIGIN + to))
            target = effective.partition("?")[0]
            if code != 200:
                count["broken_or_redirect_occurrences"] += n
                issues.append(
                    dict(
                        path=p,
                        issue="anchor HTTP " + str(code),
                        value=href,
                        candidate=effective if u.get("redirect") else replacement(to, client),
                    )
                )
            if target not in paths:
                continue
            if hashid and hashid not in ids[target]:
                issues.append(dict(path=p, issue="unresolved fragment", value=href, candidate=""))
            if p != target:
                inbound[target].add(p)
                neighbours[p].add(target)
    depth = {"/": 0, "/fr": 0}
    q = deque(depth)
    while q:
        p = q.popleft()
        for t in neighbours[p]:
            if t not in depth:
                depth[t] = depth[p] + 1
                q.append(t)
    for path, row in pages.items():
        row.update(
            distance=depth.get(path, ""),
            inbound_pages=len(inbound[path]),
            outbound_pages=len(neighbours[path]),
        )
    count.update(
        internal_destinations=len(destinations),
        unreachable=len(paths - depth.keys()),
        unlinked=sum(not inbound[p] for p in paths),
        reachable=len(depth),
        max_distance=max(depth.values()),
    )
    return dict(count), Counter(byurl.get(ORIGIN + v, {}).get("status", "unchecked") for v in destinations)


def language_report(pages, rows, sm, issues):
    targets = {
        p: f if p == e else e
        for row in rows
        for e, f in [(row["en_path"], row["fr_path"])]
        for p in (e, f)
        if p
    }
    for row in rows:
        for lang, other in (("en", "fr"), ("fr", "en")):
            for p in row["secondary_" + lang].split():
                assert p not in targets
                targets[p] = row[other + "_path"]
    assert set(targets) == set(pages)
    for p, item in pages.items():
        other = targets[p]
        fr = p if language(p) == "fr" else other
        en = p if language(p) == "en" else other
        selfok = bool(other) and item["en_CA"] == en and item["fr_CA"] == fr
        alt = pages.get(other, {})
        item["paired"] = other
        item["reciprocal"] = selfok and alt.get("en_CA") == en and alt.get("fr_CA") == fr
        item["switch_matches"] = bool(other) and item["switch"] == other
        if item["html_lang"] != language(p) + "-CA" or (
            item["og_locale"] and item["og_locale"] != language(p) + "_CA"
        ):
            issues.append(
                dict(
                    path=p,
                    issue="language metadata",
                    value=item["html_lang"] + " | " + item["og_locale"],
                    candidate=language(p) + "-CA | " + language(p) + "_CA",
                )
            )
        if not item["canonical"]:
            issues.append(dict(path=p, issue="no canonical", value="", candidate=""))
        elif item["canonical"] != p:
            issues.append(
                dict(path=p, issue="canonical alias", value=item["canonical"], candidate=item["canonical"])
            )
        if item["switch"] != other:
            issues.append(dict(path=p, issue="language switch", value=item["switch"], candidate=other))
        if other and not selfok and p == item["canonical"]:
            issues.append(
                dict(
                    path=p,
                    issue="hreflang pair absent or different",
                    value=" | ".join((item["en_CA"], item["fr_CA"])),
                    candidate=" | ".join((en, fr)),
                )
            )
        if (
            p in sm
            and sm[p]["alternates"]
            and sm[p]["alternates"] != {"en-CA": en, "fr-CA": fr, "x-default": en}
        ):
            issues.append(
                dict(
                    path=p,
                    issue="sitemap alternates",
                    value=jstr(sm[p]["alternates"]),
                    candidate=" | ".join((en, fr)),
                )
            )


def service_row(book, obj):
    offer = obj.get("offers") or obj.get("makesOffer", {}).get("priceSpecification", {})
    return dict(
        path=book["path"],
        name=obj["name"],
        language=book["language"],
        type=book["type"],
        area=obj.get("areaServed", {}).get("name", ""),
        province=obj.get("areaServed", {}).get("containedInPlace", {}).get("name", ""),
        service_type=obj.get("serviceType", ""),
        url=obj.get("url", obj.get("@id", "")),
        currency=offer.get("priceCurrency", ""),
        low_price=offer.get("lowPrice", offer.get("minPrice", "")),
        high_price=offer.get("highPrice", ""),
        offer_count=offer.get("offerCount", ""),
        description=obj.get("description", ""),
    )


class Writer:
    def __init__(self, dest, check):
        self.dest = dest
        self.check = check
        self.written = []

    def put(self, name, text):
        file = self.dest / name
        binary = text.encode("utf-8")
        if self.check:
            if file.read_bytes() != binary:
                raise ValueError("Inventory mismatch in " + name)
        else:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(binary)
        self.written.append(name)

    def json(self, name, data):
        self.put(name + ".json", json.dumps(data, ensure_ascii=False, indent=2) + "\n")

    def csv(self, name, rows):
        from io import StringIO

        if not rows:
            raise ValueError("No rows " + name)
        text = StringIO(newline="")
        writer = csv.DictWriter(text, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        self.put("docs/" + name + ".csv", text.getvalue())


def overview(rows):
    cols = Counter(x["type"] for x in rows)
    return {
        "types": dict(cols),
        "languages": dict(Counter(x["language"] for x in rows)),
        "noindex": sum(x["noindex"] for x in rows),
        "canonical_matches": sum(x["canonical"] == x["path"] for x in rows),
        "title_description_one_h1": sum(
            bool(x["title"] and x["description"] and x["h1"] and x["h1_count"] == 1) for x in rows
        ),
        "hreflang_reciprocal": sum(x["reciprocal"] for x in rows),
        "language_switch_matches": sum(x["switch_matches"] for x in rows),
        "x_default_en": sum(bool(x["x_default"] and x["x_default"] == x["en_CA"]) for x in rows),
        "og_dimensions_match": sum(
            bool(x["og_intrinsic"] and x["og_intrinsic"] == x["og_size"]) for x in rows
        ),
        "og_canonical_match": sum(bool(x["canonical"]) and x["canonical"] == x["og_url"] for x in rows),
        "locale_matches": sum(
            x["html_lang"] == x["language"] + "-CA" and x["og_locale"] == x["language"] + "_CA"
            for x in rows
        ),
        "social_complete": sum(x["social_complete"] for x in rows),
        "verification_meta": sum(x["verification"] for x in rows),
        "distinct_copy": len({x["copy_hash"] for x in rows}),
        "unique_titles": len({x["title"] for x in rows}),
        "unique_descriptions": len({x["description"] for x in rows}),
        "distances": dict(Counter(str(x["distance"]) or "unreachable" for x in rows)),
        "ld_scripts": sum(x["jsonld_scripts"] for x in rows),
        "faq_markup": sum(x["faq_markup"] for x in rows),
        "faq_controls": sum(x["faq_controls"] for x in rows),
        "reviews": sum(x["reviews"] for x in rows),
        "tables": sum(x["tables"] for x in rows),
        "media": sum(x["media"] for x in rows),
    }


def load_rows(name):
    path = ROOT / "archive" / (name + ".jsonl")
    return list(map(json.loads, path.read_text(encoding="utf8").splitlines())) if path.exists() else []


def home_stats(client):
    js = next(
        f
        for f in sorted((ROOT / "site/_next/static/chunks").glob("*.js"))
        if "Cities Served" in f.read_text(encoding="utf8")
    )
    counters = [
        dict(value=int(n), suffix=s, en=en, fr=fr)
        for n, s, en, fr in re.findall(
            r'value:(\d+),suffix:"([^"]*)",label:\w\?"([^"]+)":"([^"]+)"', js.read_text(encoding="utf8")
        )
    ]
    assert len(counters) == 4
    client["counters"] = dict(source=js.relative_to(ROOT).as_posix(), values=counters)
    checks = 0
    for lang in ("en", "fr"):
        for size in ("desktop", "mobile"):
            path = ROOT / "archive/rendered" / f"home-{lang}-{size}.html.txt"
            if not path.exists():
                continue
            doc = html.fromstring(path.read_text(encoding="utf8"))
            for item in counters:
                expected = str(item["value"]) + item["suffix"] + item[lang]
                found = [
                    label(node.getparent()) for node in doc.xpath("//*[text()=$term]", term=item[lang])
                ]
                assert expected in found, (path, expected, found)
                checks += 1
    return checks


def build(out):
    manifest = {r["url"]: r for r in load_rows("responses")}
    probes = {r["url"]: r for r in load_rows("probes")}
    representations = load_rows("representations")
    client = client_data()
    sm = read_sitemaps()
    chapters = defaultdict(list)
    shared = {"components": {}}
    ids, edges, pages, lookup = {}, {}, {}, {}
    rows = defaultdict(list)
    totals, schema_count = Counter(), Counter()
    checks = home_stats(client)

    @lru_cache(maxsize=None)
    def product_data(path):
        return flight((ROOT / "site" / path.strip("/") / "index.html").read_text(encoding="utf8"))[
            "product"
        ]

    details = {}
    site_pages = {
        route(u): r["path"]
        for u, r in manifest.items()
        if u.startswith(ORIGIN + "/")
        and r["status"] == 200
        and r["path"].startswith("site/")
        and r["mime"] == "text/html"
    }
    assert set(sm).issubset(site_pages), set(sm) - set(site_pages)
    for p, file in sorted(site_pages.items()):
        assert file == "site/" + p.strip("/") + ("/" if p != "/" else "") + "index.html", (p, file)
        assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == manifest[ORIGIN + p]["sha256"], p
        book, ids[p], links, schemas, props = page(p, file, client, shared)
        details[p] = props
        edges[p] = Counter(a["href"] for a in links)
        info = metrics(book, sm, links, schemas)
        pages[p] = info
        lang, kind = book["language"], book["type"]
        src = dict(path=p, language=lang)
        rows["inert-anchors"].extend(dict(**src, label=a) for a in book["inertAnchors"])
        for i, line in enumerate(book["copy"].splitlines()):
            if "$" in line:
                rows["price-mentions"].append(dict(**src, line=i + 1, text=line.removeprefix("- ")))
        for d in schemas:
            schema_count[schema_type(d)] += 1
            if d["@type"] == "Service":
                rows["services"].append(service_row(book, d))
            if d["@type"] == "ItemList":
                for item in d["itemListElement"]:
                    obj = item["item"]
                    rows["companies"].append(
                        dict(
                            **src,
                            position=item["position"],
                            name=obj.get("name"),
                            url=obj.get("url"),
                            area_served=obj.get("areaServed"),
                        )
                    )
        for image in book["media"]:
            rows["page-images"].append(
                dict(
                    **src,
                    tag=image["tag"],
                    image=image["original"],
                    alt=image.get("alt", ""),
                    has_alt="alt" in image,
                    width=image.get("width", ""),
                    height=image.get("height", ""),
                    poster=image.get("poster", ""),
                )
            )
        for a in links:
            if a["href"].startswith(("tel:", "mailto:", "sms:")):
                rows["contacts"].append(dict(**src, href=a["href"], label=a["text"]))
        for t, table in enumerate(book["tables"]):
            for n, cols in enumerate(table["rows"]):
                rows["tables"].append(dict(**src, table=t, row=n, cells=jstr(cols)))
        for t in book["reviews"]:
            rows["reviews"].append(dict(**src, **t))
        rows["questions"].extend(faq_rows(book, schemas))
        for value, n in Counter(ids[p]).items():
            if n > 1:
                rows["link-issues"].append(dict(path=p, issue="repeated id", value=value, candidate=""))
        chapter = lang + "/" + kind
        if kind == "local-products":
            city, segment = p.split("/")[-2:]
            slug = segment.removeprefix("location-").removesuffix("-rental")
            chapter += "-" + slug
            en_to_fr = dict(client["routePairs"]["products"])
            national = "/" + slug if lang == "en" else "/fr/" + en_to_fr[slug]
            prod = product_data(national)
            assert prod["features"] == book["specifications"], p
            book["nationalProduct"] = national
            rows["city-products"].append(
                dict(
                    **src,
                    city=city,
                    product=slug,
                    national=national,
                    h1=info["h1"],
                    noindex=info["noindex"],
                    features=" | ".join(book["specifications"]),
                    price_answer=book["faq"][0]["answer"],
                )
            )
        if kind == "articles":
            article_file = lang + "/articles/" + p.split("/")[-1] + ".md"
            out.put(BOOK + article_file, article_markdown(book))
            rows["articles"].append(
                dict(
                    **src,
                    file=article_file,
                    title=info["title"],
                    author=info["article_author"],
                    published=info["published"],
                    modified=info["modified"],
                )
            )
        if kind == "home":
            book["counters"] = [
                dict(label=v[lang], value=v["value"], suffix=v["suffix"])
                for v in client["counters"]["values"]
            ]
        lookup[p] = dict(file=chapter + ".json", index=len(chapters[chapter]), type=kind, language=lang)
        chapters[chapter].append(book)
        totals["specifications"] += len(book["specifications"])
        totals["html_anchors"] += len(links)
    mappings = list(pairs(pages, sm, client))
    issues = rows["link-issues"]
    language_report(pages, mappings, sm, issues)
    graph_stats, statuses = graph(pages, manifest, ids, edges, issues, client)

    def record(p):
        loc = lookup[p]
        return chapters[loc["file"][:-5]][loc["index"]]

    for p, r in pages.items():
        lookup[p]["counterpart"] = r["paired"]
        canonical = r["canonical"]
        if not canonical or p == canonical:
            continue
        src, other = record(p), record(canonical)
        rows["aliases"].append(
            dict(
                path=p,
                canonical=canonical,
                opposite=r["paired"],
                same_main_text=src["copy"] == other["copy"],
                same_title=src["seo"]["title"] == other["seo"]["title"],
                same_metadata=src["seo"]["meta"] == other["seo"]["meta"],
                same_jsonld=src["seo"]["structuredData"] == other["seo"]["structuredData"],
                same_body_links=src["links"] == other["links"],
                same_media=src["media"] == other["media"],
                same_faq=src["faq"] == other["faq"],
                same_client_props=details[p] == details[canonical],
                original_switch=src["switch"],
            )
        )
    for p, links in edges.items():
        for href, n in links.items():
            dest, fragment = original_link(p, href)
            if dest:
                r = manifest.get(ORIGIN + dest, {})
                rows["internal-links"].append(
                    dict(
                        path=p,
                        href=href,
                        occurrences=n,
                        destination=dest,
                        status=r.get("status", "unchecked"),
                        fragment=fragment,
                        exists=(fragment in ids.get(dest, [])) if fragment else "",
                    )
                )
    for lang in ("en", "fr"):
        prefix, home = ("/", "/") if lang == "en" else ("/fr/", "/fr")
        cities, units, sectors = (
            ("/cities", "/products", "/industries")
            if lang == "en"
            else ("/fr/villes", "/fr/produits", "/fr/industries")
        )
        city_index = {v["slug"]: v for v in details[cities]["cities"]}
        assert city_index == {v["slug"]: v for v in details[home]["cities"]}
        for slug, city in city_index.items():
            p = prefix + slug
            obj = details[p]["city"]
            assert all(obj[k] == v for k, v in city.items()), p
            record(p)["city"] = obj
            record(p)["availableProducts"] = [v["slug"] for v in details[p]["products"]]
            rows["cities"].append(
                dict(
                    path=p,
                    language=lang,
                    slug=slug,
                    name=obj["name"],
                    province=obj["province"],
                    province_slug=obj["provinceSlug"],
                    population=obj["population"],
                    image=record(p)["media"][0]["original"],
                    products=" | ".join(record(p)["availableProducts"]),
                    copy=obj["description"],
                )
            )
        for card in details[units]["cards"]:
            p = prefix + card["slug"]
            obj = details[p]["product"]
            assert all(obj[k] == card[k] for k in ("description", "priceRange", "image", "name")), p
            schema = next(v for v in record(p)["seo"]["structuredData"] if v["@type"] == "Product")
            offer = schema.get("offers", {})
            rows["products"].append(
                dict(
                    path=p,
                    language=lang,
                    slug=card["slug"],
                    detail_slug=obj["slug"],
                    name=obj["name"],
                    price=obj["priceRange"],
                    image=obj["image"],
                    low=offer.get("lowPrice", ""),
                    high=offer.get("highPrice", ""),
                    currency=offer.get("priceCurrency", ""),
                    offer_count=offer.get("offerCount", ""),
                    best_for=obj["bestFor"],
                    features=" | ".join(obj["features"]),
                    description=obj["description"],
                )
            )
        for card in details[sectors]["cards"]:
            p = prefix + card["slug"]
            obj = record(p)
            obj["industry"] = card
            rows["industries"].append(
                dict(
                    path=p,
                    language=lang,
                    name=card["name"],
                    slug=card["slug"],
                    image=card["image"],
                    description=card["description"],
                    use_cases=" | ".join(obj["useCases"]),
                    recommended=" | ".join(obj["recommended"]),
                )
            )
        for p in [home, units, sectors]:
            record(p)["cards"] = sorted(
                details[p]["cards"], key=lambda d: ("priceRange" not in d, d["index"])
            )
        for en, fr in client["routePairs"]["keywords"]:
            entry = details["/" + en]["kp"]
            assert entry == details["/fr/" + fr]["kp"]
            p = prefix + (en if lang == "en" else fr)
            key = {k[:-2]: v for k, v in entry.items() if k.endswith(lang.title())}
            key.update({k: v for k, v in entry.items() if not k.endswith(("En", "Fr"))})
            record(p)["targeting"] = key
            name = lang + "/keywords/" + key["slug"] + ".md"
            out.put(BOOK + name, entry["content" + lang.title()] + "\n")
            rows["keywords"].append(
                dict(
                    path=p,
                    language=lang,
                    file=name,
                    name=key["name"],
                    title=key["title"],
                    description=key["description"],
                    intent=key["intent"],
                    volume_as_supplied=key["volume"],
                    related_product=key.get("relatedProduct", ""),
                )
            )
    for p, d in details.items():
        if pages[p]["canonical"] and p != pages[p]["canonical"]:
            continue
        for obj in d.get("products", []) + d.get("relatedProducts", []):
            key = ("/" if language(p) == "en" else "/fr/") + obj["slug"]
            base = details[key]["product"]
            assert all(base[k] == v for k, v in obj.items() if k != "slug"), (p, key)
            totals["related_product_matches"] += 1
    for p, r in pages.items():
        if r["type"] in (
            "cities",
            "industries",
            "products",
            "keywords",
            "directories",
            "company",
            "articles",
            "guides",
            "calculator",
            "home",
            "faq",
            "contact",
            "legal",
        ):
            rows["topics"].append(
                dict(
                    path=p,
                    language=r["language"],
                    group=r["type"],
                    h1=r["h1"],
                    sections=r["h2"],
                    indexing=r["robots"],
                    canonical=r["canonical"],
                )
            )
    global_schema = record("/")["seo"]["structuredData"]
    business = {
        "source": ORIGIN + "/",
        "identity": next(v for v in global_schema if v["@type"] == "Organization"),
        "contacts": sorted({s["href"] for s in rows["contacts"]}),
        "llms": (ROOT / "site/llms.txt").read_text(encoding="utf8"),
    }
    for name, data in [
        ("business", business),
        ("page-index", lookup),
        ("shared", shared),
        ("client", client),
        ("sitemap", sm),
    ]:
        out.json(BOOK + name, data)
    for group, data in sorted(chapters.items()):
        out.json(BOOK + group, data)
    rows["language-pairs"] = mappings
    rows["pages"] = list(pages.values())
    rows["calculator"] = [dict(unit=k, **v) for k, v in client["calculator"]["units"].items()]
    extras = {}
    for url, r in sorted({**manifest, **probes}.items()):
        u = urlsplit(url)
        old = route(url) if url.startswith(ORIGIN + "/") else url
        target = r.get("redirect") or r.get("location") or ""
        if target and url.startswith(ORIGIN + "/"):
            target = route(urljoin(url, target))
        note = ""
        if old in pages:
            info = pages[old]
            target = old
            action = "retain"
            if info["canonical"] and info["canonical"] != old:
                note = "200 alias. Review for direct permanent redirect to " + info["canonical"]
            if info["noindex"]:
                note = ("retain noindex. " + note).strip()
        elif r["status"] == 200 and u.query and r["mime"] == "text/html" and u.path in pages:
            action = "retain query"
            target = old
            other, _, _, _, _ = page(old, r["path"], client, shared)
            extras[old] = other
            parent = record(u.path)
            rows["query-content"].append(
                dict(
                    url=url,
                    page=u.path,
                    query=u.query,
                    source=r["path"],
                    language=other["language"],
                    copy_matches=other["copy"] == parent["copy"],
                    head_matches=other["seo"] == parent["seo"],
                    controls_match=other["controls"] == parent["controls"],
                    canonical=route(other["seo"]["canonical"]),
                )
            )
        elif target:
            action = "keep " + str(r["status"])
            note = r.get("kind", "redirect")
        elif r["status"] == 404:
            action = "review 404"
            target = replacement(old, client)
            if target:
                note = (
                    "review direct 301 and correct internal links"
                    if old != "/fr/free-cost-calculator"
                    else "offline calculator section. Prefer a dedicated French page at launch"
                )
        else:
            continue
        rows["migration"].append(
            dict(old=old, status=r["status"], action=action, target=target, notes=note)
        )
    for lang in ("en", "fr"):
        items = [rec for rec in extras.values() if rec["language"] == lang]
        if items:
            out.json(BOOK + lang + "/queries", items)
    for name, items in rows.items():
        if items:
            out.csv(name, items)
    stats = dict(
        all_pages=overview(list(pages.values())),
        sitemap_pages=overview([pages[p] for p in sm]),
        pages=len(pages),
        sitemap_urls=len(sm),
        pairs=sum(bool(x["en_path"] and x["fr_path"]) for x in mappings),
        schema=dict(schema_count),
        faq_match=dict(Counter(x["comparison"] for x in rows["questions"])),
        issues=dict(Counter(x["issue"] for x in issues)),
        unique_reviews=len({x["quote"] for x in rows["reviews"]}),
        counts=dict(totals),
        links=graph_stats,
        destinations_by_status=dict(statuses),
        validated_counters=checks,
        csv_data_rows={k: len(v) for k, v in sorted(rows.items()) if v},
    )
    out.json("docs/content-audit", stats)
    entries = []
    for p, row in pages.items():
        slot = lookup[p]
        book = record(p)
        extra = []
        for key, value in book.items():
            if key == "faq":
                extra.extend(x["question"] + " " + x["answer"] for x in value)
            elif key == "counters":
                extra.extend(str(x["value"]) + x["suffix"] + " " + x["label"] for x in value)
        for node in book["seo"]["structuredData"]:
            if node.get("@type") == "FAQPage":
                extra.extend(x["name"] + " " + x["acceptedAnswer"]["text"] for x in node["mainEntity"])
        entries.append(
            [
                p,
                row["title"],
                row["language"],
                row["type"],
                row["sitemap"],
                row["noindex"],
                row["distance"],
                row["paired"],
                slot["file"],
                slot["index"],
                row["description"],
                book["copy"],
                "\n".join(dict.fromkeys(extra)),
            ]
        )
    template = (ROOT / "tools/lookup-template.html").read_text(encoding="utf8")
    resources = list(manifest.values()) + list(probes.values()) + representations
    files = [
        [
            m["url"],
            m["status"],
            m["mime"].split(";")[0],
            m["path"],
            m["size"],
            m.get("mode") or m.get("kind") or "response",
        ]
        for m in sorted(resources, key=lambda item: (item["url"], item.get("mode", "")))
    ]
    for lang in ("en", "fr"):
        for i, book in enumerate(v for v in extras.values() if v["language"] == lang):
            entries.append(
                [
                    book["path"],
                    book["seo"]["title"],
                    lang,
                    book["type"],
                    False,
                    any(
                        "noindex" in v.get("content", "")
                        for v in book["seo"]["meta"]
                        if v.get("name") == "robots"
                    ),
                    "",
                    "",
                    lang + "/queries.json",
                    i,
                    "",
                    book["copy"],
                    "",
                ]
            )
    out.put(
        "docs/lookup.html",
        template.replace("/*INVENTORY*/", jstr([entries, files]).replace("<", r"\u003c")),
    )
    print(json.dumps(stats, indent=2))
    print("Verified" if out.check else "Wrote", len(out.written), "exports")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare every generated file byte-for-byte")
    parser.add_argument("--out", type=Path, default=ROOT, help="output root for a fresh export")
    args = parser.parse_args()
    build(Writer(args.out, args.check))
