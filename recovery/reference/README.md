# Porta-Potty.ca visual reference

[Open the gallery](index.html) from disk to browse **346 live screenshots**. Search the title, address or action in either language. Choose **Pages** or **Interactions**, then use the language and device buttons to compare the same example. Each image has a linkable address fragment. Arrow keys step through the current results. **Actual size** shows the original pixels.

[English desktop](images/home-en-desktop.jpg) · [French mobile](images/home-fr-mobile.jpg) · [Image inventory](index.json) · [Layout measurements](layout.json) · [Browser observations](observations.json) · [Coverage](coverage.json)

## What the gallery contains

Chrome captured the public site on December 16, 2026, from 10:02 to 10:07 p.m. Toronto time. Times in the inventory are UTC on December 17. The records include the initial and final URL, HTTP status, title, capture time, browser, language, device size, scroll offset and JPEG dimensions.

| Live images | Desktop | Mobile | Total |
| --- | ---: | ---: | ---: |
| English full pages | 69 | 69 | 138 |
| French full pages | 68 | 68 | 136 |
| English interaction states | 20 | 18 | 38 |
| French interaction states | 18 | 16 | 34 |
| **Total** | **175** | **171** | **346** |

The 274 full-length screenshots cover 135 successful URLs and two error paths at both widths. The 72 additional screenshots show the visible browser window during interactions. There are 342 distinct JPEG hashes. Each desktop embed fits in the window, so centring its form produced an identical image. Both error paths showed the same English page at each width.

- **Navigation and interactions** include the [unit dropdown](images/home-nav-products-en-desktop.jpg), [French industries dropdown](images/home-nav-industries-fr-desktop.jpg), [mobile menu](images/home-nav-fr-mobile.jpg), [scrolled header](images/home-stats-en-desktop.jpg), [unit hover](images/home-hover-en-desktop.jpg), [expanded answer](images/faq-answer-fr-mobile.jpg), [footer and mobile actions](images/home-footer-en-mobile.jpg) and [playing video](images/home-motion-en-desktop.jpg).
- **Catalogue and landing pages** include every non-city URL in the published page sitemap. Compare the [product grid](images/products-en-desktop.jpg), [trailer details](images/trailer-fr-mobile.jpg), [construction industry](images/construction-en-desktop.jpg), [rental pricing](images/pricing-fr-desktop.jpg), [company rankings](images/ranking-en-mobile.jpg) and [buying information](images/buy-fr-desktop.jpg).
- **Local examples** cover Toronto, Montréal, Charlottetown, Surrey and Windsor in both languages, plus [city](images/cities-fr-desktop.jpg) and [location](images/locations-en-mobile.jpg) directories. The English [Surrey](images/surrey-en-desktop.jpg) and [Windsor](images/windsor-en-mobile.jpg) pages have an extra section about one-day and one-evening rentals. The local examples include each of the nine product and service categories, from [standard units in Toronto](images/local-standard-en-desktop.jpg) to [septic pumping in Fredericton](images/local-septic-fr-mobile.jpg).
- **Editorial and support** include both blog indexes, all four articles in English and French, the FAQ, About, privacy and terms pages, both contact forms and two intentional 404s. The [French 404 path](images/error-fr-mobile.jpg) renders the English error screen after hydration.
- **Quotes and calculators** include [focused contact fields](images/contact-focus-fr-mobile.jpg), the [standalone calculator](images/calculator-en-desktop.jpg), [French embed](images/embed-fr-mobile.jpg), [normal estimate](images/home-estimate-en-mobile.jpg) and [four heated units for a weekend with both surcharges](images/home-rush-en-mobile.jpg). The original French embed shows French content despite its English browser title and HTML language. No live form was submitted. No customer information was entered.

The [coverage audit](coverage.json) groups successful primary-origin HTML responses by declared language, ordered section classes and the numbers of tables, forms, buttons and article elements. The examples cover all 42 observed structural groups. This method can group pages with different copy, imagery or layouts inside a section. It cannot identify an original source template with certainty. Use the [page inventory](../../docs/pages.csv) for all paths.

## Capture method

1. Chrome 159.0.8154.107 opened each URL with a fresh context, a Canadian English or French locale, Toronto time and device scale 1. Desktop used 1,600 × 1,000 CSS pixels. Mobile used a 390 × 844 touch viewport in Chrome emulation. These are browser measurements, not hardware tests.
2. The recorder allowed public same-site display requests using GET and reused a per-run cache of original subresources. It denied service workers, third-party tracking scripts, API access and speculative router reads. The activity lists omit speculative requests. They record the two blocked scripts on app.wtf.ca and the blocked first-party tracking endpoint. No tracking code from those services was executed.
3. The recorder set reduced motion, waited for fonts, requested lazy images, restored their loading attributes and traversed the document to reveal scroll-triggered components. It returned to the top and paused the hero video on its first frame. Chrome restarts the desktop hero panel's delayed fade when resizing for a full-page export. The recorder advanced the hero entrance to its final frame only during this screenshot. The four motion views show normal motion with the video playing.
4. The [rendered DOM files](../../archive/rendered/) are UTF-8 browser serializations after scrolling and returning to the top, before the menu and form interactions. They contain original scripts. Read them as text. The direct response bytes are preserved separately in the [site](../../site/) and [archive](../../archive/) trees.
5. JPEG quality is 91. Each full-page capture reaches the end of the document. On both the French and English versions of the trailer and septic service details, Chrome's full extent was 435 and 392 pixels respectively on the 390-pixel viewport. The reference shows the visible width, retaining the untrimmed width in `chromeExtent`. These are original overflows.

