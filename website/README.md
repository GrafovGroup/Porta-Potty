# Editing Porta-Potty.ca

The [rebuild branch](https://github.com/GrafovGroup/Porta-Potty/tree/codex/rebuild/website) serves **48 cities across 10 provinces**, with an English and French page for each city. The [main branch](https://github.com/GrafovGroup/Porta-Potty/tree/main) preserves the original website. Run the commands below from the `website` folder on `codex/rebuild`.

This folder contains a standalone bilingual website. Keep a separate untouched backup. You can move this folder to another computer and edit it without the archive, Node, React, a database or a network connection. Use Python 3.9 or later and a modern web browser. This rebuild keeps the original URL structure and bilingual content. The display number **(855) - 54 - POTTY (76889)** dials +1 855 547 6889. Its two contact pages use [Formspree](FORM.md) on the HTTPS production domain. The local preview blocks real submissions. The enabled notification workflow targets the verified address info@porta-potty.ca. Both [post-launch test notifications](checks/launch.md) arrived in the inbox. Tracking is off.

## Maple Door

**Logo 01 is approved.** [Full colour](brand/options/01-maple-door/ink.svg) · [Reversed](brand/options/01-maple-door/reverse.svg) · [Square icon](brand/options/01-maple-door/icon.svg) · [Desktop and mobile previews](checks/screens/index.html)

The shared header uses reversed artwork on green and switches to the colour mark after scrolling. The footer, browser tabs, home screen icons and web manifest use this same design. The build selects `01-maple-door` in [selection.txt](brand/selection.txt). All lettering is outlined. Only selected artwork ships in the static export. The [five-concept review](brand/index.html) and [artwork guide](brand/README.md) are retained for reference.

## Try a rental request

1. In the running preview, open the [homepage](http://127.0.0.1:8797/) or [French homepage](http://127.0.0.1:8797/fr). Search by city, province or province code. Try typing Montréal with or without the accent. Choose a result by keyboard or touch.
2. Each city has nine service links. Open a local product and follow its quote link. The city and service transfer into the form. Edit or remove the details, or change languages. Personal contact fields stay on the form.
3. Use the [cost calculator](http://127.0.0.1:8797/free-cost-calculator), adjust a rental and request a quote to review the selected unit, quantity, duration and extras. Use the [catalogue](http://127.0.0.1:8797/products) to filter by rental use or service.
4. The homepage starts with the fleet photo. The play button starts the original muted video. Pause returns to the photograph. Search and video controls require JavaScript. Original links and the service directories remain in HTML.

## Preview a change

In a terminal in this folder, run the following command.

```sh
python3 project.py preview
```

Visit [English](http://127.0.0.1:8797/), [French](http://127.0.0.1:8797/fr), [a local rental page](http://127.0.0.1:8797/locations/toronto/standard-portable-toilet-rental), [the calculator](http://127.0.0.1:8797/free-cost-calculator) or [the French calculator embed](http://127.0.0.1:8797/embed/calculator?lang=fr). Use Ctrl+C to stop. Restart after edits. The temporary build leaves previous exports intact.

For a permanent export, choose an unused directory. The following example creates `export-01` and serves that version. You can append `--port 8888` to the serve or preview command if port 8797 is busy.

```sh
python3 project.py build export-01
python3 project.py serve export-01
```

If the recovery folder includes `dist`, use `python3 project.py serve` to inspect that saved export. Use HTTP for previews because internal paths start at the server root. Keep edits in the sources. The next build reads the `pages`, `templates`, `public` and `brand` sources.

## Make edits

| Goal | Files and procedure |
| --- | --- |
| Change words on a page | Open `pages/body.html` for the homepage or `pages/<route>/body.html`. For example, edit `pages/fr/toronto/body.html` to change the French Toronto copy. Use UTF-8. Escape special characters in HTML. |
| Change the search snippet | Edit that page’s `head.html`. Check the title, description, canonical, language alternates, social tags and robots directives. Find any associated `application/ld+json` blocks in its body or head and update the equivalent facts there. |
| Adjust a menu, footer or calculator | Edit `templates/en-navigation.html`, `templates/fr-navigation.html` or the equivalent footer and calculator templates. These are shared. Header links supply the mobile menu. Keep their order and the surrounding structure unless you update `public/interface.js` too. |
| Change the global shell | Edit `templates/layout.html`. It inserts `{{language}}`, `{{head}}` and `{{body}}`. Keep the preview security restrictions in place. |
| Link translations | Edit `values.switch` in both pages’ `page.json` files. The `components` map selects which template to insert for each placeholder. Calculator pages use a unique `control_id` for labels and controls. |
| Edit a collapsed answer | Change the question text and the following `.faq-answer` paragraph in the same `body.html`. Keep the answer ID unique and update matching FAQ schema. |
| Change a rate or counter | Edit calculator rates in `public/interface.js` and each counter’s `data-total` and visible value on both homepages. Update affected page copy, initial calculator labels and values, schema and `public/llms.txt`. The calculator implements six unit options. The broader site advertises nine services. |
| Replace an image or video | Edit `public/images`, `public/videos` and relevant sizes in `public/resized/<width>/images`. Update matching `src`, `srcset`, preload, poster, social metadata and schema references. Responsive sizes are stored files. The builder does not re-encode images. |
| Edit the phone label | Set `PHONE_DISPLAY` in `project.py` and rebuild. Use `{{phone_display}}` in new templates and page bodies. The builder also converts the original label in imported page text. Keep dial links and structured telephone fields in numeric format. |
| Adjust style | Original compiled CSS and local Inter fonts live in `public/static`. Use `public/maple.css` for brand colours, homepage and shared layouts, `public/navigation.css` for menus and `public/quote-journey.css` for the rental selection. Base adjustments live in `public/interface.css`. There is no utility-class compiler. New class names need matching rules. |
| Change service areas | Update city names, province codes and existing slugs in `public/service-areas.js`, both directories in each language, the two city pages and their service links. The finder and quote form share this list. If the total changes, update both homepage counters, translated copy, titles, descriptions, social tags, structured data, `public/llms.txt` and `public/manifest.webmanifest`. Run the [URL tests](URLS.md) before publishing. |
| Adjust filters | Edit `data-unit-types` on cards in both catalogue pages. Match each button’s `data-type` to a token. Directory search and unit filtering live in `public/maple.js`. |
| Update the quote flow | Edit both contact pages, `public/quote-journey.js` for the prefilled selection, and `public/interface.js` for validation and Formspree. Run both [offline checks](FORM.md). |
| Add a page | Copy only `page.json`, `body.html` and `head.html` into a new path inside `pages`. Update the copy, links, alternate language mapping, schema, canonical and navigation. The path relative to `pages` becomes the page URL. Update `public/sitemap.xml` manually when appropriate. |

The 1,080 page directories represent discovered public paths. One additional source at `pages/_variants/embed-fr` builds `embed/calculator-fr.html`. The preview maps `/embed/calculator?lang=fr` to that file. The bare embed path and `?lang=en` share the English page. `public/404.html` and `public/fr/404.html` are the localized error screens.

## Production handoff

* The [URL report](URLS.md) explains new permanent redirects, retained aliases, original search directives and the English-only calculator guide. No public ranking or traffic outcome is guaranteed.
* Use [the routing guide](deploy/README.md) when deploying the export. Folder-only static hosting defaults can break the original URLs and French widget. Do not serve the repository, this source directory, the preview process or any private backups.
* The [form guide](FORM.md) covers delivery settings, domain restrictions, local testing and privacy. Check the consent and privacy wording against actual processing.
* Review pricing, trailer schema and bilingual provider responsibilities when maintaining the site. The city total has been confirmed against the 48 unique locations in the service areas list.

The separate [preservation snapshot](https://github.com/GrafovGroup/Porta-Potty/commit/3ac6d4230ce65ddc3e8a73cc83df7b22293c2ab8) is the reference for the automated URL comparison. From the full repository you can run `python3 website/tests/urls.py`. The site builder itself has no dependency on the archive. See [verification results](checks/README.md).
