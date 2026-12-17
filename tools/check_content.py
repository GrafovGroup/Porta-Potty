#!/usr/bin/env python3
"""Independent content check with the standard library. Does not import the extractor."""
from collections import Counter
import csv
from html.parser import HTMLParser
import json
import hashlib
from urllib.parse import urljoin, urldefrag
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
CONTENT = OUTPUT / "archive/content"


def clean(s):
    return re.sub(r"\s+", "", s)


def require(cond, *msg):
    if not cond:
        raise ValueError(msg)


class Reader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.group = "copy"
        self.body = False
        self.ignored = None
        self.heading = False
        self.cells = []
        self.cell = None
        self.buttons = 0
        self.questions = []
        self.text = {}
        self.links = []
        self.images = []
        self.headings = []
        self.meta = []
        self.alternates = {}
        self.canonical = ""
        self.blocks = []
        self.title = ""
        self.ld = False
        self.h1 = ""
        self.controls = []
        self.count = Counter()

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if self.ignored:
            return
        if tag == "body":
            self.body = True
        if tag == "html":
            self.lang = d.get("lang", "")
        if tag == "title":
            self.heading = "title"
        if tag == "meta":
            self.meta.append(d)
        if tag == "link" and d.get("rel") == "canonical":
            self.canonical = d["href"]
        if tag == "link" and "hreflang" in d:
            self.alternates[d["hreflang"]] = d["href"]
        if tag == "script" and d.get("type") == "application/ld+json":
            self.ld = True
        if tag in ["style", "script", "template"]:
            self.ignored = tag
        if not self.body:
            return
        if tag == "a" and "href" in d:
            self.links.append(d["href"])
        if tag in ["img", "video", "audio", "source"]:
            self.images.append(
                (tag, d.get("src"), d.get("alt"), d.get("srcset"), d.get("poster"), d.get("sizes"))
            )
        if tag in ["input", "select", "textarea", "form", "button", "label"]:
            self.controls.append((tag, d.get("name"), d.get("placeholder")))
        if tag == "button":
            self.buttons += 1
        if tag in ("td", "th"):
            self.cell = ""
        if tag in ("tr", "table", "summary", "dt", "img", "source", "video"):
            self.count[tag] += 1
        if tag == "a" and d.get("href") == "#main":
            self.group = "skip"
        if tag == "header" and "header" not in self.text:
            self.group = "header"
        if tag == "footer":
            self.group = "footer"
        if tag in ["li", "summary", "dt"]:
            self.text[self.group] = (
                self.text.get(self.group, "") + {"li": "-", "summary": "Q.", "dt": "•"}[tag]
            )
        if tag in ["h1", "h2", "h3", "h4", "h5", "h6"]:
            self.text[self.group] = self.text.get(self.group, "") + "#" * int(tag[1])
            self.heading = tag
            self.headings.append([int(tag[1]), ""])

    def handle_endtag(self, tag):
        if self.ignored:
            if self.ignored == tag:
                self.ignored = None
                self.ld = False
            return
        if tag == "button":
            self.buttons -= 1
        if tag == "h3" and self.buttons:
            self.questions.append(clean(self.headings[-1][1]))
        if tag in ("td", "th"):
            self.cells.append(clean(self.cell))
            self.cell = None
        if self.heading == tag:
            self.heading = False
        if tag == "body":
            self.body = False
        if not self.body:
            return
        if (self.group, tag) in [("header", "header"), ("skip", "a"), ("footer", "footer")]:
            self.group = "copy"

    def handle_data(self, value):
        if self.ld:
            self.blocks.append(json.loads(value))
        if self.ignored:
            return
        if self.cell is not None:
            self.cell += value
        if self.heading == "title":
            self.title += value
        elif self.heading:
            self.headings[-1][1] += value
        if self.body:
            self.text[self.group] = self.text.get(self.group, "") + value