Across the sample, 328 distinct allowed request URLs had a successful capture and two intentional error URLs returned 404. The rendered references include 395 first-party URLs, including metadata and preloads, plus the two denied scripts. No page exceptions or undecoded images were recorded. The sampled DOM contained 829 distinct link destinations, including 36 first-party 404 targets and 15 external or non-HTTP links. See the [site-wide link report](../../docs/link-issues.csv) for broader findings.

## Design measurements

The [original stylesheet](../../site/_next/static/chunks/0bi1e1nwnkpdn.css) and [seven WOFF2 files](../../site/_next/static/media/) define Inter at weights 300, 400, 500, 600, 700 and 800. The base is 16 px with a 24 px line height. Spacing utilities use a quarter-rem step. Headings, body copy, labels and controls share the Inter family.

| English component | Desktop at 1,600 px | Mobile at 390 px |
| --- | --- | --- |
| Fixed navigation | 81 px high including the border, 1,400 px outer width, 32 px side padding | 65 px high, 16 px side padding, 40 px menu toggle |
| Brand icon | 42 × 42 px | 42 × 42 px |
| Home hero | 920 px tall, 1,184 px inner grid, 48 px gaps and a 7/5 column split | 929 px tall, 342 px copy width, single column |
| Hero heading | Inter 800, 64 px with 70.4 px line height, −1.6 px tracking | 36 px with 39.6 px line height, −0.9 px tracking |
| Hero introduction | 20 px with 32.5 px line height | 18 px with 29.25 px line height |
| Primary quote link | 270 × 62 px, 12 px corners, 18 px bold text | 342 × 60 px, same radius and type |
| Statistics grid | Four tracks of 215.5 px | Two tracks of 142 px |
| First fleet card | 373 × 411 px, white surface with rounded corners and a shadow | 342 × 411 px |
| Calculator form | 622 × 549 px, 48 px selects | 276 × 585 px, 48 px selects |
| First FAQ button | 702 × 64 px, 20 px vertical and 24 px horizontal padding | 356 × 80 px, same padding |
| Contact form | 504 × 586 px, fields in two columns | 342 × 774 px, stacked fields |
| Message field | 504 × 122 px, 12 px corners | 342 × 122 px |
| Footer | Four 268 px tracks, 48 px gaps, 714 px tall | One 358 px track, 1,906 px tall |

The English home was 10,034 px tall on desktop and 19,086 px on mobile. French measured 10,347 px and 19,461 px. The French desktop headline uses three lines instead of two. The French mobile calculator form reaches 605 px high. Each entry in [layout.json](layout.json) measures the first matching instance of each listed selector. Hidden controls can have zero width or height.

The home [hero video](../../site/videos/hero.mp4) is a 960 × 540 muted loop with a [poster](../../site/images/hero.jpg). It uses cover sizing, grayscale, an 80 px extension above and below the hero and a dark green gradient overlay. The hero has a minimum height of 92vh. A light lower gradient meets the overlapping white statistics card. The header changes from translucent green to white on scroll.

| Palette | CSS values |
| --- | --- |
| Primary, dark and light greens | `#1B5E20`, `#0D3B13`, `#2E7D32` |
| Accent, dark accent and highlight | `#FF8F00`, `#E65100`, `#FFB300` |
| Page, dark page and section backgrounds | `#FAFAFA`, `#0F1A12`, `#F0F4F1` |
| Main text, secondary text and text on dark | `#1E293B`, `#64748B`, `#E2E8F0` |
| Light and dark cards | `#FFFFFF`, `#1A2E1E` |

| Minimum viewport at the default 16 px root | Responsive behaviour |
| --- | --- |
| Below 640 px | Stacked hero actions, one-column fleet and industry lists, two-column statistics and cities, compact menu |
| 40 rem or 640 px | Wider gutters, 48 px home heading, primary actions move side by side |
| 48 rem or 768 px | Two-column fleet, industry, process and footer grids, three review columns, four city columns |
| 64 rem or 1,024 px | Desktop navigation and phone, hero side panel, three fleet columns, four industry, process and footer columns |
| 80 rem or 1,280 px | Home heading reaches 64 px, wider menu item spacing and 14 px desktop navigation |
| 96 rem or 1,536 px | Additional large-screen utility rules in the original stylesheet |

