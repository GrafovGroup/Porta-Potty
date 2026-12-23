#!/usr/bin/env python3
"""Compare a local build with the preservation archive. No live site or third-party requests."""
import argparse
import csv
import json
import re
import struct
import subprocess
import sys
import tempfile
from collections import Counter
from functools import lru_cache
from html.parser import HTMLParser
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

PROJECT = Path(__file__).resolve().parents[1]
DOMAIN = 'https://porta-potty.ca'
EMBED = '/embed/calculator'
TEL = 'tel:+18555476889'
CAPTURED_LABEL = '(855) 54-POTTY (547-6889)'
DISPLAY_LABEL = '(855) - 54 - POTTY (76889)'
MAIL = 'mailto:info@porta-potty.ca'
CAMPAIGN = '?utm_source=local%20test&part=1&part=2'
OLD_COVERAGE = re.compile(r'\b49(?= (?:Canadian [Cc]ities|[Cc]ities|[Vv]illes)\b)')
NEAR_ME = '/porta-potty-rental-near-me'
FR_GUIDE = '/fr/meilleures-compagnies-toilettes-portatives-canada'
FR_COVERAGE = 'D’un océan à l’autre (48 villes, 10 provinces)'
CITY_DESCRIPTIONS = {
    '/about', '/fr/a-propos', '/cities', '/fr/villes', '/locations', '/fr/emplacements',
    '/affordable-porta-potty-rental', '/fr/location-toilette-portative-abordable',
    NEAR_ME, '/fr/location-toilette-portative-pres-de-moi',
}


def check(ok, *message):
    if not ok:
        raise AssertionError(' '.join(str(i) for i in message))


def rows(archive, name):
    with (archive / 'docs' / (name + '.csv')).open(encoding='utf-8', newline='') as src:
        yield from csv.DictReader(src)


def local(url):
    parts = urlsplit(url)
    check(parts.scheme == 'https' and parts.netloc == 'porta-potty.ca'
          and not parts.query and not parts.fragment, 'Expected primary domain URL', url)
    return parts.path or '/'


class Page(HTMLParser):
    """Read navigation and text while excluding script content from link counts."""
    def __init__(self, source, route=None):
        super().__init__()
        self.lang, self.ids, self.meta, self.links = '', Counter(), {}, []
        self.photos = {}
        self.text, self.alternates, self.headings, self.ld = [], {}, [], []
        html = source.read_text(encoding='utf-8')
        if route is not None:
            check(not OLD_COVERAGE.search(html), route, 'Stale coverage count')
            check(CAPTURED_LABEL not in html and '{{phone_display}}' not in html,
                  route, 'Stale or unresolved phone label')
            if route in ('/', '/fr'):
                counters = re.findall(r'<span\b[^>]*\bdata-total="(\d+)"[^>]*>([^<]*)</span>', html)
                check(counters == [('48', '48'), ('9', '9'), ('24', '24h'), ('98', '98%')],
                      route, 'Homepage counter text or animation target changed')
            if route == FR_GUIDE:
                check(html.count(FR_COVERAGE) == 2, route, 'Expected matching French coverage labels')
            if route == '/fr/a-propos':
                check('plus de 48 villes' not in re.sub(r'<[^>]+>', '', html), route, 'Coverage qualifier')
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attributes):
        a = dict(attributes)
        if 'id' in a:
            self.ids[a['id']] += 1
        if tag == 'html':
            self.lang = a['lang']
        if tag == 'img' and self.text and self.text[-1][0] == 'a':
            self.photos.setdefault(self.text[-1][1], []).append(a)
        if tag == 'meta':
            name = a.get('name') or a.get('property')
            if name and name != 'next-size-adjust':
                check(name not in self.meta, 'Duplicate metadata', name)
                self.meta[name] = a.get('content', '')
        if tag == 'link':
            if a.get('rel') == 'canonical':
                check('canonical' not in self.meta, 'Duplicate canonical')
                self.meta['canonical'] = a['href']
            if a.get('rel') == 'alternate':
                check(a['hreflang'] not in self.alternates, 'Duplicate hreflang')
                self.alternates[a['hreflang']] = local(a['href'])
        if tag in ('a', 'title', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6') or (
                tag == 'script' and a.get('type') == 'application/ld+json'):
            # Inline links inside headings are also checked.
            self.text.append((tag, a.get('href'), []))

    def handle_data(self, data):
        for _, _, parts in self.text:
            parts.append(data)

    def handle_endtag(self, tag):
        if self.text and tag == self.text[-1][0]:
            _, href, parts = self.text.pop()
            text = ''.join(parts)
            if tag == 'script':
                self.ld.append(json.loads(text))
                return
            text = ' '.join(text.split())
            if tag == 'a' and href is not None:
                self.links.append((href, text))
            elif tag == 'title':
                check('title' not in self.meta, 'Duplicate title')
                self.meta['title'] = text
            elif tag.startswith('h'):
                self.headings.append((tag, text))


