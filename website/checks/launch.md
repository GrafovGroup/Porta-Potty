# Porta-Potty.ca launch · December 23, 2026

The [English](https://porta-potty.ca/) and [French](https://porta-potty.ca/fr) sites are live. The deployed [Maple Door release](https://github.com/GrafovGroup/Porta-Potty/commit/5650315f10879752ca368e62ac950e7e18301fc6) serves 48 cities in 10 provinces. Publication used the 2,504 [approved launch files](https://github.com/GrafovGroup/Porta-Potty/blob/5650315f10879752ca368e62ac950e7e18301fc6/website/checks/export.sha256) plus the [generated Apache rules](../deploy/apache.py). The SHA-256 of the deployed rules is `e451e554204aece198ead60605f68ff22a2be50d101d6104d9afb92078a06e7c`. The preservation branch and previous hosting were left intact.

## Verification

| Check | Observed result |
| --- | --- |
| Public HTML | 1,080 of 1,080 page routes returned 200 over trusted HTTPS, with HTML bodies matching the approved SHA-256 inventory. The read-only pass ran from 17:55 to 17:58 UTC. All 534 English and 546 French paths were included. |
| Web and mail DNS | Both authoritative servers and three public resolvers returned the new web address at the final check. The www alias, nameservers and mail records were unchanged. A previously cached 49-city page was seen during propagation. A fresh Chrome session showed 48 in both languages. |
| [Hosting checks](../tests/public_site.py) | All 48 checks passed once at the new server before switching and twice through normal public DNS after switching. Each pass checked 34 exact responses and 14 redirects. Both web names passed certificate validation. |
| Search and assets | Checks included the 201-entry sitemap, robots.txt, llms.txt, metadata, canonical paths, legacy photo and CSS redirects, local fonts, images, a video, the language-specific calculator and localized 404 responses. A separate live video range GET returned 206 and matched the requested bytes. |
| Live Chrome | At 1,710 and 390 CSS pixels, checked navigation, language switching and local service selection. The Toronto standard unit and city appeared in both quote forms. A French search for Montreal found Montréal. No console errors were recorded during the journey. |
| Forms | Both pages use the approved Formspree endpoint. The verification email arrived at info@porta-potty.ca. The verified address was saved as the only notification recipient and the enabled action was checked after reload. Offline browser tests intercepted 56 requests. No real quote was submitted. |
| [Local Apache tests](../tests/apache_routes.py) | 6,749 route checks passed, covering 2,486 expected 200 responses, 3,021 permanent 301 redirects, 1,080 permanent 308 redirects and 162 expected 404 responses. Additional checks covered origin forwarding, headers and media ranges. |

## Post-launch checks

On December 23, one authorized test quote in each language arrived in the inbox at info@porta-potty.ca. Each email had the correct subject, contact details, quantity, message and reply address. The French accents were preserved.

A subsequent update changed the display to **(855) - 54 - POTTY (76889)**. Both sites use the same dial target. See the [current checks](README.md) and [current export](export.sha256).

## Follow-up

* See [the deployment guide](../deploy/README.md) to regenerate the configuration. Check renewal for both public web names ahead of the installed certificate's March 23, 2027 expiry. A future automatic renewal has not been observed.
* The [notification configuration and bilingual delivery](../FORM.md) are verified. Check provider disclosure, retention and tracking statements in both privacy notices.
* Keep the former hosting available for rollback while monitoring traffic, indexing, crawl errors and inquiries. The checks establish URL and content continuity. Search ranking changes are unknown.