def verify(path, b, shared, totals):
    orig = Reader()
    source = (ROOT / b["source"]).read_text(encoding="utf8")
    orig.feed(source)
    orig.close()
    seo = b["seo"]
    require(b["path"] == path and b["url"] == "https://porta-potty.ca" + path, path, "path")
    require(seo["title"] == orig.title and orig.lang == seo["htmlLang"], path, "title or language")
    require(seo["meta"] == orig.meta, path, "metadata")
    require(
        seo["canonical"] == orig.canonical and seo["alternates"] == orig.alternates,
        path,
        "canonical or hreflang",
    )
    require(
        orig.blocks == seo["structuredData"],
        path,
        "JSON-LD",
    )
    require(
        [(k, clean(v)) for k, v in orig.headings]
        == [(h["level"], clean(h["text"])) for h in seo["headings"]],
        path,
        "headings",
    )
    parts = {k: shared["components"][v] for k, v in b["components"].items()}
    parts["copy"] = b
    for k, txt in orig.text.items():
        actual = clean(parts[k]["text" if k != "copy" else "copy"])
        expect = clean(txt)
        if actual != expect:
            start = next(
                (i for i, (a, c) in enumerate(zip(actual, expect)) if a != c), min(len(actual), len(expect))
            )
            raise ValueError(
                (path, k, "text differs", start, actual[start : start + 110], expect[start : start + 110])
            )
    require(
        Counter(orig.links)
        == Counter(a["href"].replace("{switch}", b["switch"]) for v in parts.values() for a in v["links"]),
        path,
        "links",
    )
    require(
        Counter(orig.images)
        == Counter(
            (v["tag"], v.get("src"), v.get("alt"), v.get("srcset"), v.get("poster"), v.get("sizes"))
            for item in parts.values()
            for v in item["media"]
        ),
        path,
        "media",
    )
    require(
        Counter(orig.controls)
        == Counter(
            (v["tag"], v["attributes"].get("name"), v["attributes"].get("placeholder"))
            for item in parts.values()
            for v in item["controls"]
        ),
        path,
        "controls",
    )
    require(
        orig.count["table"] == len(b["tables"])
        and orig.count["tr"] == sum(len(t["rows"]) for t in b["tables"]),
        path,
        "tables",
    )
    require(
        orig.cells == [clean(cell) for table in b["tables"] for row in table["rows"] for cell in row],
        path,
        "table cells",
    )
    require(
        orig.questions == [clean(d["question"]) for d in b["faq"] if d["source"] == "accordion props"],
        path,
        "accordion questions",
    )
    for feat in b["specifications"]:
        require(clean(feat) in clean(orig.text["copy"]), path, "missing specification", feat)
    for r in b["reviews"]:
        for k in ["quote", "name", "byline"]:
            require(clean(r[k]) in clean(orig.text["copy"]), path, "missing testimonial", k)
    for f in b["faq"]:
        if f["source"] == "static h3 and p":
            require(clean(f["answer"]) in clean(orig.text["copy"]), path, "missing static FAQ")
    totals.update(orig.count)
    totals.update(
        pages=1,
        anchors=len(orig.links),
        media=len(orig.images),
        metadata=len(orig.meta),
        headings=len(orig.headings),
        ld_scripts=len(orig.blocks),
        controls=len(orig.controls),
        text_sections=len(orig.text),
        cells=len(orig.cells),
        accordion_questions=len(orig.questions),
        specifications=len(b["specifications"]),
        reviews=len(b["reviews"]),
    )
    return orig


def records(name):
    with (OUTPUT / "docs" / (name + ".csv")).open(encoding="utf8", newline="") as source:
        return list(csv.DictReader(source))


def rows(name):
    return list(
        map(json.loads, (ROOT / "archive" / (name + ".jsonl")).read_text(encoding="utf8").splitlines())
    )


def component(archive, book, counts):
    """Compare against the separately negotiated React response, including non-HTML answers."""
    f = (ROOT / archive["path"]).read_bytes()
    require(hashlib.sha256(f).hexdigest() == archive["sha256"], "component digest", book["path"])
    counts["responses"] += 1

    def field(key):
        marker = ('"' + key + '":').encode()
        return json.JSONDecoder().raw_decode(f.split(marker, 1)[1].decode())[0]

    def resolved(value):
        if not isinstance(value, str):
            return value
        if value.startswith("$$"):
            return value[1:]
        if re.fullmatch(r"\$[0-9a-f]+", value):
            length, tail = f.split(value[1:].encode() + b":T", 1)[1].split(b",", 1)
            return tail[: int(length, 16)].decode()
        return value

    public = [(a["question"], a["answer"]) for a in book["faq"] if a["source"] == "accordion props"]
    fetched = field("faqs") if b'"faqs":' in f else []
    observed = [tuple(" ".join(resolved(x[k]).split()) for k in ("question", "answer")) for x in fetched]
    require(observed == public, book["path"], "accordion / component")
    counts["accordion_pairs"] += len(fetched)
    for name in ["city", "product"]:
        if name in book:
            obj = {k: resolved(v) for k, v in field(name).items()}
            require(obj == book[name], book["path"], name)
            counts[name] += 1
    if "targeting" in book:
        entry = field("kp")
        for k, v in book["targeting"].items():
            key = k if k in entry else k + book["language"].title()
            require(resolved(entry[key]) == v, book["path"], k)
        counts["targeting"] += 1