@lru_cache(maxsize=None)
def dimensions(path):
    """Read the size of each social JPEG or lossy WebP directly from its header."""
    data = path.read_bytes()
    if data[:2] == b'\xff\xd8':
        i = 2
        while data[i] == 255:
            if data[i+1] in (192, 193, 194):
                return struct.unpack_from('>HH', data, i+5)[::-1]
            i += 2 + int.from_bytes(data[i+2:i+4], 'big')
    if data[8:16] == b'WEBPVP8 ' and data[23:26] == b'\x9d\x01\x2a':
        return struct.unpack_from('<HH', data, 26)
    raise ValueError(f'Unexpected social image format at {path}')


def contact(page):
    # Contact cards place a heading and a label in separate elements.
    return Counter((url, re.sub(r'^(Phone|Téléphone|Courriel|Email) ', r'\1', text))
                   for url, text in page.links if url.startswith(('tel:', 'mailto:')))


def verify_schema(data, files, output, counts):
    if isinstance(data, list):
        for item in data:
            verify_schema(item, files, output, counts)
    elif isinstance(data, dict):
        for key, value in data.items():
            if key == 'telephone':
                check('tel:' + value == TEL, 'Schema phone mismatch')
                counts['schema_phones'] += 1
            if isinstance(value, str) and value.startswith(DOMAIN):
                p = local(value)
                check(p in files or (output / p[1:]).is_file(), 'Broken schema URL', value)
                counts['schema_urls'] += 1
            verify_schema(value, files, output, counts)


def counterpart(old, pairs):
    """Derive a destination independently of the original migration suggestions."""
    if old == '/fr/free-cost-calculator':
        return '/fr#calculator'
    if old.startswith('/fr/emplacements/'):
        city, slug = old.split('/')[3:]
        product = pairs['/fr/' + slug.removeprefix('location-')]['en-CA']
        return pairs['/locations/' + city + product + '-rental']['fr-CA']
    return pairs[old.removeprefix('/fr')]['fr-CA']


def sitemap_paths(archive, output):
    baseline = (archive / 'site/sitemap.xml').read_bytes()
    revised = (output / 'sitemap.xml').read_bytes()
    check(revised.startswith(baseline.split(b'</urlset>')[0]), 'Original sitemap entries changed')
    urls = ElementTree.fromstring(revised).findall('{*}url')
    paths = [local(entry.find('{*}loc').text) for entry in urls]
    check(len(paths) == len(set(paths)) == 201 and paths[199:] == ['/locations', '/fr/emplacements'],
          'Unexpected sitemap additions or duplicates')
    check(all(len(entry) == 1 for entry in urls[199:]), 'Unexpected directory metadata')
    return set(paths)


