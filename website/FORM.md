# Quote delivery

The [English form](pages/contact/body.html) and [French form](pages/fr/contact/body.html) submit to `https://formspree.io/f/xnpvbend`. **The notification inbox is info@porta-potty.ca.** During the December 23, 2026 launch, Formspree delivered a verification email to this address. The verified address was saved as the sole recipient. The enabled form and email action were checked again after saving. The verification email confirms mailbox access. After launch, one authorized test from each live form arrived in the inbox with its localized subject, correct reply address and matching details. Automated local tests continue to intercept requests.

## Ongoing checks

1. In the authorized Formspree account, check that `xnpvbend` belongs to this site and sends notifications to the verified address `info@porta-potty.ca`. Check any [delivery rules](https://help.formspree.io/articles/advanced-features/form-rules) for overrides. Confirm domain restrictions, spam controls, limits and any challenge requirements.
2. Review the site’s privacy notices against the data Formspree processes and the actual storage, retention and recipient arrangements. Keep the notification recipient and other service settings under account control.
3. Once live testing is authorized, send one clearly marked test per language. Confirm the entries appear in Formspree and the inbox receives both. Check subject, accents, telephone, location, message and reply address. A browser success message confirms a service response only.
4. Keep the public phone and email alternatives working. Monitor for spam-filtered messages, service limits and delivery failures.

## Behavior

The site uses a standard HTML POST and a [small JavaScript handler](public/interface.js). The site already ships plain HTML and JavaScript, so the [AJAX behavior](https://help.formspree.io/articles/building-your-form/submit-forms-with-javascript-ajax/) needs no remote script, React package or build dependency. The handler sends `FormData` with `Accept: application/json`. The browser supplies the multipart boundary. The handler omits cookies, limits the referrer to the origin and rejects redirects. No client-side storage, tracking parameters, API key or server credentials are used.

| Field | Handling |
| --- | --- |
| `name`, `city` | Required. Whitespace is trimmed before AJAX submission. |
| `phone` | Required. Ten-digit Canadian or US numbers gain `+1`. Eleven digits starting with 1 gain `+`. International numbers start with `+` and contain 8–15 digits. Common formatting characters are removed. |
| `email` | Required visitor email. Formspree uses this field for [Reply-To](https://help.formspree.io/articles/building-your-form/email-reply-to-address). |
| `quantity` | Optional whole number, at least one if entered. |
| `unit`, `duration` | With a rental selection, the visible localized unit or service and period. Blank if undecided. |
| `same_day`, `remote_location` | Sent as localized descriptions only when checked. |
| `message` | At least ten characters after trimming. |
| `subject` | Fixed bilingual [notification subject](https://help.formspree.io/articles/building-your-form/special-fields), selected by the page language. |
| `locale`, `page`, `source` | `en` or `fr`, the original route, and its public URL without query parameters. |
| `_gotcha` | Hidden [honeypot](https://help.formspree.io/articles/building-your-form/honeypot-spam-filtering). Must be blank. |

While a request is pending, the form prevents repeat submissions, locks the inputs and announces the sending state. A successful JSON response or an HTTP 204 clears the form and focuses the confirmation. Failures preserve the visitor’s entries. Field errors move focus to the first affected input. Other errors focus an alert. A 20-second timeout or lost connection can leave delivery uncertain. The handler never retries automatically.

With JavaScript unavailable, the browser’s standard validation and multipart POST are used. In this fallback the browser sends the phone number as typed and Formspree handles the response page. Any provider-hosted redirect or challenge should be checked on the intended deployment.

## Moving a rental selection to the form

The [handoff script](public/quote-journey.js) works with the existing contact links. The calculator’s quote button carries its current unit, rental period, count and delivery options. Once a visitor changes the calculator, the other contact links on that page also carry those settings. On a fresh visit to the home page the general quote links open a blank form.

Product and city pages suggest the relevant equipment and delivery area. A local product page suggests both. The city names and province codes come from the [shared location list](public/service-areas.js). Certain service pages also suggest a matching product, same-day delivery, or a daily or monthly period. Visitors can edit the suggestions and uncheck either option. **Remove** or **Retirer** restores the original form, preserving any city or quantity the visitor entered manually. The service receives the current visible choices with the request. A calculator estimate is never treated as a binding price.

The actual link paths and canonical URLs stay `/contact` and `/fr/contact`. During navigation a short fragment carries only public catalogue tokens. The receiving page discards that fragment from the address bar immediately. Unknown or duplicate keys, unknown values and oversized fragments are rejected. The permitted choices are nine products or services, five periods, calculator quantities from 1 to 50, the 48 city slugs and two yes/no flags. This limit on transferred calculator quantities does not restrict manual quote quantities.

No contact details or visitor-entered text are copied to URLs, cookies or browser storage. The language switch carries fixed choices and unchanged suggested city or quantity only. It opens a new form, so enter contact details in the desired language. Reloading the clean URL or opening an unmodified link without JavaScript does not restore the selection. The regular form remains usable.

## Deployment and preview boundaries

The JavaScript enables delivery only on `https://porta-potty.ca` and `https://www.porta-potty.ca`. Every other origin gets a local validation message. The [builder](project.py) allows the specific Formspree path in `connect-src` and `form-action` on the two contact pages only. Other pages deny both. Check that any additional production security headers permit this endpoint where needed.

Use `python3 project.py preview` from this folder for local testing. This server also blocks network connections and form actions via an HTTP response header, including when JavaScript is off. Deploy only the static export to the intended production host. A generic server that omits the preview header can allow a native POST when JavaScript is disabled. Protect staging copies with an equivalent blocking header. Do not use real customer data for previews.

## Repeat the offline checks

Run these commands in this folder. Choose an unused output directory. The build uses standard Python. The browser test requires Playwright for Python and Google Chrome.

```sh
python3 project.py build test-export
python3 tests/quote.py test-export
python3 tests/quote_journey.py test-export
```

The test starts and stops its own loopback server on port 8942. Use `--port 8943` if needed. Chrome blocks external DNS and routes external traffic to a closed proxy. The test serves production-domain pages directly from disk, intercepts the Formspree POSTs in memory, and only permits real GETs to its own loopback server.

It checks all exported HTML policies, both languages, desktop and mobile layouts, local preview safeguards with and without JavaScript, native fallback, field validation, spam rejection, language and source metadata, normalized phones, outgoing fields, duplicate submission, focus, success, server errors, malformed responses, network failure and timeout. It cannot test real spam screening, dashboard routing, account authorization or inbox delivery.

The second test runs entirely against intercepted files and responses. It checks the catalogue path mappings, calculator buttons, language and menu links, invalid fragments, editing, removal, field errors, retry and the exact rental details in mock requests. Add `--screenshots test-shots` to save the bilingual summary at 320, 390 and 1440 pixels.