def check_exports(index, books, totals, shared):
    stats = Counter()
    raw = rows("responses")
    components = {d["url"]: d for d in rows("representations") if d["mode"] == "flight"}
    origin = "https://porta-potty.ca"
    public = {
        r["url"]: r
        for r in raw
        if r["status"] == 200 and r["mime"] == "text/html" and r["url"].startswith(origin + "/")
    }
    require(set(public) == {b["url"] for b in books.values()}, "manifest page coverage")
    for p, b in books.items():
        orig = public[b["url"]]
        require(orig["path"] == b["source"], p, "raw file")
        require(
            hashlib.sha256((ROOT / b["source"]).read_bytes()).hexdigest() == orig["sha256"],
            p,
            "source hash",
        )
        require(b["url"] in components, "missing component", p)
        component(components[b["url"]], b, stats)
    c = Counter()
    for item in records("pages"):
        p = item["path"]
        b = books[p]
        require(item["title"] == b["seo"]["title"], p, "CSV title")
        require(item["language"] == b["language"], p, "CSV language")
        require(item["copy_hash"] == hashlib.sha256(b["copy"].encode("utf8")).hexdigest(), p, "CSV digest")
        require(item["paired"] == index[p]["counterpart"], p, "CSV pair")
        require(item["source"] == b["source"], p, "CSV source")
        c["page_rows"] += 1

    status = {r["url"]: str(r["status"]) for r in raw}
    for link in records("internal-links"):
        uri, _ = urldefrag(urljoin(origin + link["path"], link["href"]))
        if uri == origin:
            uri += "/"
        require(status[uri] == link["status"], uri, "link status")
        c["internal_links"] += int(link["occurrences"])
    qa = records("questions")
    expected = Counter(
        (p, " ".join(y["name"].split()), " ".join(y["acceptedAnswer"]["text"].split()))
        for p, b in books.items()
        for x in b["seo"]["structuredData"]
        if x["@type"] == "FAQPage"
        for y in x["mainEntity"]
    )
    found = Counter((r["path"], r["question"], r["schema_answer"]) for r in qa if r["schema_answer"])
    require(found == expected, "CSV structured answers")
    expected = Counter((p, y["question"], y["answer"]) for p, b in books.items() for y in b["faq"])
    found = Counter((r["path"], r["question"], r["control_answer"]) for r in qa if r["control_answer"])
    require(found == expected, "CSV displayed answers")
    c["faq_rows"] = len(qa)
    for k in ["articles", "keywords"]:
        for row in records(k):
            b = books[row["path"]]
            saved = (CONTENT / row["file"]).read_text(encoding="utf8")
            if k == "articles":
                plain = []
                dividers = 0
                for line in saved.splitlines():
                    if line.startswith("|"):
                        cells = [v.strip() for v in line[1:-1].split("|")]
                        if set(cells) == {"---"}:
                            dividers += 1
                        else:
                            plain.extend(cells)
                    elif line:
                        plain.append(line)
                require(dividers == len(b["tables"]), row["path"], "article tables")
                require(plain == [b["url"]] + b["copy"].splitlines(), row["path"], "article Markdown")
            else:
                require(saved == b["targeting"]["content"] + "\n", row["path"], "keyword Markdown")
            c["markdown"] += 1
    for name, key in [("cities", "city"), ("products", "product"), ("industries", "industry")]:
        for row in records(name):
            data = books[row["path"]][key]
            require(row["name"] == data["name"], row["path"], "name")
            require(
                row.get("description", row.get("copy")) == data["description"], row["path"], "description"
            )
            if key == "city":
                require(str(data["population"]) == row["population"], row["path"], "population")
            elif key == "product":
                require(
                    row["price"] == data["priceRange"] and row["features"] == " | ".join(data["features"]),
                    row["path"],
                    "product values",
                )
            c[name] += 1
    for row in records("city-products"):
        national = books[row["national"]]["product"]["features"]
        require(books[row["path"]]["specifications"] == national, row["path"], "local features")
        require(row["features"] == " | ".join(national), row["path"], "feature CSV")
        c["local_products"] += 1
    for r in records("tables"):
        table = books[r["path"]]["tables"][int(r["table"])]
        require(json.loads(r["cells"]) == table["rows"][int(r["row"])], r["path"], "CSV cells")
        c["table_rows"] += 1
    for r in records("reviews"):
        require(
            any(x["quote"] == r["quote"] and x["name"] == r["name"] for x in books[r["path"]]["reviews"]),
            r["path"],
            "CSV review",
        )
        c["reviews"] += 1
    for r in records("services"):
        schema = next(x for x in books[r["path"]]["seo"]["structuredData"] if x["@type"] == "Service")
        require(schema["name"] == r["name"] and schema["url"] == r["url"], r["path"], "service")
        require(
            schema["offers"]["lowPrice"] == r["low_price"]
            and schema["offers"]["highPrice"] == r["high_price"],
            r["path"],
            "range",
        )
        c["services"] += 1
    for r in records("companies"):
        schema = next(x for x in books[r["path"]]["seo"]["structuredData"] if x["@type"] == "ItemList")
        item = next(x["item"] for x in schema["itemListElement"] if str(x["position"]) == r["position"])
        require(
            (item["name"], item["url"], item["areaServed"]) == (r["name"], r["url"], r["area_served"]),
            r["path"],
            "company",
        )
        c["companies"] += 1
    for r in records("aliases"):
        b = books[r["path"]]
        require(b["seo"]["canonical"] == origin + r["canonical"], r["path"], "alias target")
        require(
            str(b["copy"] == books[r["canonical"]]["copy"]) == r["same_main_text"], r["path"], "alias text"
        )
        c["aliases"] += 1
    for r in records("query-content"):
        b = books[r["url"].removeprefix(origin)]
        require(b["source"] == r["source"] and b["language"] == r["language"], r["url"], "query")
        require(str(b["copy"] == books[r["page"]]["copy"]) == r["copy_matches"], r["url"], "query text")
        c["query_rows"] += 1
    for r in records("topics"):
        require(r["path"] in index and r["group"] == index[r["path"]]["type"], r["path"], "topics")
        c["topic_rows"] += 1
    prices = Counter(
        (p, str(i + 1), line.removeprefix("- "))
        for p in index
        for i, line in enumerate(books[p]["copy"].splitlines())
        if "$" in line
    )
    require(
        prices == Counter((r["path"], r["line"], r["text"]) for r in records("price-mentions")), "prices"
    )
    c["price_rows"] = sum(prices.values())
    media = Counter(
        (p, m["tag"], m["original"], m.get("alt", ""), m.get("poster", ""))
        for p in index
        for m in books[p]["media"]
    )
    require(
        media
        == Counter(
            (r["path"], r["tag"], r["image"], r["alt"], r["poster"]) for r in records("page-images")
        ),
        "media",
    )
    c["media_rows"] = sum(media.values())
    contacts = Counter()
    for p in index:
        b = books[p]
        for group in [b] + [shared["components"][k] for k in b["components"].values()]:
            for link in group["links"]:
                if link["href"].startswith(("tel:", "mailto:")):
                    contacts[p, link["href"], link["text"]] += 1
    require(
        contacts == Counter((r["path"], r["href"], r["label"]) for r in records("contacts")), "contact CSV"
    )
    c["contact_rows"] = sum(contacts.values())
    calc = json.loads((CONTENT / "client.json").read_text(encoding="utf8"))["calculator"]["units"]
    for row in records("calculator"):
        require(
            {k: str(v) for k, v in calc[row["unit"]].items()}
            == {k: v for k, v in row.items() if k != "unit"},
            row["unit"],
            "calculator rates",
        )
        c["calculator_rows"] += 1
    for row in records("link-issues"):
        if row["issue"].startswith("anchor HTTP "):
            require(
                status[urljoin(origin, row["value"])] == row["issue"].split()[-1],
                row["path"],
                "anchor issue",
            )
        if row["issue"] == "language switch":
            require(row["candidate"] == index[row["path"]]["counterpart"], row["path"], "language switch")
        c["issue_rows"] += 1
    status.update({r["url"]: str(r["status"]) for r in rows("probes")})
    for r in records("migration"):
        require(status[urljoin(origin, r["old"])] == r["status"], r["old"], "migration status")
        c["migration_rows"] += 1
        if r["status"] == "404" and r["target"]:
            path = r["target"].split("#")[0]
            require(path in books, path, "redirect candidate")
    source = (OUTPUT / "docs/lookup.html").read_text(encoding="utf8")
    marker = "const [allPages,files]="
    pages, resources = json.JSONDecoder().raw_decode(source, source.index(marker) + len(marker))[0]
    require(Counter(r[0] for r in pages) == Counter(books.keys()), "lookup paths")
    for (
        p,
        title,
        lang,
        kind,
        listed,
        hidden,
        depth,
        other,
        chapter,
        entry,
        description,
        copy,
        supplement,
    ) in pages:
        b = books[p]
        require(
            b["language"] == lang and b["copy"] == copy and b["seo"]["title"] == title, p, "lookup content"
        )
        require(all(q["answer"] in supplement for q in b["faq"]), p, "supplementary text")
        if p in index:
            require(index[p]["file"] == chapter and index[p]["index"] == entry, p, "lookup location")
    c["searchable_routes_and_queries"] = len(pages)
    expected = Counter(
        (r["url"], r["status"], r["path"], r["size"])
        for r in raw + rows("representations") + rows("probes")
    )
    actual = Counter((url, code, path, size) for url, code, mime, path, size, kind in resources)
    require(expected == actual, "resource index mismatch")
    c["searchable_resources"] = len(resources)
    audit = json.loads((OUTPUT / "docs/content-audit.json").read_text(encoding="utf8"))
    for name, count in audit["csv_data_rows"].items():
        require(len(records(name)) == count, name, "CSV length")
        c["csv_files"] += 1
    require(c["internal_links"] == audit["links"]["internal_occurrences"], "link coverage")
    require(c["table_rows"] == totals["tr"], "tables")
    return dict(component_checks=stats, export_checks=c)