def expected_coverage(path, before):
    """Adjust only verified archive fields. Never normalize the rebuilt document."""
    def corrected(text):
        value, number = OLD_COVERAGE.subn('48', text)
        check(number == 1, path, 'Unexpected archived coverage field', text)
        return value

    if path in ('/', '/fr'):
        title = 'Serving 49 Canadian Cities' if path == '/' else 'Desservant 49 Villes Canadiennes'
        i = before.headings.index(('h2', title))
        before.headings[i] = ('h2', corrected(title))
    if path in CITY_DESCRIPTIONS:
        for key in ('description', 'og:description', 'twitter:description'):
            before.meta[key] = corrected(before.meta[key])
    if path == NEAR_ME:
        for key in ('title', 'og:title', 'og:image:alt', 'twitter:title'):
            before.meta[key] = corrected(before.meta[key])
        crumb = before.ld[0]['itemListElement'][1]
        crumb['name'] = corrected(crumb['name'])
    if path in ('/best-porta-potty-rental-companies-canada', FR_GUIDE):
        item = before.ld[1]['itemListElement'][0]['item']
        check(item['areaServed'] == 'Coast-to-coast (49 cities, 10 provinces)', path, 'Original coverage')
        item['areaServed'] = FR_COVERAGE if path == FR_GUIDE else corrected(item['areaServed'])
        for i in (0, 2):
            answer = before.ld[2]['mainEntity'][i]['acceptedAnswer']
            answer['text'] = corrected(answer['text'])


def verify_cities(cities, pairs, sitemap, output):
    en = {p for p in cities if cities[p]['language'] == 'en'}
    fr = {'/fr' + p for p in en}
    check(len(en) == 48 and set(cities) == en | fr and set(cities) <= sitemap,
          'Expected 48 bilingual city pairs in the sitemap')
    for p in en:
        partner = '/fr' + p
        check(pairs[p]['fr-CA'] == partner and pairs[partner]['en-CA'] == p
              and cities[partner]['language'] == 'fr'
              and cities[partner]['slug'] == cities[p]['slug'] == p[1:], p, 'City pairing')
    # Read the local finder data as JSON without executing its script.
    script = (output / 'service-areas.js').read_text(encoding='utf-8')
    data = json.loads(script.split('window.rentalAreas = Object.freeze(', 1)[1].split(');', 1)[0])
    check(len(data) == 48 and {r['path'] for r in data} == en and len({r['code'] for r in data}) == 10,
          'Finder must include all 48 cities across 10 provinces')
    for area in data:
        row = cities[area['path']]
        check(area['city'] == row['name'] and area['province'] == row['province'],
              area['path'], 'Finder and archive disagree')
    return {'/cities': en, '/locations': en, '/fr/villes': fr, '/fr/emplacements': fr}


def price_label(product):
    if product['language'] == 'en':
        return product['price']
    price, unit = product['price'].split('/')
    amount = price.replace('$', '').replace('-', ' à ').replace(',', ' ').rstrip('+')
    suffix = ' et plus' if price.endswith('+') else ''
    frequency = {'month': 'mois', 'event': 'événement', 'pump-out': 'vidange'}[unit]
    return f'{amount} ${suffix} par {frequency}'


def city_cards(city, catalogue, before, now, output):
    """Check all nine catalogue links and insert exactly five new headings in the old order."""
    name, slug, lang = city['name'], city['slug'], city['language']
    products = [p for p in catalogue if p['language'] == lang]
    check(len(products) == 9, city['path'], 'Catalogue count')
    headings = [('h3', p['name']) for p in products]
    i = before.headings.index(headings[0])
    check(before.headings[i:i+4] == headings[:4], city['path'], 'Unexpected original cards')
    check(now.headings == before.headings[:i] + headings + before.headings[i+4:],
          city['path'], 'Unexpected changes outside the five new service headings')
    urls = []
    for product in products:
        unit = product['detail_slug']
        dest = (f'/fr/emplacements/{slug}/location-{unit}' if lang == 'fr'
                else f'/locations/{slug}/{unit}-rental')
        urls.append(dest)
        check((dest, product['name'] + ' ' + price_label(product)) in now.links,
              city['path'], 'Missing or incorrect product and rate', dest)
        check(len(now.photos.get(dest, [])) == 1, dest, 'Expected one card photo')
        photo = now.photos[dest][0]
        check(product['name'] in photo['alt'] and name in photo['alt'], dest, 'Missing alt text')
        image = Path(product['image']).with_suffix('.webp').as_posix()
        check(photo['src'] == '/resized/640' + image and photo.get('sizes'), dest, 'Photo fallback')
        widths = [256, 384, 640, 750, 828, 1080, 1200, 1920, 2048, 3840]
        files = [f'/resized/{w}{image}' for w in widths]
        check(photo['srcset'].split(', ') == [f'{f} {w}w' for f, w in zip(files, widths)]
              and all((output / f[1:]).is_file() for f in files), dest, 'Responsive photos')
    return urls


