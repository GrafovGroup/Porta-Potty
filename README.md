# Porta-Potty.ca preservation and recovery

Captured **December 16, 2026 in Toronto**. This collection preserves the original public responses, an editable bilingual reconstruction, 346 live visual references and evidence for 1,080 working page paths plus two calculator query states.

**The public front end can run independently. Keep the original service until its private data and lead delivery have been recovered or replaced.** See [deletion readiness](docs/DELETION.md).

[Restore and edit](docs/RESTORE.md) · [Search](docs/lookup.html) · [Page list](docs/pages.csv) · [Visual gallery](recovery/reference/index.html) · [Content guide](archive/content/README.md) · [SEO and migration](docs/SEO-AEO.md) · [Tests](docs/VERIFICATION.md)

## Open a working copy

From a fresh clone or the extracted repository folder, run these commands with Python 3.9 or newer. No outside packages, site credentials, original application server or remote assets are required.

```sh
python3 tools/verify.py
python3 recovery/rebuild.py editable
python3 editable/project.py build
python3 recovery/check.py editable/dist
python3 editable/project.py serve
```

Open [English](http://127.0.0.1:8796/), [French](http://127.0.0.1:8796/fr), [a Toronto product](http://127.0.0.1:8796/locations/toronto/standard-portable-toilet-rental) or [the calculator](http://127.0.0.1:8796/free-cost-calculator). Stop with Ctrl+C. Open the gallery and search HTML files from disk for their interactive views. GitHub's file viewer displays source code.

Use the generated `editable/` directory for changes. Its [editing guide](recovery/PROJECT.md.in) describes the shared templates, page bodies, head metadata, data bindings, controls and local assets. **Do not publish or preview the raw archive as an application.** It contains original scripts that may make network requests. The reconstruction blocks submissions and tracking. Public phone, email and external links remain user-activated.

## Where to look

| Material | Contents |
| --- | --- |
| [Original pages and assets](site/) · [discovery](docs/DISCOVERY.md) | 534 English and 546 French paths. The [sitemap](site/sitemap.xml) lists just 199. The [link analysis](docs/internal-links.csv) and client route builders identified 304 paths unreachable through homepage anchor walks. |
| [Reusable text and browser data](archive/content/README.md) | 50 JSON files, 44 Markdown documents and 23 structured CSV exports. Includes nine [products](docs/products.csv), eight [industries](docs/industries.csv), 48 [cities](docs/cities.csv), 864 [city-product pages](docs/city-products.csv), [articles](docs/articles.csv), [pricing](docs/price-mentions.csv), [tables](docs/tables.csv), [reviews](docs/reviews.csv) and [answers](docs/questions.csv). |
| [Language map](docs/language-pairs.csv) · [migration](docs/migration.csv) | 532 English/French pairs, 14 French aliases, two calculator paths and two language-query choices. Original defects and proposed destinations are distinguished from the limited repairs in the working copy. |
| [URL inventory](docs/url-map.csv) · [responses](archive/responses.jsonl) · [representations](archive/representations.jsonl) | 6,498 distinct URL observations, plus 1,082 application payloads and 1,305 negotiated WebP copies. The [lookup](docs/lookup.html) searches all 8,885 response records. |
| [Photography](docs/images.csv) · [fonts](docs/fonts.csv) · [video](docs/videos.csv) | 87 source photographs, two icon files plus one versioned icon request, 1,305 JPEG and 1,305 WebP renditions, seven fonts, one MP4, one CSS bundle and 28 first-party JavaScript files. |
| [Gallery guide](recovery/reference/README.md) · [browser activity](recovery/reference/observations.json) | 274 full-page and 72 state captures with layout and style measurements. Also 274 [live DOM samples](archive/rendered/) and 1,082 [rendered DOM replays](archive/replayed/manifest.csv) generated from disk. |
| [Reconstruction](recovery/README.md) · [form contracts](recovery/FORMS.md) | Shared English and French templates, local video and images, working calculators, menus, FAQ controls, language links and a quote preview. Backend and analytics requirements are documented separately. |
| [Verification](docs/VERIFICATION.md) · [file checksums](SHA256SUMS) · [export checksums](docs/export.sha256) | Repeated public reads, six Chrome viewport sizes, 3,941 local HTTP checks, original-versus-rebuilt interaction results, image comparisons and an isolated editing test. |

![English homepage from the public desktop site](recovery/reference/images/home-en-desktop.jpg)
