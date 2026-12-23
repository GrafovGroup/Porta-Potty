# Porta-Potty.ca URL and search continuity

This build retains **all 1,080 working page paths**, including 534 English and 546 French paths. The sitemap includes every original entry and two existing service directories. Preserving search signals reduces migration risk. Search positions and traffic after a relaunch remain unverified.

## Route contract

Use `https://porta-potty.ca` as the public origin. The route rules must run at the public host, including its CDN if applicable. Uploading a static directory alone does not activate [redirects.json](public/redirects.json) or the language query handler. The local server in [project.py](project.py) demonstrates the rules and deliberately sends a preview-only `X-Robots-Tag: noindex, nofollow` response header.

| Incoming URL | Public behavior |
| --- | --- |
| Existing extensionless path, including all 14 secondary French spellings | Serve that page directly with HTTP 200. Preserve its canonical URL. |
| `/embed/calculator`, `?lang=en`, `?lang=fr` on that path | Serve English by default or explicit `en`, French for `fr`. Vary any cache by language. These are three requests and two documents. |
| `/embed/calculator-fr.html` | Use a 301 to `/embed/calculator?lang=fr`. This file implements the French query response. |
| Known non-root page with a trailing slash | Use a 308 to the original slashless page, including `/fr/` to `/fr`. |
| `/index.html` or a page directory's `index.html` | Use a 301 to the clean route. The original root index filename returned 404. It would otherwise create another copy on common static hosts. |
| Broken French path listed in the redirect table, with or without a trailing slash | Use the listed 301 in one step. Keep campaign parameters before any fragment. |
| Original `/images/` URLs | Serve all 87 source images unchanged, including the social card photos. |
| Archived `/_next/image` queries | Redirect the 1,305 known source and width combinations by 301 to their local WebP files under `/resized/`. The source, width and quality query parameters are consumed by this mapping. No runtime image proxy is needed. |
| Original seven `/_next/static/` fonts and one stylesheet | Use a 301 to the matching `/static/` path. The file contents remain identical. |
| Other unknown paths | Return HTTP 404 with the relevant language error page. Avoid redirecting unknown URLs to a homepage or serving errors with HTTP 200. |
| Plain HTTP or the www host | Retain permanent 301 forwarding to HTTPS on the apex host. Combine host and path repairs where possible and preserve query strings. |

The local loopback tests cover paths and queries. HTTPS certificates, HTTP and www forwarding, DNS and public cache behavior require separate deployment checks.

## Repairs and preserved signals

The redirect table contains one observed 308 and **208 new permanent repairs** for 222 links that returned 404. The source links now point directly to their destinations. The migration worksheet also recorded exploratory requests. Those guesses did not become redirect rules. The image, font and stylesheet mappings are separate from this page table.

* **192 city and product paths** retained the city and French language. For example, `/fr/emplacements/toronto/location-toilette-portative-standard` now redirects to the original French page at `/fr/emplacements/toronto/location-standard-portable-toilet`.
* **15 paths** combined the French prefix with an English keyword slug. They now use the verified French equivalents.
* **One calculator link** at `/fr/free-cost-calculator` now goes to `/fr#calculator`. The French homepage contains the working tool. No separate French edition of the English guide was found. This destination is a functional fallback, so the guide still has no French hreflang pair.

All 532 primary language pairs retain reciprocal `en-CA` and `fr-CA` alternates with `x-default` pointing to English. The 14 secondary French spellings retain the primary French canonicals and primary alternate pairs. The language switch on each of the 864 city and product pages now stays on the corresponding city and product.

## Service coverage

The approved count is **48 cities across all 10 provinces**. Each city has one English and one French page. Both language versions of the city and location directories link to the same 48 cities. The homepage counters and the city finder agree with those directories.

The count correction affects 23 English and 23 French page paths. It updates the city claims in the page copy, 34 title and metadata fields and seven structured data fields. The French About page gives the exact count and the French comparison guide uses the same localized description in the visible entry and the schema. No URL, canonical, hreflang, sitemap entry, phone link or indexing directive changed in this correction. Historical comparisons still read the original values from the archive.