def compare(archive, output):
    originals = {r['path']: archive / r['source'] for r in rows(archive, 'pages')}
    files = {p: output / p[1:] / 'index.html' for p in originals}
    check(len(files) == 1080 and set(output.rglob('index.html')) == set(files.values()),
          'Export paths differ from capture')
    for r in rows(archive, 'query-content'):
        route = r['page'] + '?' + r['query']
        originals[route] = archive / r['source']
        files[route] = output / 'embed/calculator-fr.html' if r['language'] == 'fr' else files[EMBED]
    check(len(files) == 1082, 'Calculator query inventory')
    counts = Counter(paths=1080, calculator_queries=2)
    for name in ('404.html', 'fr/404.html'):
        error = Page(output / name, '/' + name)
        check([(href, text) for href, text in error.links if href.startswith('tel:')]
              == [(TEL, DISPLAY_LABEL)], name, 'Incorrect phone link')
    for name in ('robots.txt', 'llms.txt'):
        expected = (archive / 'site' / name).read_bytes()
        if name == 'llms.txt':
            expected = expected.replace(CAPTURED_LABEL.encode(), DISPLAY_LABEL.encode())
            expected = expected.replace(b'We serve 49 cities', b'We serve 48 cities')
            expected = expected.replace(b'Serving 49 Canadian cities', b'Serving 48 Canadian cities')
        check(expected == (output / name).read_bytes(),
              name, 'differs from capture')
    manifest = json.loads((output / 'manifest.webmanifest').read_text(encoding='utf-8'))
    check(manifest['description'] == 'Portable toilet rental across Canada. 48 cities, 10 provinces.',
          'Check coverage in the web app manifest')
    sitemap = sitemap_paths(archive, output)
    check(sitemap.issubset(files), 'Sitemap contains a missing page')
    counts['sitemap'] = len(sitemap)

    # Only repair observed broken internal links. Exclude other speculative 404 probes.
    repairs = {}
    for issue in rows(archive, 'link-issues'):
        if issue['issue'] == 'anchor HTTP 404':
            old, new = issue['value'], issue['candidate']
            check(old not in files and repairs.setdefault(old, new) == new, 'Conflicting target', old)
    broken = Counter()
    for r in rows(archive, 'internal-links'):
        if r['status'] == '404':
            broken[r['destination']] += int(r['occurrences'])
    check(set(broken) == set(repairs) and len(repairs) == 208 and sum(broken.values()) == 222,
          'Unmatched historical 404 links')
    redirects = json.loads((output / 'redirects.json').read_text(encoding='utf-8'))
    check(redirects == {'/fr/': [308, '/fr'], **{k: [301, v] for k, v in repairs.items()}},
          'Unexpected redirect table')
    counts.update(repairs=len(repairs), repaired_links=sum(broken.values()))

    pairs = {}
    for r in rows(archive, 'language-pairs'):
        en, fr = r['en_path'], r['fr_path']
        if not fr:
            check(en in {EMBED, '/free-cost-calculator'}, 'Missing language pair', en)
            continue
        vals = {'en-CA': en, 'fr-CA': fr, 'x-default': en}
        pairs[en] = pairs[fr] = vals
        for key in ('secondary_en', 'secondary_fr'):
            if r[key]:
                pairs[r[key]] = vals
        counts['language_pairs'] += 1
    check(len(pairs) == 1078 and counts['language_pairs'] == 532, 'Unexpected pair inventory')
    for old, new in repairs.items():
        check(counterpart(old, pairs) == new, old, 'Wrong translated target', new)
    cities = {row['path']: row for row in rows(archive, 'cities')}
    directories = verify_cities(cities, pairs, sitemap, output)
    counts['city_pairs'] = len(directories['/cities'])
    catalogue = list(rows(archive, 'products'))
    ids, fragments, images, graph, aliases, services = {}, set(), set(), {}, set(), set()
    contacts = Counter()
    for path, original in originals.items():
        before, now = Page(original), Page(files[path], path)
        expected_coverage(path, before)
        if path in directories:
            targets = directories[path]
            check(targets <= {u for u, _ in now.links}, path, 'Missing city links')
            if path in ('/cities', '/fr/villes'):
                listings = now.ld[1]['mainEntity']['itemListElement']
                check(len(listings) == 48 and {local(item['url']) for item in listings} == targets,
                      path, 'City directory schema')
        lang = 'fr-CA' if path == EMBED + '?lang=fr' else before.lang
        check(now.lang == lang, path, 'Language mismatch')
        cards = []
        if path in cities:
            cards = city_cards(cities[path], catalogue, before, now, output)
            services.update(cards)
        else:
            check(now.headings == before.headings, path, 'Heading changes')
        check(now.ld == before.ld, path, 'JSON-LD changes')
        verify_schema(now.ld, files, output, counts)
        check(now.alternates == before.alternates == pairs.get(path, {}), path, 'Hreflang mismatch')
        counts['json_ld'] += len(now.ld)
        ids[path] = now.ids
        graph[path] = set()
        if path.split('?')[0] != EMBED:
            canonical = local(now.meta['canonical'])
            check(canonical in files and canonical == local(now.meta['og:url']), path, 'Social URL')
            check(canonical == pairs.get(path, {}).get(lang, path), path, 'Canonical mismatch')
            if canonical != path:
                counts['aliases'] += 1
                aliases.add(path)
            if 'noindex' in now.meta['robots']:
                counts['noindex'] += 1
            if path in sitemap:
                check(canonical == path and 'noindex' not in now.meta['robots'], path, 'Sitemap entry')
            image = local(now.meta['og:image'])
            check(now.meta['twitter:image'] == now.meta['og:image'], path, 'Card image mismatch')
            if image not in images:
                check((output / image[1:]).read_bytes() == (archive / 'site' / image[1:]).read_bytes(),
                      path, 'Changed social image')
                images.add(image)
            width, height = dimensions(output / image[1:])
            before.meta.update({'og:image:width': str(width), 'og:image:height': str(height)})
            counts['social_cards'] += 1
        else:
            check('noindex' in now.meta['robots'] and 'canonical' not in now.meta, path, 'Widget metadata')
        check(before.meta == now.meta, path, 'Metadata differences',
              [k for k in before.meta.keys() | now.meta.keys() if before.meta.get(k) != now.meta.get(k)])

        # Verify the whole graph, including repeated placements and the original CTA text.
        expected = Counter()
        for href, text in before.links:
            href = repairs.get(href, '/' if href == DOMAIN else href)
            if text in ('EN', 'FR') and path in pairs:
                href = pairs[path][text.lower() + '-CA']
            expected[href] += 1
        if path in ('/contact', '/fr/contact'):
            expected['/privacy' if path == '/contact' else '/fr/confidentialite'] += 1
        expected.update(cards[4:])
        if path.split('?')[0] != EMBED:
            footer = (('/fr#calculator', 'Calculateur de coûts') if lang == 'fr-CA'
                      else ('/free-cost-calculator', 'Rental cost calculator'))
            check(footer in now.links, path, 'Calculator shortcut')
            expected[footer[0]] += 1
        if path == '/free-cost-calculator':
            for url, label in [(EMBED, 'Preview in English'), (EMBED + '?lang=fr', 'Aperçu en français')]:
                check((url, label) in now.links, path, 'Calculator preview', url)
                expected[url] += 1
        actual = Counter(href for href, _ in now.links)
        check(actual == expected, path, 'Removed', expected - actual, 'Added', actual - expected)
        expected_contacts = Counter()
        for (href, label), count in contact(before).items():
            if href == TEL:
                label = label.replace(CAPTURED_LABEL, DISPLAY_LABEL)
            expected_contacts[href, label] += count
        check(contact(now) == expected_contacts, path, 'Contact number, address or label changed')
        for href, text in now.links:
            if text in ('EN', 'FR'):
                switch = pairs.get(path, {}).get(text.lower() + '-CA', '/fr#calculator')
                check(href == switch, path, 'Wrong language switch')
                counts['switches'] += 1
            if href.startswith(('tel:', 'mailto:')):
                contacts[href] += 1
            elif href.startswith(('/', '#')):
                dest, _, fragment = href.partition('#')
                check((dest or path) in files, path, 'Broken internal link', href)
                graph[path].add(dest or path)
                counts['internal_links'] += 1
                if fragment:
                    fragments.add((dest or path, fragment))
                    counts['fragment_links'] += 1
            else:
                check(urlsplit(href).scheme in ('http', 'https') and
                      urlsplit(href).hostname not in ('porta-potty.ca', 'www.porta-potty.ca'),
                      path, 'Unexpected link', href)
    for target in repairs.values():
        dest, _, fragment = target.partition('#')
        check(dest in files and dest not in redirects, 'Missing or chained redirect', target)
        if fragment:
            fragments.add((dest, fragment))
    for dest, fragment in sorted(fragments):
        check(ids[dest][unquote(fragment)] == 1, 'Missing or ambiguous fragment', dest, fragment)
    check(len(cities) == 96 and len(services) == 864, 'City coverage')
    counts.update(city_pages=len(cities), city_product_cards=len(services))
    primary = {p for p in files if '?' not in p} - aliases
    for home in ('/', '/fr'):
        seen, pending = set(), {home}
        while pending:
            page = pending.pop()
            seen.add(page)
            pending.update(graph[page] - seen)
        check(seen == primary | {EMBED + '?lang=fr'}, home, 'Lost linked paths', sorted(primary - seen))
    counts['reachable_from_home'] = len(primary)
    check(contacts == {TEL: 4269, MAIL: 1087}, 'Contact count mismatch', contacts)
    check(counts['switches'] == 1079 and counts['aliases'] == 14 and counts['noindex'] == 864,
          'Unexpected language or indexing distribution', counts)
    counts.update(telephone=contacts[TEL], email=contacts[MAIL], social_images=len(images))
    counts['noindex'] += 1  # The default calculator embed is a distinct original path.
    return counts, files, repairs