def main():
    index = json.loads((CONTENT / "page-index.json").read_text(encoding="utf8"))
    shared = json.loads((CONTENT / "shared.json").read_text(encoding="utf8"))
    totals = Counter()
    chunks = {}
    mappings = list(csv.DictReader((OUTPUT / "docs/language-pairs.csv").open(encoding="utf8")))
    require(
        Counter(index.keys())
        == Counter(
            p
            for r in mappings
            for k in ("en_path", "fr_path", "secondary_en", "secondary_fr")
            for p in r[k].split()
        ),
        "language map",
    )
    require(
        Counter(index.keys())
        == Counter(
            row["path"] for row in csv.DictReader((OUTPUT / "docs/pages.csv").open(encoding="utf8"))
        ),
        "page inventory",
    )
    require(
        set(index)
        == {
            "/" + p.parent.relative_to(ROOT / "site").as_posix().removesuffix(".")
            for p in (ROOT / "site").rglob("index.html")
        },
        "saved routes",
    )
    books = {}
    for p, slot in index.items():
        name = slot["file"]
        if name not in chunks:
            chunks[name] = json.loads((CONTENT / name).read_text(encoding="utf8"))
        books[p] = chunks[name][slot["index"]]
        verify(p, books[p], shared, totals)
    require(len(index) == sum(len(b) for b in chunks.values()), "unexpected records")
    query_counts = Counter()
    for lang in ("en", "fr"):
        for b in json.loads((CONTENT / lang / "queries.json").read_text(encoding="utf8")):
            verify(b["path"], b, shared, query_counts)
            books[b["path"]] = b
    print(
        json.dumps(
            dict(routes=totals, queries=query_counts, **check_exports(index, books, totals, shared)),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
