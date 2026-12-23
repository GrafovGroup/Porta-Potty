#!/usr/bin/env python3
"""Read-only cutover checks against website/dist. Python 3.9+ and curl.

    python3 tests/public_site.py --offline
    python3 tests/public_site.py --resolve 192.0.2.1
    python3 tests/public_site.py --live --out ../check-results.json

The last two commands issue GETs. No redirects are followed. Neither a browser
nor a form client is used. Every route is fixed here, never taken from responses.
"""
import argparse
import collections
import datetime
import hashlib
from html.parser import HTMLParser
import ipaddress
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET

DIST = Path(__file__).resolve().parents[1] / 'dist'
DOMAIN = 'porta-potty.ca'
BASE = 'https://' + DOMAIN
FRENCH = '/fr/emplacements/toronto/location-standard-portable-toilet'
ENGLISH = '/locations/toronto/standard-portable-toilet-rental'
WIDGET = '/embed/calculator'
MIMES = {
    '.html': ('text/html',), '.css': ('text/css',),
    '.js': ('text/javascript', 'application/javascript', 'application/x-javascript'),
    '.txt': ('text/plain',), '.xml': ('application/xml', 'text/xml'),
    '.webmanifest': ('application/manifest+json', 'application/json'),
    '.woff2': ('font/woff2', 'application/font-woff2', 'application/x-font-woff2'),
    '.jpg': ('image/jpeg',), '.webp': ('image/webp',), '.svg': ('image/svg+xml',),
    '.mp4': ('video/mp4',), '.ico': ('image/x-icon', 'image/vnd.microsoft.icon'),
}

def cases():
    # url, status, file (or redirect destination)
    for path in ('/', '/fr', '/contact', '/fr/contact', '/products', '/fr/produits',
                 '/cities', '/fr/villes', '/toronto', '/fr/toronto', ENGLISH, FRENCH):
        yield BASE + path, 200, DIST / path[1:] / 'index.html'
    for query in ('', '?lang=fr', '?lang=en'):
        file = 'embed/calculator-fr.html' if query == '?lang=fr' else 'embed/calculator/index.html'
        yield BASE + WIDGET + query, 200, DIST / file
    for prefix in ('', '/fr'):
        yield BASE + prefix + '/missing-page-check', 404, DIST / (prefix[1:]) / '404.html'
    font = sorted(DIST.glob('static/media/*.woff2'))[0].relative_to(DIST).as_posix()
    css = sorted(DIST.glob('static/chunks/*.css'))[0].relative_to(DIST).as_posix()
    for asset in ('robots.txt', 'sitemap.xml', 'llms.txt', 'manifest.webmanifest',
                  'brand-logo.svg', 'brand-logo-reverse.svg', 'favicon.ico', 'maple.css',
                  'interface.js', 'maple.js', 'quote-journey.js', 'service-areas.js',
                  css, font, 'images/hero.jpg', 'resized/640/images/hero.webp', 'videos/hero.mp4'):
        yield BASE + '/' + asset, 200, DIST / asset
    for origin in ('http://' + DOMAIN, 'http://www.' + DOMAIN, 'https://www.' + DOMAIN):
        for suffix in ('/', '/fr/contact?lang=fr'):
            yield origin + suffix, 301, BASE + suffix
    for path, code, dest in (
        ('/fr/', 308, '/fr'), ('/contact/?lang=en', 308, '/contact?lang=en'),
        ('/fr/contact/index.html', 301, '/fr/contact'),
        ('/embed/calculator-fr.html', 301, WIDGET + '?lang=fr'),
        ('/fr/free-cost-calculator?lang=fr', 301, '/fr?lang=fr#calculator'),
        ('/fr/emplacements/toronto/location-toilette-portative-standard', 301, FRENCH),
        ('/_next/static/' + css.split('/', 1)[1], 301, '/' + css),
        ('/_next/image?url=%2Fimages%2Fhero.jpg&w=640&q=75', 301, '/resized/640/images/hero.webp')):
        yield BASE + path, code, BASE + dest

