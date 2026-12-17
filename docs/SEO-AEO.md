# Porta-Potty.ca search, answers and migration

**Retain all 1,080 working paths and both calculator query variants.** The [sitemap](../site/sitemap.xml) lists only 199 paths. An ordinary visitor following links from either homepage can reach 776. Relying on either source alone would lose published content.

The [page inventory](pages.csv), [link graph](internal-links.csv), [language relationships](language-pairs.csv) and [migration worksheet](migration.csv) describe the public site observed on December 16, 2026 in Toronto. Candidate destinations are proposals for review. No production redirects were changed. Rankings, backlinks, query traffic, paid campaigns, answer-engine citations and historical URLs cannot be measured from this capture.

## Architecture and targeting

| Page family | English | French | In sitemap | Unreachable from either home by HTML links |
| --- | ---: | ---: | ---: | ---: |
| Home, contact, FAQ, company and legal pages | 6 | 6 | 12 | 0 |
| Directories | 5 | 5 | 8 | 0 |
| National units and services | 9 | 9 | 18 | 0 |
| Industry pages | 8 | 8 | 16 | 0 |
| Secondary product and industry spellings | 0 | 14 | 0 | 14 |
| Commercial landing pages | 18 | 18 | 36 | 0 |
| Buying and company comparison guides | 2 | 2 | 4 | 0 |
| Articles | 4 | 4 | 8 | 0 |
| City overviews | 48 | 48 | 96 | 0 |
| City and product combinations | 432 | 432 | 0 | 288 |
| Calculator guide and embedded widget | 2 | 0 | 1 | 2 |
| **All primary paths** | **534** | **546** | **199** | **304** |

The [client routing tables](../archive/content/client.json) identify 12 general, nine product, eight industry, 18 keyword and four article slug pairs. Both homepages, 48 matching city paths and 432 city–product combinations complete the 532 primary pairs. The site also serves 14 secondary French paths and two calculator paths without direct French path equivalents. The [query export](query-content.csv) covers the English and French widget requests separately.

**The original keyword strategy is partly recoverable.** The client supplied bilingual names, titles, descriptions, complete Markdown copy, an intent field and a numeric volume for 18 topic pairs. All 18 specify commercial intent. The English and French pages for each pair carried identical bilingual data. Volumes belong to the pair. They have no source, geography, time period or unit disclosed in these fields. Avoid treating them as current measurements or adding the two language rows together.

| Target in the supplied data | Volume as supplied | Primary paths |
| --- | ---: | --- |
| Porta Potty Rental Near Me | 1,300 | `/porta-potty-rental-near-me` and `/fr/location-toilette-portative-pres-de-moi` |
| Chemical Toilet Rental in Quebec | 720 | `/chemical-toilet-rental-quebec` and `/fr/location-toilette-chimique` |
| Portable Toilet Rental Cost | 590 | `/portable-toilet-rental-cost` and `/fr/cout-location-toilette-portative` |
| Chemical Toilet Rental Prices in Quebec | 590 | `/chemical-toilet-rental-prices-quebec` and `/fr/prix-location-toilette-chimique` |
| Luxury Restroom Trailer Rental | 480 | `/luxury-restroom-trailer-rental` and `/fr/location-remorque-toilettes-luxe` |
| Restroom Trailer Rental | 480 | `/restroom-trailer-rental` and `/fr/location-remorque-sanitaire` |

See the [36 localized keyword entries](keywords.csv) for the complete list, including nine pairs explicitly tied to a related product. More broadly, the following intent groups are inferred from headings, content and calls to action.

- **Rental and purchase.** Product detail pages cover standard, deluxe, accessible, heated, event and construction units, luxury trailers, hand-wash stations and septic service. Keep ownership guidance and the [ranked provider list](companies.csv) distinct from quote offers. A buyer seeking a unit for purchase has different needs from someone booking a short-term rental.
- **Local service.** City pages target place names, local context and nearby delivery. Each city has nine dedicated product paths per language. The [city–product export](city-products.csv) connects them with the national product, features, cost answer and indexing directive. The [industry export](industries.csv) includes six use cases per sector. Each primary English industry page recommends nine units, while its French counterpart recommends three.
- **Decision support.** Four bilingual [articles](articles.csv) cover event sizing, construction requirements, winter equipment and accessibility. The calculator guide explains embedding. Local prices, calculator assumptions, tables, service claims and answers overlap across templates. Preserve their sources until the business approves a unified version.

## Reachability and existing broken links

The walk begins at `/` and `/fr`. It follows original HTML anchors, including shared navigation, resolves relative addresses and checks fragment identifiers against the target's IDs and named anchors. It excludes metadata, sitemaps, legal text containing addresses, script strings and form actions from the navigation graph. A fragment does not create a separate HTTP destination. The [internal link CSV](internal-links.csv) groups identical hrefs per source and reports the number of occurrences.

