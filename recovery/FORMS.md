# Controls, quotes and service dependencies

**Do not use the recovery project to collect real customer details.** It validates synthetic input locally. It has no lead storage, outbound requests, server keys or inbox configuration. The browser contracts below come from the captured public markup and client bundles. No form was submitted to production, and no restricted endpoint was queried.

## Quote request

Both [English](../site/contact/index.html) and [French](../site/fr/contact/index.html) pages use the same [client implementation](../site/_next/static/chunks/0ij1~ltlt~vuk.js). The form has `novalidate`. JavaScript calls `preventDefault` and reads `FormData`. Submit-time validation uses trimmed strings and focuses the first failed required field in the order below. An error attaches `aria-invalid`, `aria-describedby` and a localized `role="alert"` paragraph. Input clears that field’s error.

| Form control | Required | Observed browser contract |
| --- | --- | --- |
| `name` | Yes | Plain text, nonempty after trimming. HTML ID `contact-name`. The other labeled IDs follow the same convention. |
| `phone` | Yes | Telephone input with numeric telephone keyboard and autocomplete. Remove all except digits and plus signs. Strip plus signs to count digits. If the cleaned value starts with `+`, accept 8–15 digits. Otherwise accept ten digits with a new `+1` prefix or eleven starting with 1 with a new `+` prefix. |
| `email` | Yes | The original tests `/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/`. Missing and malformed addresses get different messages. |
| `city` | Yes | Free-form nonempty location. No lookup or geography validation. |
| `message` | Yes | Four-row textarea, at least ten trimmed JavaScript string units. |
| `quantity` | No | Number field with `min="1"`. No explicit range check in this client submit handler. It transmits text and allows an empty string. |
| `website` | No | Offscreen honeypot with `tabindex="-1"`, autofill disabled and hidden from accessibility APIs. Keep blank. Server handling is unknown. |

The original uses a same-origin `POST /api/quote` with `Content-Type: application/json`. The browser sends the original strings, except for the normalized phone. It takes `page` from `location.pathname` and `locale` from the current language. An illustrative payload uses synthetic values.

```json
{
  "name": "Archive Example",
  "phone": "+14165550100",
  "email": "example@example.invalid",
  "city": "Example, ON",
  "quantity": "4",
  "message": "Synthetic preview test",
  "website": "",
  "page": "/contact",
  "locale": "en",
  "attribution": {
    "referrer": null,
    "landing_page": "/contact",
    "utm": null
  }
}
```

The attribution helper reads `lh_attr` in local storage. It stores an external referrer or null, landing pathname plus query and campaign values or null. The first two strings are capped at 2,000 characters each. Supported campaign names are `utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content`, `gclid`, `msclkid`, `fbclid` and `ref`. Each campaign value is capped at 500 characters. Initial direct attribution may be replaced on a later campaign or referral. The recovery UI neither captures attribution nor sends a payload.

### Submission states

The original displays a localized sending state. Any HTTP 2xx response counts as accepted without parsing a response body. The browser replaces the form with a thank-you message promising a reply within two business hours. Network failure or non-2xx shows a localized dismissible error. These branches were read from code. They give no evidence that an email reached a recipient, a lead was saved or that server-side validation matches the client.

The offline version keeps the fields visible and reports successful **local validation only**. The preview server rejects POSTs, the template blocks network connections and form actions, and the controls do not write analytics or user data to web storage. Browser-native autofill and history settings remain under the user’s control. Telephone and email links can still open external apps.

### Work needed before delivery can resume

1. Recover the operator’s approved recipients, access controls, existing inquiries, consent records, retention rules, vendor agreements and any CRM integration. The public contact address does not establish the lead destination.
2. Implement and test a bilingual service with independent field validation, request size limits, abuse controls, safe mail formatting, duplicate handling, failure monitoring and delivery retries. Keep credentials and customer data outside source control and browser bundles.
3. Confirm mail sender authentication and routing with the operator. Test delivery to an approved sandbox and verify receipt, reply handling and failure alerts. Confirm the promised response time can be met.
4. Connect the reviewed client only in a deployment-specific build. Review the simulation message, fetch policy, browser security headers, consent handling and tracking integrations at that time.