def request(url, options):
    parts = urlsplit(url)
    if (parts.scheme not in ('http', 'https') or parts.netloc not in (DOMAIN, 'www.' + DOMAIN)
            or parts.fragment):
        raise ValueError('Refusing non-site URL')
    # Disable curlrc, proxies, globbing and redirect following. No cookies, auth or uploads.
    cmd = ['curl', '-q', '--silent', '--show-error', '--globoff', '--noproxy', '*',
           '--proto', '=http,https', '--max-redirs', '0', '--connect-timeout', '6',
           '--max-time', '18', '--request', 'GET', '--compressed', '--dump-header', '-',
           '--write-out', '\n%{remote_ip}']
    if options.resolve:
        port = 443 if parts.scheme == 'https' else 80
        cmd.extend(['--resolve', f'{parts.hostname}:{port}:{options.resolve}', '--ipv4'])
    result = subprocess.run(cmd + ['--url', url], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=22)
    if result.returncode:
        raise RuntimeError(result.stderr.decode('utf8', 'replace').strip()[:320])
    data, _, ip = result.stdout.rpartition(b'\n')
    ip = ip.decode('ascii')
    if options.resolve and ip != str(options.resolve):
        raise RuntimeError('Resolved IP mismatch')
    while True:  # Skip interim HTTP 1xx headers including 103 Early Hints.
        header, sep, data = data.partition(b'\r\n\r\n')
        if not sep:
            raise ValueError('Missing HTTP headers')
        lines = header.decode('iso-8859-1').splitlines()
        status = int(lines[0].split()[1])
        if status >= 200:
            break
    headers = collections.defaultdict(list)
    for line in lines[1:]:
        key, _, value = line.partition(':')
        headers[key.lower()].append(value.strip())
    return status, headers, data, ip

