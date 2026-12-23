# Rebuild verification

## Live phone display

The English and French builds use **(855) - 54 - POTTY (76889)** in 4,271 call links and once in `llms.txt`. All links dial `+18555476889`. All 961 structured phone values remain unchanged. The update changed 1,081 HTML files, one stylesheet and the text guide. Both embedded calculators are unchanged. The header tests passed 40 language and viewport combinations. The responsive review covered 706 layouts and 78 mobile hit tests. The [gallery](screens/index.html) now includes 22 refreshed previews showing the updated phone label. See the current [export hashes](export.sha256) and [test results](verification.json).

## Prelaunch reference

The reference copy is [3ac6d4230c](https://github.com/GrafovGroup/Porta-Potty/commit/3ac6d4230ce65ddc3e8a73cc83df7b22293c2ab8). These are prelaunch results for the new editable project. See [recorded checks](verification.json) and [export hashes](export.sha256) for the Maple Door build.

## Confirmed service area

The rebuilt site lists **48 cities across 10 provinces**. The directory pages, structured lists, search data, sitemap and language pairs agree. The coverage correction affected 23 English and 23 French routes, the app manifest and the AI guide. The other 2,456 exported files matched the previous build byte for byte.

* Scanned all 1,083 HTML files for outdated wording. The comparison allows the coverage corrections in 34 metadata fields, two homepage headings and seven JSON-LD fields. The four homepage counters in each language must match their displayed targets.
* Reran all 46 changed routes in Chrome at six viewport sizes and WebKit at two. All 368 checks passed. The Chrome runner recorded its results before a slow browser shutdown. Separate tests with motion enabled and reduced confirmed the animated city counter finishes at 48 in both languages.
* Replaced all four search screenshots and reviewed all 32 gallery images. No old city total was detected in the reviewed photos, responsive images or hero video frames.
* Repeated the complete URL, internal link and Nginx checks. The full-site browser totals and mock quote results below are the baseline before the copy correction. No form submission or external delivery was needed for this update.

## Rebuild checks

| Coverage | Result |
| --- | --- |
| Brand and mobile controls | The approved Maple Door header and footer passed 40 language and viewport combinations from 320 to 1,600 pixels, covering 134 states. Keyboard, mouse, touch and resize tests covered 12 navigation cases and 42 local destinations. |
| [Visual review](screens/index.html) | 32 screenshots cover eight states in English and French on desktop and mobile. The gallery loaded and decoded all 32 images offline. |
| Rental finder | Eight language and viewport cases passed with 24 navigations, 64 directory filter checks, 16 resets, 48 catalogue filters, 32 icon checks and eight film play and pause cycles. |
| Routing | Both the loopback preview and a separate Nginx 1.30.9 process passed 6,749 GETs each. Each set had 2,486 successful responses, 3,021 expected 301s, 1,080 expected 308s and 162 expected 404s. The last group tests missing and unknown URLs. Nginx also passed a video byte-range check. |
| Search | Retained 1,080 paths, 532 language pairs, 14 alternate French paths and 2,945 structured data blocks. The sitemap grew from 199 to 201 entries. No broken internal links or fragments were detected among 87,237 anchor occurrences and 1,626 fragment links. |
| Service pages | Each homepage reaches all 1,066 primary routes. The remaining 14 aliases are accessible directly. All 96 city pages now link to their nine local services. The 864 local service pages retain their original noindex directives. |
| Contact | All 4,271 phone links matched the prior build, including both error pages. All 1,087 email links on the working pages use info@porta-potty.ca. |
| Browser | All 6,492 Chrome and 2,164 WebKit checks passed. These cover 1,080 routes and two calculator queries at six Chrome and two WebKit viewport sizes. Both homepages and both contact pages passed an additional 32 checks after restoring the French heading capitalization. |
| Quote | Tested 1,007 route mappings, 63 navigations with selections, all 40 calculator actions in the test matrix, 12 invalid fragments, both languages, validation, native fallback, local preview blocking, delayed requests, failures and accepted responses. Intercepted 44 baseline and 12 selection POSTs in memory. Zero real submissions. |

The optional icon generator produced identical files on two consecutive runs after adjusting Chrome’s rendering settings.

The Chrome header harness reported a slow browser shutdown after its 40 cases completed. Its contexts closed and its results showed zero failures. No security policy was relaxed for testing.

The original application and private server were not used by the rebuilt pages. These prelaunch tests did not access production. The separate [production report](launch.md) covers the later cutover, HTTPS, redirects and notification settings. Both subsequent live test emails arrived. Indexing and traffic remain unverified. See the [handoff](../deploy/README.md), [Formspree checklist](../FORM.md) and [URL review](../URLS.md).

## Repeating the checks

From the website folder, build to a fresh destination. The hashes apply before editing or switching the selected logo.

```sh
python3 project.py build ../recheck
(cd ../recheck && shasum -a 256 -c ../website/checks/export.sha256)
python3 tests/urls.py ../recheck
python3 tests/quote.py ../recheck
python3 tests/quote_journey.py ../recheck
python3 tests/nginx_routes.py ../recheck --nginx /path/to/nginx --mime /path/to/mime.types
python3 project.py serve ../recheck
```

Chrome tests use Playwright for Python and locally installed Google Chrome. From a second terminal in the website folder, run the following against the local server.

```sh
python3 tests/chrome.py --out ../headers.json
python3 tests/navigation.py --out ../navigation.json
python3 tests/rentals.py --out ../rentals.json
```

The URL and Nginx comparisons require the reference repository one directory up or its path through `--archive`. For the all-page Chrome audit, run this from the reference repository root while the test server is running.

```sh
python3 tools/browser.py http://127.0.0.1:8797 recheck browser-results.json --sizes 1440x960,390x844,320x700,768x900,1024x800,1280x720
```