## Access from the homepages

Following HTML links from either homepage reaches **1,066 distinct paths**, up from 776 in the capture. Only the 14 secondary French spellings remain outside navigation. Those aliases still work when opened directly.

* All 96 city pages now link to their nine local service pages. The original four cards and five additional cards per city use the catalogue's product names, images and prices. The French cards show the same amounts with French billing units. These 480 additions include links to 128 previously unreachable service pages. All 864 service pages retain their original noindex directives.
* The English footer links to the calculator guide. Its embed instructions now include English and French previews. The French footer links to the French calculator on the homepage.

## Search metadata

| Search signal | Result |
| --- | --- |
| Canonicals | 1,065 self-references, 14 aliases and one widget without a canonical |
| Indexing | The 864 city and product combinations and the widget retain noindex. The other 215 pages retain their original directives. |
| [Sitemap](public/sitemap.xml) | All 201 entries are indexable and self-canonical. The original 199 retain all metadata. The appended directories `/locations` and `/fr/emplacements` omit modification dates because their actual dates are unknown. |
| [Crawler rules](public/robots.txt) and [AI guide](public/llms.txt) | Crawler rules are unchanged. Both service coverage statements in the AI guide and the [web manifest](public/manifest.webmanifest) describe 48 cities. |
| Open Graph and Twitter | Preserved URLs and images. Titles, descriptions and image labels reflect the corrected city count. Updated the incorrect Open Graph width and height fields on all 1,079 cards from the actual dimensions of 19 original image files. |
| Structured data | All 2,945 JSON-LD blocks retained. The coverage correction updates breadcrumb, FAQ and service area text. The 6,124 first-party URL references point to local pages or files. All 961 schema phone values are `+18555476889`. |
| Contact links | All 4,269 page phone links and both error page links display `(855) - 54 - POTTY (76889)` and dial `+18555476889`. All 1,087 email links use `info@porta-potty.ca`. See [quote delivery](FORM.md) for separate verification of form routing. |

## Run the regression test

From this folder, use Python 3.9 or newer. The default test builds a temporary export, starts a private loopback server on a free port and removes the temporary build afterward.

```sh
python3 tests/urls.py
```

To check an existing export or use a separately stored original archive, supply the paths explicitly. The archive root contains `docs/`, `site/` and `archive/`. The test reads that material for comparison. Editing and serving the website are independent of the archive.

```sh
python3 tests/urls.py /path/to/export --archive /path/to/Porta-Potty.ca
```

The test compares the original and rebuilt titles, headings, metadata, indexing, structured data, language pairs, contact labels, navigation, fragments and social image bytes. It independently derives repair destinations from the translation inventory. It checks all nine product cards on each city page, including the five added headings, local links, prices, image files and responsive variants. It follows the link graph separately from each homepage.

The HTTP checks exercise every captured page and calculator state, confirm redirect codes and query preservation, compare response bytes and check the remaining historical 404s. The 87,237 internal link occurrences include both explicit calculator query states. The test sends no form data, activates no contact link and never follows external URLs.

## Before public release

1. Check historical landing pages, backlinks and campaign destinations against the retained paths. Add permanent rules only for confirmed equivalents.
2. Verify local service availability and rates. The original Service markup lists six offers even though the city pages advertise nine types. Its URLs point to English city pages, and the Product markup has an inconsistent trailer price range. The original archive's `docs/SEO-AEO.md` records those issues. This rebuild keeps the captured claims pending confirmation.
3. Keep staging private. On the public host remove the blanket preview exclusion and retain the individual page directives. Confirm canonical tags, alternate links, search verification, localized error statuses, contact delivery and calculator language switching on the chosen host.
4. Check sitemap dates against real changes before submitting the sitemap. Monitor indexing, crawler errors, traffic and inquiries by language and landing page after release. Retain a rollback copy.