class Document(HTMLParser):
    def __init__(self, body):
        super().__init__()
        self.tags = collections.defaultdict(list)
        self.fields = {}
        self.in_quote = False
        self.feed(body.decode('utf-8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        self.tags[tag].append(data)
        if tag == 'form':
            self.in_quote = data.get('id') == 'quote-form'
        if self.in_quote and tag in ('input', 'select', 'textarea') and data.get('name'):
            self.fields[data['name']] = data

    def handle_endtag(self, tag):
        if tag == 'form':
            self.in_quote = False

def document(url, expected_status, headers, body, row):
    path, query = urlsplit(url).path, urlsplit(url).query
    lang = 'fr' if path == '/fr' or path.startswith('/fr/') or query == 'lang=fr' else 'en'
    widget = path == WIDGET
    excluded = widget or path in (ENGLISH, FRENCH) or expected_status == 404
    doc = Document(body)
    row['lang'] = doc.tags['html'][0].get('lang')
    row['canonical'] = [a.get('href') for a in doc.tags['link'] if a.get('rel') == 'canonical']
    row['robots'] = [m.get('content', '') for m in doc.tags['meta'] if m.get('name') == 'robots']
    if row['lang'] != lang + '-CA':
        row['errors'].append('language')
    if row['canonical'] != ([] if widget or expected_status == 404 else [url.rstrip('/')]):
        row['errors'].append('canonical')
    tokens = {t.strip().lower() for field in row['robots'] for t in field.split(',')}
    if ('noindex' if excluded else 'index') not in tokens or ('noindex' in tokens) != excluded:
        row['errors'].append('robots meta')
    if path in ('/contact', '/fr/contact'):
        forms = [a for a in doc.tags['form'] if a.get('id') == 'quote-form']
        required = {'name', 'email', 'phone', 'city', 'message'}
        row['form_fields'] = sorted(doc.fields)
        if (len(forms) != 1 or forms[0].get('method', '').lower() != 'post'
                or forms[0].get('action') != 'https://formspree.io/f/xnpvbend'
                or forms[0].get('enctype') != 'multipart/form-data'
                or not required <= {k for k, f in doc.fields.items() if 'required' in f}
                or doc.fields.get('locale', {}).get('value') != lang or '_gotcha' not in doc.fields):
            row['errors'].append('quote form HTML contract')
        for csp in headers.get('content-security-policy', []):
            if re.search(r"(?:^|;)\s*(?:connect-src|form-action)\s+'none'", csp, re.I):
                row['errors'].append('CSP blocks quote form')
    if path in ('/', '/fr') and not any(a.get('data-total') == '48' for a in doc.tags['span']):
        row['errors'].append('city count')

def check(url, code, target, opts):
    row = {'url': url, 'expected': code, 'errors': []}
    try:
        redirect = isinstance(target, str)
        expected = b'' if redirect else target.read_bytes()
        if opts.offline:
            status, headers, data, ip = code, {}, expected, None
            if redirect:
                headers['location'] = [target]
        else:
            status, headers, data, ip = request(url, opts)
        row.update(status=status, ip=ip)
        if status != code:
            row['errors'].append('HTTP status')
        if redirect:
            row.update(expected_location=target, location=headers.get('location', []))
            if len(row['location']) != 1 or urljoin(url, row['location'][0]) != target:
                row['errors'].append('redirect target')
            return row
        row.update(file=target.relative_to(DIST).as_posix(), size=len(data),
                   sha256=hashlib.sha256(data).hexdigest(), exact=data == expected)
        if not row['exact']:
            row['expected_sha256'] = hashlib.sha256(expected).hexdigest()
            row['errors'].append('body differs from export')
        if not opts.offline:
            mime = headers.get('content-type', [''])[0].split(';')[0].lower().strip()
            row['mime'] = mime
            if mime not in MIMES[target.suffix]:
                row['errors'].append('content type')
        robots = ', '.join(headers.get('x-robots-tag', []))
        if robots:
            row['x_robots_tag'] = robots
            if code == 200 and not (urlsplit(url).path in (ENGLISH, FRENCH, WIDGET)) and re.search(
                    r'\b(noindex|none)\b', robots, re.I):
                row['errors'].append('unexpected X-Robots-Tag')
        if target.suffix == '.html':
            document(url, code, headers, data, row)
        if target.name == 'sitemap.xml':
            locations = [n.text for n in ET.fromstring(data).findall('{*}url/{*}loc')]
            row['sitemap_urls'] = len(locations)
            if (len(set(locations)) != 201 or len(locations) != 201 or BASE not in locations
                    or BASE + '/fr' not in locations
                    or any(not u or urlsplit(u).netloc != DOMAIN or urlsplit(u).scheme != 'https'
                           or urlsplit(u).path in (ENGLISH, FRENCH, WIDGET) for u in locations)):
                row['errors'].append('sitemap contents')
    except Exception as exc:
        row['errors'].append(str(exc)[:350])
    return row

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode_args = parser.add_mutually_exclusive_group(required=True)
    mode_args.add_argument('--live', action='store_true', help='Use public DNS and verify TLS')
    mode_args.add_argument('--resolve', type=ipaddress.IPv4Address, help='Pin both names to this IPv4 address')
    mode_args.add_argument('--offline', action='store_true', help='Validate local fixtures only. No network.')
    parser.add_argument('--out', type=Path, help='Save a JSON report outside the public website directory')
    opts = parser.parse_args()
    if opts.out and opts.out.resolve().is_relative_to(DIST):
        parser.error('Keep the report outside the deployment')
    mode = 'offline-fixtures' if opts.offline else 'pinned-ip' if opts.resolve else 'public-dns'
    print('Mode', mode, str(opts.resolve or ''), flush=True)
    rows = []
    for url, code, target in cases():
        row = check(url, code, target, opts)
        rows.append(row)
        print('FAIL' if row['errors'] else 'ok', row.get('status', '-'), url,
              ', '.join(row['errors']), flush=True)
    summary = dict(mode=mode, time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   tls_verification_enabled=not opts.offline,
                   get_requests=0 if opts.offline else len(rows), cases=len(rows),
                   exact_bodies=sum(r.get('exact', False) for r in rows),
                   failed=sum(bool(r['errors']) for r in rows))
    print(json.dumps(summary))
    if opts.out:
        opts.out.write_text(json.dumps(dict(summary=summary, results=rows), indent=2)+'\n', encoding='utf-8')
    return int(bool(summary['failed']))

if __name__ == '__main__':
    sys.exit(main())