## Independent comparison with the reconstruction

The local comparison used a loopback-only preview of a clean export. The browser denied nonlocal requests and recorded script failures, failed resources and undecoded images. It used the same viewport dimensions and JPEG settings as the live capture. The [full comparison](comparison.json) gives positions and selected styles, image hashes and per-view pixel differences. The [CSV summary](comparison.csv) is easier to filter.

A differing pixel in this report means that at least one RGB channel differs by more than 10 on a 0–255 scale, or the pixel lies outside the common extent. The percentage uses the union of the two image areas. It preserves the top-left origin, so content pushed down by a single line can change a large area even where the elements themselves look identical. Masks and image alignment are not used in the main comparison.

**Full pages.** All 270 successful page views loaded without browser errors, missing resources or unexpected network requests. The live and local images had the same dimensions in 247 views. Seven differed by one pixel in height and 16 by 40 pixels. There were 24 byte-identical JPEGs. In 254 views fewer than 1% of pixels differed at the threshold above. The median percentage across all 270 was 0.001755%. Of the 270 views, 270 matched on every sampled style property and 252 had no measured component shift exceeding one CSS pixel. The per-view measurements include a total of 6,618 matched component pairs.

**Price wrapping explains the largest full-page differences.** The original price strings extended beyond their text boxes by 27–123 px in the 36 product examples. The offline site permits a break before the billing interval and emergency wrapping on narrow screens. This adds 40 px to the height of 16 phone pages, shifting everything below. On desktop it changes the height of the price block in the sidebar without moving the long main text. All 36 rebuilt price boxes fit their available width with the same text. In a separate [diagnostic control](prices.json), the browser removed only these wrapping changes in temporary tabs. The worst remaining difference was 0.03242% of pixels. This control left the tested export untouched.

**Interactive views and errors.** The [state replay](states.json) compared all 72 interactions and the four expected 404 renders. All four error JPEGs were byte-identical to the originals. In particular, the French URL initially delivers an empty shell on the old server. The reconstructed route reproduces the English screen that Chrome actually displayed. No unexpected network or page errors were recorded.

- On eight contact images, the local header clearance changes the centred scroll position by 42–43 px. Restoring the original scroll offset in the test brought differences below 0.008% of pixels in each case.
- In the four scrolled homepage views the original moves the video background even when the visitor requests reduced motion. The reconstruction suppresses that movement under this preference. With normal motion enabled in a diagnostic pass, all four differences fell below 0.03%.
- The four playing video frames were not time-synchronized. Among the remaining 56 interactive views, including menus, footer, calculator and expanded answer states, the largest difference was below 0.47%.

**Content behind controls.** An additional [browser test](controls.json) ran the captured application and the exported site independently, using only disk responses in isolated contexts. It compared 41 URL examples, including 19 calculator pages and all nine Toronto product categories in both languages. The two homepages exercised every combination of six types, five durations, 50 unit counts and four fee settings. Other calculator examples tested counts 1, 4, 5, 19, 20 and 50 to cover both discount thresholds. The two implementations matched on **24,240 calculated outputs**, 112 opened answers, 16 form control definitions and 56 navigation, phone and quote links. This verifies visible behaviour only. Neither test sent a form or attempted to reproduce email delivery.

### Repeating the comparisons offline

The site itself needs only the dependencies described in [restoration instructions](../../docs/RESTORE.md). The deeper audit additionally uses Chrome and [the audit packages](../../tools/requirements-audit.txt). Run the following from the repository root after building the project in `my-site` and starting its preview on port 8796. Report files in this example go to a separate `review` directory.

```sh
mkdir -p review
python3 tools/visual.py --check
python3 tools/visual_coverage.py --out review/coverage.json
python3 tools/compare_ui.py my-site/dist > review/controls.json
python3 tools/visual_compare.py --out review/comparison --jobs 4
python3 tools/visual_states.py --out review/states.json
python3 tools/visual_prices.py --out review/prices.json
```

The capture machine occasionally stopped receiving Chrome shutdown acknowledgements after the tested tabs had closed. The last driver process was stopped after all 270 images had been measured. The tool now writes its results before waiting for driver shutdown.

The JPEG comparison tools take `--base http://127.0.0.1:PORT` for another preview port. The base and interactive comparisons accept `--save review/images` for disposable local screenshots. File integrity and equivalent UI behaviour can be tested offline. Repeated rendering can change small pixel regions because browser builds, font rasterization, animation timing and playback vary.

The [capture recorder](../../tools/visual.py) uses the internet only with its explicit live option. It is not required for rebuilding. Keep the original screenshots and DOM snapshots intact. For a new capture use a separate directory. The gallery stores its inventory directly in HTML, so filtering and zooming work without a server.
