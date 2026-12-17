# Verification record

The measured capture and browser evidence below belongs to the December 16, 2026 Toronto preservation run. The private recovery receipt is written after publication so it can identify the exact commit, ZIP hash and independently restored outputs without a circular checksum. Do not infer recovery of a backend, production form delivery or unpublished data from a passed browser test.

## Independent network comparisons

| Test | Result | Evidence |
| --- | --- | --- |
| Primary acquisition with requests and another read with HTTPX | All 2,891 matched for status, Location and decoded-body SHA-256. Includes 369 observed 404s. | [Responses](../archive/responses.jsonl) and [recheck](../archive/recheck.csv) |
| Separate curl reads of successful apex URLs | 2,518 of 2,518 matched original status and body digest, including the two language choices, fonts, video and all default image widths. | [Third read](../archive/third-read.csv) |
| Further slash and host observations, independently repeated | 3,607 of 3,607 matched status, Location and digest. Together with the main readings they account for 2,532 permanent 301s and 1,079 permanent 308s. | [Probes](../archive/probes.jsonl), [second reads](../archive/probe-check.csv), [redirect chains](url-map.csv) |
| Additional negotiated representations | 1,305 WebP images and 1,082 React Server Component responses, each obtained twice. 2,384 were byte-identical. Three differed only in a pair of generated record keys. | [First](../archive/representations.jsonl), [second](../archive/representations-recheck.jsonl), [changed bodies](../archive/changes/) |

The three variations are the bare calculator embed and its two explicit language queries. The check allows exactly two known Flight key positions per differing response, requires a repeated 21-character identifier followed by the viewport and metadata suffixes, then compares every other byte. The saved HTML for those URLs was identical across all three primary reads. HTTP responses were checked against the same public deployment. Identical public bytes are not evidence of independent origin servers or uncached backend data.

The [media checks](asset-audit.json) decoded 2,700 image responses, including icon formats and both profiles for every configured width. They parsed all seven WOFF2 fonts and the SVG, decoded all 193 video frames and inspected all 346 gallery JPEGs. The [gallery coverage](../recovery/reference/coverage.json) separates live network requests, intentionally blocked tracking and observed destinations.

## Independent content and rendering checks

* The [content checker](content-verification.json) used a separate standard-library HTML parser. It covered 1,080 paths and two queries, 20,589 heading occurrences on primary paths, 1,971 image elements, 49 tables, 845 cells, 5,346 specification occurrences, 10 review placements and 2,945 JSON-LD blocks. The exporter also compares client data to the [component payloads](../archive/flight/). Both query states are independently indexed.
* The [search test](lookup-check.json) opened the catalogue on desktop and mobile with 8,885 response records. It exercised text, path and category lookups and resource filtering.
* [Archived application replay](../archive/replayed/summary.json) used a separate synthetic origin with every request fulfilled from disk or blocked, including prefetch, tracking and all non-GET operations. Chrome loaded the original scripts in this isolated profile, using captured images. All 1,082 successful HTML responses matched the export for normalized body copy, heading sequences and anchor counts. This comparison strips whitespace, discretionary breaks, script/style/template text and hidden answers. The homepage comparison waits for animated totals and uses the reconstructed counters. Other pages use the static export. The [per-URL evidence](../archive/replayed/manifest.csv) includes a rendered DOM digest and normalized text digest. This is separate from the 274 live DOM samples.
* The [static reconstruction audit](static-checks.json) verifies 27,199 metadata and head elements, JSON-LD equivalence, 3,496 hidden accordion answers, 1,407 asset and discovery digests, all 18,905 optimized-image references, 42 CSS references, all 85,690 internal anchor instances including query-state HTML, all paired switches, 1,080 fragment checks and two error documents. It permits identified link and skip-target repairs. The graph of the untouched primary HTML alone has 85,670 internal anchors.
* The [editing drill](edit-check.json) created 4,664 independent project files, then rebuilt the 2,493-file baseline. Synthetic edits to one French page, the English footer and French calculator changed exactly the expected 543 files and left 1,950 unchanged. There were no changes to the archive.
* The [local HTTP checks](http.json) made 3,941 GETs. They cover 1,080 page paths, two query variants, 1,079 trailing-slash redirects, 369 correct error statuses, 103 direct assets, 1,305 local responsive images, two interface files and an MP4 range. Production host and scheme changes were verified against the live edge and require future web-server configuration.
* [Desktop and mobile](browser.json) and [four more sizes](additional-widths.json) cover all 1,082 URLs at 320×700, 390×844, 768×900, 1024×800, 1280×720 and 1440×960. The 6,492 loads used clean Chrome contexts with service workers disabled, outside requests intercepted and external DNS/proxy access blocked. No unresolved page, JavaScript, console, link, fragment, unrequested network, image decoding, font loading, video playback or measured overflow findings remained. Each context was closed after its viewport run. Occasional slow Chrome process shutdown occurred after the recorded checks.
* [Offline interactions](interactions.json) cover valid and invalid synthetic quotes, error recovery, keyboard and mobile navigation, sticky calls to action, language switching, calculator examples and FAQs. All submissions remain disabled. [Original versus replacement controls](../recovery/reference/controls.json) independently compared 24,240 price results, 112 expanded answers, 16 form-field contracts and 56 menu and phone/quote links.

## Visual fidelity

All 346 references were checked. The [comparison](../recovery/reference/comparison.csv) covers 270 successful desktop and mobile full-page views. The [state report](../recovery/reference/states.json) covers 72 interactions and four error views. 247 of the 270 successful views matched the original dimensions. Of the remaining 23, 16 had an extra 40 pixels to fit product prices and seven differed by one pixel. The median full-page area differing by more than ten intensity levels in any channel was 0.001755%. The [gallery guide](../recovery/reference/README.md) explains motion, scrolling, wrapping and the separate price control experiment. Measurements sample specific browser states. They do not guarantee identical pixels in every browser or with every font rasterizer.

## Repeat locally

```sh
python3 tools/verify.py
python3 tools/check_content.py
python3 recovery/rebuild.py my-site
python3 my-site/project.py build
python3 tools/inventory.py my-site/dist --check docs/export.sha256
python3 recovery/check.py my-site/dist
python3 recovery/test_edit.py
python3 my-site/project.py serve
```

In a second terminal in the repository, run `python3 tools/test_routes.py http://127.0.0.1:8796`. For the optional Chrome audit, use an isolated Python environment with [audit dependencies](../tools/requirements-audit.txt) and locally installed Chrome. The optional analysis packages are unnecessary for restoration or use of the project. Use new output names to keep the historical reports intact.

```sh
python3 tools/browser.py http://127.0.0.1:8796 my-site/dist retest.json
python3 tools/browser.py http://127.0.0.1:8796 my-site/dist widths.json --sizes 320x700,768x900,1024x800,1280x720
python3 tools/interactions.py http://127.0.0.1:8796
python3 tools/visual.py --check
python3 tools/compare_ui.py my-site/dist
python3 tools/visual_compare.py --base http://127.0.0.1:8796 --out comparison-retest
python3 tools/replay.py my-site/dist replay-retest
```

A checksum covers the bytes listed in its manifest. Compare the exact file list as well. The release-level restore drill checks a new build from each copy in separate clean folders. For an independent repeat, follow [RESTORE.md](RESTORE.md), build each into a fresh directory, and run the export inventory command above on both. Do not reuse a prebuilt dist folder.
