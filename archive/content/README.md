# Reuse the Porta-Potty.ca content

Start with the [offline search catalogue](../../docs/lookup.html). Download or clone the repository and open the HTML file locally. Search in English or French, filter by topic and inspect saved answers without running the website. The **Query variants** tab covers the two calculator language parameters. The **Resources** tab locates individual HTTP responses, including unsuccessful requests and alternate formats. Preview links expect the [local server](../../docs/RESTORE.md) at port 8796.

This folder contains **50 JSON files and 44 Markdown files**. The JSON preserves the captured editorial and business data. To change the running site, edit the generated project's page bodies, metadata, templates and local scripts. See [reconstruction instructions](../../recovery/README.md). Changes here do not automatically update that project. Keep the [original public responses](../responses.jsonl) intact.

## Find a record

[page-index.json](page-index.json) maps each of 1,080 paths to a chapter, zero-based array index, language, topic and suggested counterpart. Use a blank counterpart as a signal for review. The [language map](../../docs/language-pairs.csv) identifies primary routes and secondary spellings. Here is a local example from the repository root.

```sh
python3 - <<'PY'
from pathlib import Path
import json
root = Path("archive/content")
entry = json.loads((root / "page-index.json").read_text())["/fr/toronto"]
page = json.loads((root / entry["file"]).read_text())[entry["index"]]
print(page["url"], entry["counterpart"], page["city"]["population"])
print(page["copy"])
PY
```

| Field | How to use it |
| --- | --- |
| `url`, `path`, `source` | Identify the live address and exact local response file. Relative paths in CSV inventories use the original HTTPS apex domain unless a different host is shown. |
| `seo` | Retains the title, declared language, ordered meta attributes, canonical, alternate URLs, headings and parsed JSON-LD. See the source HTML for precise encoding, casing and order of markup. |
| `copy` | Reading text in server-rendered order. Whitespace is normalized, with Markdown-style heading and list markers. Includes hidden and fallback copy when present in HTML. |
| `components`, `switch` | Resolve shared header, footer and skip-link IDs through [shared.json](shared.json). Replace the literal `{switch}` in a shared link with that route's original language switch. The embedded calculator has no shared navigation. |
| `links`, `media`, `controls` | Preserve page-specific destinations, labels, original media paths, source sets, sizes, alt text, form fields, button attributes and choices. Component links and controls are in their shared records. |
| `faq`, `tables`, `reviews`, `specifications` | Ordered accordion and static answers, table rows, testimonial text with stars and bylines, and product features. Use `seo.structuredData` for independently supplied schema answers. |
| `city`, `product`, `industry`, `targeting`, `cards` | Reusable records recovered from the page's public React data or its directory. On local product pages, `nationalProduct` points to the corresponding national route. |
| `counters` | The initial home HTML shows zeros. These records contain the final animated values from the client script, checked in the desktop and mobile DOMs in both languages. |

[English chapters](en/) and [French chapters](fr/) are stored separately. Each language includes nine chapters named `local-products-*.json`, one per unit or service and each containing 48 location pages. The filename uses the underlying English product identifier in both languages. The full French path and localized body remain in each record. The [English](en/queries.json) and [French](fr/queries.json) calculator query responses are additional records outside the path index.

## Business and editorial inventories

| Material | Where to find it |
| --- | --- |
| Business identity, public contact details and AI guide | [Business](business.json), [phone and email placements](../../docs/contacts.csv), [EN inquiry fields](en/contact.json), [FR inquiry fields](fr/contact.json) |
| Client route pairs, menus, city photo identifiers, counters, cost calculator choices and formula text | [Client data](client.json), [calculator rates](../../docs/calculator.csv), [form behavior](../../recovery/FORMS.md) |
| Nine products and services | [18 national records](../../docs/products.csv), [864 city variants](../../docs/city-products.csv), [960 Service schema occurrences](../../docs/services.csv) |
| Eight industry categories and 48 city records per language | [Industries, use cases and recommendations](../../docs/industries.csv), [city names, descriptions, population and images](../../docs/cities.csv) |
| Prices and answers | [Literal dollar mentions](../../docs/price-mentions.csv), [schema and displayed answers](../../docs/questions.csv), [49 tables](../../docs/tables.csv), [testimonials](../../docs/reviews.csv) |
| Four bilingual articles and 18 bilingual keyword targets | [Article index](../../docs/articles.csv), [keyword index](../../docs/keywords.csv), [EN articles](en/articles/), [FR articles](fr/articles/), [EN keyword copy](en/keywords/), [FR keyword copy](fr/keywords/) |
| Company comparisons and broader site topics | [Ranked entities](../../docs/companies.csv), [topics outside the local product series](../../docs/topics.csv), [page inventory](../../docs/pages.csv) |
| Visual and linking relationships | [Media placements](../../docs/page-images.csv), [internal destinations](../../docs/internal-links.csv), [link issues](../../docs/link-issues.csv), [site map](sitemap.json) |

The article Markdown follows the page's reading order and reconstructs the captured HTML tables. The keyword Markdown is the underlying localized copy from the client data. It can contain original broken links. In the price table, line numbers start at one within the normalized `copy` field. The table inventory uses zero-based table and row numbers, with the cells stored as JSON arrays. Import CSV files as UTF-8 text to retain literal prices, phone numbers and punctuation.

The data records claims as presented. Verify rates, coverage, service promises, testimonials and regulatory statements before reuse. In particular, [the migration audit](../../docs/SEO-AEO.md) flags a trailer price error, a city-count conflict and inconsistent statements about the handling of quote details.

## Reproduce the checks

From the repository root, run `python3 tools/check_content.py` with Python 3.9 or newer. It uses the standard library, parses the HTML independently, compares serialized answers with separately captured React responses, and checks the content, link and search exports. The [audit totals](../../docs/content-audit.json), [independent check](../../docs/content-verification.json) and [catalogue browser check](../../docs/lookup-check.json) record the results.

For an exact regeneration check, use an isolated Python environment with the [audit dependencies](../../tools/requirements-audit.txt). The catalogue browser test additionally uses installed Chrome. No network reads are needed once these tools are installed.

```sh
python3 tools/content.py --check
python3 tools/lookup_check.py
```

To inspect a fresh export in a separate location, use `python3 tools/content.py --out /path/to/fresh-folder` and `python3 tools/check_content.py /path/to/fresh-folder`. The explanatory guides and verification reports are maintained separately. The generator reads the local capture and rendered evidence. It never submits a form.