The 1,080 HTML paths contain **91,056 linked anchors**. There are 85,670 internal occurrences, 5,356 phone or email links and 30 external links. Of 1,287 distinct internal HTTP destinations, 1,079 returned 200 and 208 returned 404. The [link issues](link-issues.csv) include the source path, original value and suggested replacement when available.

| Observed defect | Occurrences | Migration treatment |
| --- | ---: | --- |
| Four unit cards per French city use a translated local slug that returns 404 | 192 | Use the working local URL with the English product identifier. For example, move `/fr/emplacements/toronto/location-toilette-portative-standard` to `/fr/emplacements/toronto/location-standard-portable-toilet`. Keep the French body and surrounding navigation. |
| French keyword pages link to 15 missing paths with English slugs | 29 | Resolve through the keyword map. For example, use `/fr/cout-location-toilette-portative` for `/fr/portable-toilet-rental-cost`. |
| The guide's French switch points to `/fr/free-cost-calculator` | 1 | The reconstruction links to the calculator on `/fr#calculator`. Publish a dedicated French guide or approve a permanent fallback. The embed itself accepts `?lang=fr`. |
| Skip links target a missing `#main` | 1,014 | Supply a unique target at the main content on the affected templates. No HTTP redirect is needed. |
| City–product switches lead to the other homepage | 864 | Use the matched route in [language-pairs.csv](language-pairs.csv). These links returned 200 but lost the visitor's context. |

The 222 HTTP failures represent 208 distinct linked URLs. Of 369 captured 404 responses, the rest include route hypotheses, alternate spellings, script strings and discovery-file probes. The migration worksheet proposes a review target for 211 missing URLs, including three additional French keyword spellings tested separately. The remaining 158 have no proposed destination. Keep true misses at 404 or 410. Avoid redirecting unrelated requests to the homepage.

Two roots, 116 one-click paths, 406 two-click paths and 252 three-click paths account for the 776 reachable pages. All 304 others lack an incoming HTML anchor from any different captured path. The 64 orphaned English local pages cover event and septic service in 32 cities. The 224 orphaned French local pages cover seven products in the same number of cities. The remaining orphans are the 14 aliases and both calculator paths. The guide is in the sitemap, and its example iframe identifies the widget. Of 13 unique third-party anchor destinations, 11 returned HTTP 200 initially or after redirects. The [external checks](external-links.csv) recorded an initial connection failure for Purple Potties that [resolved on a second read](external-links-recheck.csv). Satellite Industries returned 403. Check the latter manually before launch.

## Search and social metadata

| Test | Sitemap paths, out of 199 | All paths, out of 1,080 |
| --- | ---: | ---: |
| Title, description and exactly one nonempty H1 | 199 | 1,079 |
| Canonical points to the requested apex path | 199 | 1,065 |
| Both locales reciprocally declare the exact pair and themselves | 198 | 1,064 |
| x-default present and equal to en-CA | 198 | 1,078 |
| Original header switch opens the proposed counterpart | 198 | 214 |
| HTML language and Open Graph locale agree with route | 199 | 1,079 |
| Open Graph URL present and equal to canonical | 199 | 1,079 |
| Open Graph and Twitter titles, descriptions, images, OG alt and Twitter card | 199 | 1,079 |
| Declared social image dimensions match the original file | 0 | 0 |
| Google verification meta tag present | 199 | 1,079 |

- The [inventory](pages.csv) includes 1,064 distinct titles, 1,066 distinct descriptions including the empty value, and 1,069 distinct normalized page bodies after removing shared chrome and scripts. Two pairs of English sitemap pages share titles. The luxury trailer and hand-wash station product pages each match a commercial landing page. Review whether each page answers a distinct need before considering consolidation.
- The [14 secondary French spellings](aliases.csv) return 200 and name their translated primary path as canonical. All 14 have the same title and meta attributes as the primary page. Their JSON-LD differs. Eleven have identical main text. The standard, deluxe and accessible aliases also differ in the related product list. Retain all routes initially. Review these differences before using a single-hop permanent redirect to the canonical version. Keep alternate declarations on the primary pair.
- All 1,079 supplied social cards use the same image URL for Open Graph and Twitter. Every declared size differs from the retrieved image dimensions. The 864 local product paths declare 800 × 600. The other 215 declare 1200 × 630. For example, both homepages use a 1920 × 1288 hero. Compare `og_size` and `og_intrinsic` before updating metadata or producing dedicated crops. The [media list](page-images.csv) also includes 1,971 image elements, two video elements and their two sources. All images have an alt attribute, including 1,130 empty values. Review decorative use and English alt text on French pages.
- `/embed/calculator` lacks a canonical, H1, description and social card. Both language queries retain the English title and `lang="en-CA"`, even though `?lang=fr` renders a French form and links to `/fr/contact`. Retain the query behavior and correct the displayed language metadata when preparing a production replacement.
- The public [robots file](../site/robots.txt) disallows `/admin` and `/api` for the general group. It separately allows the root for GPTBot, Claude-User, PerplexityBot and Applebot-Extended. Page metadata requests indexing and following on 215 paths, `noindex, follow` on all 864 local products, and `noindex, nofollow` on the embed and its two queries. The public sitemap includes all primary indexable pages except `/locations` and `/fr/emplacements`. Review these two directories for inclusion. Keep aliases out of the canonical sitemap. All sitemap last-modified dates are preserved in [sitemap.json](../archive/content/sitemap.json).

