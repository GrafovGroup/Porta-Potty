# Serving the rebuilt site

The [live site](https://porta-potty.ca/) uses the static export and a generated .htaccess on LiteSpeed. See the [launch record](../checks/launch.md) and [public URL contract](../URLS.md). Keep a copy of the current public directory and server settings outside the document root before replacing files. The repository includes a separate configuration for Nginx.

## Apache or LiteSpeed release

From website/ on the rebuild branch, use a fresh directory for the build. The default build directory is dist. If you already have a saved export, use a clean checkout for a fresh build. The hash comparison below applies to the approved release before subsequent content edits.

```sh
python3 project.py build
(cd dist && shasum -a 256 -c ../checks/export.sha256)
python3 deploy/apache.py dist ../release-config
python3 tests/public_site.py --offline
python3 tests/apache_routes.py dist
```

The offline fixture check reads the local export. The Apache integration test uses a disposable loopback HTTP and HTTPS server with a temporary certificate. It needs the preservation files in the parent repository, OpenSSL and Apache 2.4. Defaults target macOS. See `python3 tests/apache_routes.py --help` for paths to httpd, modules and MIME types.

1. Review the generated file, including host forwarding, validation exceptions, error pages, asset redirects, cache policy and Formspree endpoint. Rebuild the rules after any URL, photo or asset changes.
2. Publish the **contents** of dist/ plus ../release-config/.htaccess directly at the dedicated site root. Include hidden files when transferring. Preserve host-managed directives, challenge files and other required hosting files. Keep ZIPs and secrets outside public folders. The redirect map is build input and its direct URL returns 404.
3. Confirm that both public web names have a trusted certificate. To test a new host before DNS changes, run `python3 tests/public_site.py --resolve 192.0.2.1` with the actual server address substituted. The test uses curl with TLS verification and never submits a form.
4. After publication run `python3 tests/public_site.py --live`. Add `--out ../report.json` to record a private report outside the website. Check both languages in a browser, including the quote handoff. Review certificate renewal status, DNS propagation, search indexing and lead delivery separately.
5. For rollback, restore the previous matching files and rules together. When moving between hosts, retain the former host until traffic has stabilized and confirm its HTTPS service before restoring any saved web record. Leave mail and nameservers alone.

## Optional Nginx release

From the website folder, use two new sibling directories outside the web root. Start with a clean build. Recreate the server rules whenever a route, photo, responsive size or asset path changes.

```sh
python3 project.py build ../release-web
python3 deploy/nginx.py ../release-web ../release-config
```

Copy the contents of release-web to the site's public directory. Copy maps.conf and routes.conf into the host's Nginx configuration area, outside the public directory. Review the host's existing configuration and keep a rollback copy. The sample below assumes the host handles valid TLS certificates for both names. It shows include placement within the existing configuration. Use the real absolute installation paths and retain any required certificate renewal handling.

```nginx
# Within http {}, with the standard mime.types loaded
include /etc/nginx/porta-potty/maps.conf;

server {
    listen 80;
    server_name porta-potty.ca www.porta-potty.ca;
    return 301 https://porta-potty.ca$request_uri;
}

server {
    listen 443 ssl;
    server_name www.porta-potty.ca;
    # Use the host's TLS configuration here.
    return 301 https://porta-potty.ca$request_uri;
}

server {
    listen 443 ssl;
    server_name porta-potty.ca;
    # Use the host's TLS configuration here.
    root /srv/porta-potty/release-web;
    include /etc/nginx/porta-potty/routes.conf;
}
```

The two generated includes handle all page paths, image and asset migrations, 301/308 query preservation, French calculator selection, localized 404s and content types. A directory-only upload may add a trailing slash, ignore query variants or drop the redirects. On another platform, reproduce the [route contract](../URLS.md) and test it there. Keep the photo URL and width in the cache key for legacy optimizer requests and include the language in the widget cache key.

## Validate before rollout

* Test the host configuration with `nginx -t`. The optional [offline Nginx test](../tests/nginx_routes.py) loads the generated rules under a temporary loopback-only HTTP server. It needs a local nginx executable, a standard mime.types file and the original preservation repository. It does not exercise certificates, apex/www DNS, production traffic or a CDN.
* Check the canonical public origin, HTTPS redirects, video range support, working anchors, 404 status codes, both calculator languages and the sitemap. Avoid redirects to irrelevant homepages. Keep the old working URLs and indexing instructions. See [Google’s site migration guidance](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes).
* Use restricted staging with an additional `X-Robots-Tag: noindex, nofollow` header and `Content-Security-Policy: connect-src 'none'; form-action 'none'`. Exclude those preview-only headers from the production virtual host. Keep the per-page meta directives, including the normal noindex pages.
* Confirm the [Formspree workflow](../FORM.md), data-handling notices, retention, sender replies and live delivery before accepting leads. The form CSP permits only the provided endpoint. Check for any additional host CSP and provider redirect or challenge requirements. Keep the existing domain, email and phone active. Preserve a rollback deployment.
* After cutover, verify the sitemap and inspect important English and French pages in Search Console. Watch indexing, error counts, clicks and inquiries. Avoid further URL changes until the migration is stable.

Never deploy the preview server, the raw capture, test files, configuration directory or private recovery material.