def http_checks(archive, output, port, files, repairs):
    # Direct connection, no proxy or automatic redirect following.
    client = HTTPConnection('127.0.0.1', port, timeout=15)
    counts = Counter()

    def expect(request, status, destination=None, file=None):
        client.request('GET', request)
        res = client.getresponse()
        content = res.read()
        check(res.status == status, request, 'got', res.status, 'expected', status)
        check(res.getheader('Location') == destination, request, 'got', res.getheader('Location'),
              'expected', destination)
        check('noindex' in (res.getheader('X-Robots-Tag') or ''), 'Preview not protected', request)
        if file:
            check(content == file.read_bytes(), request, 'Response differs from', file)
        counts['http_' + str(status)] += 1

    try:
        for path, file in files.items():
            expect(path, 200, file=file)
            if '?' not in path:
                expect(path.rstrip('/') + '/index.html' + CAMPAIGN, 301, path + CAMPAIGN)
                if path != '/':
                    expect(path + '/' + CAMPAIGN, 308, path + CAMPAIGN)
        missing = {r['old'] for r in rows(archive, 'migration') if r['status'] == '404'}
        check(len(missing) == 369 and missing.issuperset(repairs), 'Expected original 404s')
        for path, target in repairs.items():
            expect(path, 301, target)
            base, sep, frag = target.partition('#')
            for suffix in ('', '/'):
                expect(path + suffix + CAMPAIGN, 301, base + CAMPAIGN + sep + frag)
        for path in sorted((missing - set(repairs) - {'/index.html'}) | {'/404.html', '/fr/404.html'}):
            error = output / ('fr/404.html' if path.startswith('/fr/') else '404.html')
            expect(path, 404, file=error)
        expect('/index.html', 301, '/')
        fr = EMBED + '?lang=fr'
        expect(EMBED + '-fr.html', 301, fr)
        expect(EMBED + '-fr.html' + CAMPAIGN + '&lang=en', 301, fr + '&' + CAMPAIGN[1:])
        expect(EMBED + CAMPAIGN + '&lang=fr', 200, file=files[fr])
        expect(EMBED + '/?lang=fr', 308, fr)
        expect(EMBED + '/index.html?lang=fr', 301, fr)
        for name in ('robots.txt', 'sitemap.xml', 'llms.txt'):
            expect('/' + name, 200, file=output / name)
        # The preserved framework accepted these exact query strings. Check the local
        # replacement bytes independently against the browser representation in the archive.
        for image in rows(archive, 'images'):
            url = image['url'].removeprefix(DOMAIN)
            if image['kind'] == 'responsive' and image['request'] == 'browser':
                target = Path('resized') / image['requested_width'] / image['original'][1:]
                target = '/' + target.with_suffix('.webp').as_posix()
                expect(url, 301, target)
                expect(target, 200, file=archive / image['file'])
                counts['responsive_redirects'] += 1
            elif image['kind'] == 'original' and url.startswith('/images/'):
                expect(url, 200, file=archive / image['file'])
                counts['original_images'] += 1
        for asset in sorted((archive / 'site/_next/static').rglob('*')):
            if asset.suffix in ('.woff2', '.css'):
                target = '/' + asset.relative_to(archive / 'site/_next').as_posix()
                expect('/_next' + target, 301, target)
                expect(target, 200, file=asset)
                counts['static_redirects'] += 1
        check(counts['responsive_redirects'] == 1305 and counts['original_images'] == 87
              and counts['static_redirects'] == 8, 'Asset inventory changed', counts)
    finally:
        client.close()
    return counts


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('export', type=Path, nargs='?', help='Existing export directory, default temporary build')
    cli.add_argument('--archive', type=Path, default=PROJECT.parent, help='Parent of docs/, site/ and archive/')
    cli.add_argument('--port', type=int, default=0, help='Unused loopback port, default auto-select')
    args = cli.parse_args()
    check((args.archive / 'docs/pages.csv').is_file(), 'Supply original archive root with --archive')
    command = [sys.executable, '-B', str(PROJECT / 'project.py')]
    with tempfile.TemporaryDirectory() as temp:
        output = args.export or Path(temp) / 'export'
        if not args.export:
            subprocess.run([*command, 'build', str(output)], check=True)
        counts, files, repairs = compare(args.archive, output)
        with subprocess.Popen([*command, 'serve', str(output), '--port', str(args.port)],
                              stdout=subprocess.PIPE, text=True) as server:
            try:
                line = server.stdout.readline()
                port = re.search(r'http://127\.0\.0\.1:(\d+)/', line)
                check(port, 'Preview failed to start', line)
                counts.update(http_checks(args.archive, output, int(port[1]), files, repairs))
            finally:
                server.terminate()
        print(json.dumps(dict(sorted(counts.items())), indent=2))


if __name__ == '__main__':
    main()