## Cost calculator

The [original calculator](../site/_next/static/chunks/0ema4xryw6.x0.js) runs entirely in the browser. The reconstruction uses one pricing function in [interface.js](interface.js) and separate English and French form templates. The standalone page, homepage widgets, landing-page widgets, `/embed/calculator` and both language query choices all use this logic. A calculator has no server submission. Its quote action opens the language-specific contact page and does not pass the selections.

| Unit key | One-day CAD | Monthly CAD |
| --- | ---: | ---: |
| `standard` | 75–175 | 125–200 |
| `deluxe` | 150–275 | 250–450 |
| `accessible` | 125–250 | 200–350 |
| `heated` | 200–325 | 300–500 |
| `trailer` | 800–2,500 | 1,500–3,000 |
| `handwash` | 60–150 | 75–200 |

The default is one standard unit for a month. The slider runs from 1 to 50 even though the last tick says 50+. The six options are the calculator’s actual set. Site-wide product offerings and textual price claims can differ.

1. Use the daily or monthly range as selected. Weekend multiplies the daily low by 1.4 and high by 1.6. Week uses 1.7 and 2. The three-plus-month option uses the monthly low × 0.85 × 3 and high × 0.90 × 3.
2. Multiply by the unit count. For at least five units, apply factors of 0.85 and 0.90. For at least twenty, apply a further 0.92 to both bounds.
3. Rush adds CAD 50–100 per unit and remote delivery adds CAD 50–200 per unit. Both may apply. Round each final bound with `Math.round`. Format using `en-CA` or `fr-CA` and the original dollar-sign placement.

## Other observed behavior

The fixed header changes colour after 20 pixels of scrolling. The two desktop dropdowns respond to pointer entry, their buttons, blur and Escape. On a small screen, the menu slides open with top-level links, a language switch, phone link and quote link. Escape collapses it and restores focus. Scrolling beyond 600 pixels reveals call and quote actions at the bottom on phones. FAQ buttons open and close independently. The home pages play a muted looping video and animate four counters. No separate site-search interface, interactive list filters, cart, checkout or account flow was found among the captured public pages. The archive search tool is a recovery aid.

## Measurement and external services

The [shared browser bundle](../site/_next/static/chunks/0z4fkao-f_kcw.js) records the following contracts. Confirm the current ownership and data handling of all external services before enabling any replacement. Public script references do not preserve a vendor account, historical reports, consent decisions or server-side event processing.

| Service or identifier | Observable client behavior |
| --- | --- |
| `/api/track` | A same-origin JSON POST on a route change containing path, referrer, user agent, locale and sometimes a city inferred from URL segments. Failures are ignored. The path heuristic can identify a non-city segment as a city. |
| `https://app.wtf.ca/hm.js?p=portapotty` and `https://app.wtf.ca/xp.js` | External scripts referenced by the HTML. The latter is marked `data-site="porta-potty"`. Neither is loaded by the reconstruction. |
| Conversion collector | Public code uses the `NEXT_PUBLIC_CONV_HUB_URL` setting with `https://uhnwi.ai` as its fallback and appends `/api/conv`. The site ID is `porta-potty`. Payloads contain `site` and an `events` array. The browser uses a CORS POST with JSON encoded as UTF-8 plain text, credentials omitted, or a beacon on page exit. A timer flushes every five seconds or at 40 events, with further flushes on page hide or hidden visibility. |
| Event data | Event, session and visitor IDs, timestamp, site, event name, path, page type, viewport category, locale, referring host, campaign values, test marker and filtered properties. Handlers cover impressions, contact and CTA clicks, qualified sessions, media, 25/50/75/90% scroll depth, navigation and quote stages. Form events include view, start, submit attempt, field error and server acceptance. |
| Client state | Conversion code checks `conv_optout`, `conv_consent`, privacy signals and automation heuristics. It uses `conv_sid`, `conv_utm` and `conv_qa` in session storage and `xp_vid` as a visitor cookie or local storage value. These checks apply to this conversion client. Do not assume the separate trackers use the same controls. |

The [external link inventory](../docs/external-links.csv) lists navigational destinations separately. Reassess business details, privacy disclosures and approval for any data flow before relaunch.
