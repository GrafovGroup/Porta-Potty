# Rebuild the public website

[Editing guide](PROJECT.md.in) · [Forms and integrations](FORMS.md) · [Visual references](reference/index.html) · [Original URL inventory](../docs/url-map.csv) · [Translation pairs](../docs/language-pairs.csv)

The generator creates a **separate working project**. It uses the captured HTML and public asset responses. It does not run the original browser bundles. The generated folder can travel by itself. Keep the original repository or recovery ZIP as the immutable reference.

## Start with a fresh export

From the repository root, run the following with Python 3.9 or later. Choose unused names so an earlier edit or export cannot be overwritten. No third-party packages, original developer tools, remote images or server credentials are needed.

```sh
python3 recovery/rebuild.py my-site
python3 my-site/project.py build
python3 recovery/check.py my-site/dist
python3 my-site/project.py serve
```

Visit [the homepage](http://127.0.0.1:8796/), [French](http://127.0.0.1:8796/fr), [Toronto](http://127.0.0.1:8796/toronto), [a local product](http://127.0.0.1:8796/fr/emplacements/toronto/location-standard-portable-toilet), [the calculator](http://127.0.0.1:8796/free-cost-calculator) or [the form simulation](http://127.0.0.1:8796/contact). Stop the loopback server with Ctrl+C. The generated `my-site/README.md` covers subsequent edits, additional export directories and temporary previews. The acquisition-only `--draft` option permits incomplete input and should be omitted for restoration.

## Working set

| Component | What it contains |
| --- | --- |
| `pages` | 1,080 route folders plus a French embed variant. Each holds editable `body.html`, `head.html` and `page.json`. |
| `templates` | Shared shell plus English and French navigation, footer and calculator forms. Header and footer links remain editable in ordinary HTML. The per-page switch target and control IDs are inserted at build time. |
| `public` | 1,407 captured files, including 1,305 negotiated responsive images. Also contains the two local interface files, an explicit redirect file and two error screens. |
| `project.py` | Independent builder and HTTP preview. Serves clean paths without slash redirects to directories, supports media byte ranges and rejects data submissions. |
| `dist` | 2,493 exported files. Includes the 1,080 routes, one alternate French calculator file, two error screens and all local assets. Source edits require a new build. |

## Deliberate differences from production

- **URLs.** The project retains all discovered 200 page paths, including 14 secondary French paths. Its 1,078 paired language switches include 864 changes that lead to the appropriate translated page. Existing head metadata remains as captured. Language mappings are documented separately for migration review.
- **Broken links.** The reconstruction repairs 222 links that led to 404 responses. The 192 translated city-product slugs now lead to their verified French routes using English product suffixes. Another 29 links use verified French landing slugs. The remaining calculator switch leads to `/fr#calculator`, the existing French widget with site navigation. The preview preserves the 404 status of missing addresses themselves. The original English calculator guide has no discovered French counterpart. The reconstruction supplies missing `#main` skip targets on 1,014 pages and localizes absolute links back to the site.
- **Embed.** `/embed/calculator` and `?lang=en` share the same visible markup. `?lang=fr` uses `embed/calculator-fr.html` and the corrected document language `fr-CA`. The language query requires a server rewrite on another host. The public example iframe code retains its original domain as visible text. The French 404 response initially contains an empty shell. The live browser shows the English 404 design, so both exported error files use that captured screen.
- **Runtime.** Local HTML, regular links, original compiled style rules, locally served media and a small script replace Next.js, prefetching, hydration and live image resizing. The archived JavaScript remains available for inspection. French and English FAQ answers were decoded from embedded component data, including byte-counted strings, and placed in collapsible HTML. The static site does not query an application server.
- **Motion.** Native browser transitions reproduce scroll reveals, menus, counters and FAQ toggles. Timing, easing, menu closing and video frame positions can differ. Reduced-motion mode suppresses the parallax and counter animation. The initial page copy remains visible without hydration. Allow scripting for controls and counters.
- **Responsive corrections.** The original header’s quote action ran off screen at intermediate widths. The reconstruction first folds the phone label and then shows the existing mobile menu when needed. Product cards allow long price ranges to break before the unit suffix. Very narrow comparison links may wrap. The mobile menu scrolls on short screens. Scroll margins account for the fixed header when focusing fields and anchors.
- **Privacy and submissions.** Quote validation uses the original field rules and localized errors. Valid synthetic input displays a local simulation message. There is no delivery, user database, customer history, tracking or vendor account behind the preview. Links to other sites, phone numbers or mail apps remain optional user actions. The preview sends a `noindex, nofollow` response header.
- **Serving.** Use the supplied server to reproduce slash redirects, query selection, content types, byte ranges and error statuses. Domain, WWW and HTTP-to-HTTPS redirects belong to the future deployment. A generic file server may change these behaviors. Reconcile indexing, canonical and language issues before relaunch.

## Check a clean build

`check.py` checks the unedited export against original records. It compares the page set, text after removing tags and whitespace, head metadata, structured data, HTML controls, image tags, the separate FAQ inventory, asset hashes, link destinations, language pairs, fragment targets and blocked runtime dependencies. It does not certify private systems or the absence of unknown historic pages.

To test editability, run `python3 recovery/test_edit.py` from the repository root. This creates a temporary project, compares every export against the saved SHA-256 manifest, then changes the French Toronto body, English footer and French calculator in that temporary copy. It checks that precisely the intended outputs contain the change. The original sources remain untouched. Allow about 450 MB of temporary disk space.

With the local preview running, the following command verifies the HTTP status for each captured page, query, missing route and same-host redirect, and compares asset and range responses.

```sh
python3 tools/test_routes.py http://127.0.0.1:8796
```

The browser checks additionally require the [optional audit environment](../tools/requirements-audit.txt) and installed Google Chrome. These tools block nonlocal requests during testing. `interactions.py` only permits a numeric loopback hostname and synthetic data. `compare_ui.py` runs the archived and reconstructed applications under request interception, entirely from local files.

```sh
python3 tools/browser.py http://127.0.0.1:8796 my-site/dist browser-run.json
python3 tools/interactions.py http://127.0.0.1:8796
python3 tools/compare_ui.py my-site/dist
```

See the [verification report](../docs/VERIFICATION.md) for the actual recovery drill and the [relaunch guide](FORMS.md) for the service work still needed.