## Structured answers and business risks

The independent parser verified 2,945 JSON-LD blocks. There are 1,069 BreadcrumbList, 960 Service, 869 FAQPage, 27 Product, eight CollectionPage, eight dual-typed BlogPosting and Article, two ItemList, one Organization and one WebSite. The English homepage supplies the Organization and WebSite. The French homepage has no JSON-LD. Parsing verifies the saved structures. It cannot establish rich-result eligibility, factual accuracy or whether an answer engine cited the website.

| Answer comparison | Occurrences |
| --- | ---: |
| Matching question and answer after whitespace normalization | 3,491 |
| Structured answers without a matching displayed question | 7 |
| Displayed answers without matching structured questions | 8 |
| **Total structured occurrences** | **3,498** |
| **Total displayed or expandable occurrences** | **3,499** |

The [question export](questions.csv) contains 3,506 comparison rows. There are 1,189 distinct structured and 1,185 distinct displayed question–answer pairs. All 3,496 accordion answers were compared against independently retrieved component data. The three other visible answers concern one-day or evening rentals in Surrey, Windsor and the affordable rental guide. Those three and the five French homepage answers lack matching markup. The English and French company comparison guides supply four and three structured answers respectively without an identical visible question. Review those seven before republishing.

**Resolve these disagreements before accepting inquiries or publishing new answers.**

1. The [English](../archive/content/en/contact.json) and [French](../archive/content/fr/contact.json) contact pages promise that user information will never be shared. Both privacy pages explicitly describe sharing quote details with relevant providers. The [English terms](../archive/content/en/legal.json) describe direct service and responsibility for quality. The [French terms](../archive/content/fr/legal.json) describe a marketplace and a contract with an independent provider. Determine the actual arrangement and align the service description, disclosures, consent and replacement workflow in both languages. Published phone and email links do not identify the quote-delivery destination.
2. The homepage counters, [AI guide](../site/llms.txt) and comparison copy advertise 49 cities. The directories, sitemap and hydrated records contain 48 across all ten provinces. A client image list has 60 city names. It is not evidence of 60 serviced cities. Verify the intended coverage, availability and response promises.
3. The [luxury trailer](products.csv) displays CAD 800–3,000+ per event. Its structured range is 800 to **3** on both national pages and the French alias. The calculator gives 800–2,500 for one day and 1,500–3,000 for a month. The cost guide's table gives 800–3,000+ monthly and 800–2,500 for a weekend. The calculator applies separate weekend factors, producing 1,120–4,000 for one trailer before surcharges. Confirm period, inclusions and availability before using these figures in a live quote or correcting the structured data.
4. All [960 service records](services.csv) use the same CAD 125–3,000 range and six offers. Their URLs point to 48 English city pages, including the 480 French records. They match the actual page on only 48 paths. The [calculator](calculator.csv) supports six unit types, while the catalogue has nine products and services. Preserve the difference until pricing logic and localized service URLs are approved.
5. The [testimonials](reviews.csv) have five bylines, each appearing in both languages. Validate permission, attribution, review claims and the provider rankings before republication. Recheck regulatory and safety assertions in articles with qualified reviewers. The archive is a record of the site's statements.

## Cutover sequence

1. Export historical search and landing-page reports, access logs, campaign destinations and backlinks where available. Reconcile them with [migration.csv](migration.csv). This preserves known public destinations while leaving room for URLs with no discoverable reference.
2. Keep HTTPS on the apex host with the same lowercase paths. Maintain valid TLS on the www host. Preserve observed HTTP and www 301 redirects and trailing-slash 308 normalization, including original paths and query strings. Where possible, collapse the HTTP www chain into one direct hop after testing. Review all proposed 404 repairs and aliases with the business.
3. Keep the preview private. The local HTTP server emits a protective noindex header. Configure release indexing separately. Preserve the original page-level exclusions, review canonical links and alternates, and check that new hosting routes both calculator queries. Test approved embeds on a separate origin before relying on them. A preview's security restrictions may differ from the production embed requirements.
4. Validate the final language switch, internal links, image formats, social previews, robots rules, structured answers and current claims. Update the sitemap with verified canonical routes and truthful modification dates. Update the AI guide only after reconciling rates, cities and provider roles. The tested variants `/fr/llms.txt` and `/llms-full.txt` returned 404.
5. Test replacement quote delivery in an isolated environment, including bilingual confirmations and error handling. Preserve DNS and email service and retain a rollback copy. After cutover, resubmit the sitemap, monitor crawler errors, indexed canonicals, landing-page traffic and conversions by language, and investigate any new 404, redirect loops or lost referrals.
