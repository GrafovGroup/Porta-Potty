#!/usr/bin/env python3
"""Compare a fresh static export with response bytes, content extracts and link records. Python 3.9+."""
import csv
import hashlib
import html
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit, urljoin

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://porta-potty.ca'
SCRIPT = re.compile(r'<script\b([^>]*)>(.*?)</script>', re.S)
ANSWER = re.compile(r'<div hidden class="faq-answer"[^>]*><div[^>]*><div[^>]*>\s*<p[^>]*>(.*?)</p></div></div></div>', re.S)
META = re.compile(r'<title>.*?</title>|<meta [^>]*>|<link rel="(?:canonical|alternate|icon|apple-touch-icon|manifest)"[^>]*>', re.S)
SWITCH = re.compile(r'href="([^"]+)">(?:FR|EN)</a>')
VARIANT = re.compile(r'/_next/image\?url=[%\w.~_-]+(?:&amp;|&)w=\d+(?:&amp;|&)q=\d+')


def require(ok, *message):
    if not ok:
        raise ValueError(message)


def manifest(name):
    return [json.loads(line) for line in (ROOT / 'archive' / name).read_text(encoding='utf8').splitlines()]


def table(name):
    with (ROOT / 'docs' / name).open(encoding='utf-8-sig') as handle:
        return list(csv.DictReader(handle))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean_text(s):
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    return re.sub(r'\s+', '', html.unescape(re.sub(r'<[^>]+>', '', s)))


def open_tags(text, tag):
    return re.findall('<' + tag + r'\b[^>]*>', text)


def metadata(s):
    return [v for v in META.findall(s) if not v.startswith(('<meta char', '<meta name="next-size', '<meta http-equiv='))]


def inspect(export):
    tally = Counter()
    observed = {r['url'][len(BASE):]: r for r in manifest('responses.jsonl') if r['url'].startswith(BASE + '/')}
    pages = {path for path, r in observed.items() if r['mime'] == 'text/html' and r['status'] == 200 and '?' not in path}
    generated = {'/' + p.parent.relative_to(export).as_posix().strip('.'): p for p in export.rglob('index.html')}
    require(pages == set(generated), 'different path set', pages ^ set(generated))

    digests, resized = {}, {}
    for path, record in observed.items():
        if record['path'].startswith('site/') and not record['path'].endswith(('.html', '.js')):
            digests[path.replace('/_next/static/', '/static/')] = record['sha256']
    variants = {s for s, r in observed.items() if s.startswith('/_next/image?') and r['status'] == 200}
    for row in manifest('representations.jsonl'):
        if row['mode'] != 'browser':
            continue
        query = parse_qs(urlsplit(row['url']).query)
        ext = {'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/avif': 'avif', 'image/png': 'png'}[row['mime']]
        dest = '/resized/' + query['w'][0] + query['url'][0].rsplit('.', 1)[0] + '.' + ext
        require(dest not in digests, 'repeated asset', dest)
        digests[dest] = row['sha256']
        resized[row['url'][len(BASE):]] = dest
    require(variants == set(resized), 'responsive asset set mismatch', len(variants ^ set(resized)))
    for path, digest in digests.items():
        require(sha(export / path[1:]) == digest, 'asset hash', path)
    tally.update(matching_asset_and_discovery_bodies=len(digests), browser_sizes=len(resized))
    for name in ('interface.js', 'interface.css'):
        require(sha(export / name) == sha(ROOT / 'recovery' / name), 'local client file', name)
    require(list(export.rglob('*.js')) == [export / 'interface.js'], 'unexpected scripts')
    for p in export.rglob('*.css'):
        for value in re.findall(r'url\([\'"]?([^\'")]+)', p.read_text(encoding='utf8')):
            if value.startswith(('data:', '%23', '#')):
                continue
            require(urljoin('/' + p.relative_to(export).as_posix(), value) in digests, 'CSS URL', value)
            tally['css_references'] += 1
    for icon in json.loads((export / 'manifest.webmanifest').read_text(encoding='utf8'))['icons']:
        require(icon['src'] in digests, 'manifest icon', icon)
        tally['manifest_icons'] += 1

    pairs = {}
    for row in table('language-pairs.csv'):
        en, fr = row['en_path'], row['fr_path']
        if en and fr:
            for a in [en] + row['secondary_en'].split():
                pairs[a] = fr
            for b in [fr] + row['secondary_fr'].split():
                pairs[b] = en

    answers = defaultdict(Counter)
    for row in table('questions.csv'):
        if row['source'] == 'accordion props':
            answers[row['path']][' '.join(row['control_answer'].split())] += 1

    ids, fragments = {}, []
    for path, r in sorted(observed.items()):
        if r['mime'] != 'text/html' or r['status'] != 200:
            continue
        route = urlsplit(path).path
        french = path == '/embed/calculator?lang=fr'
        p = export / 'embed/calculator-fr.html' if french else generated[route]
        original = (ROOT / r['path']).read_text(encoding='utf8')
        target = p.read_text(encoding='utf8')
        require(metadata(original) == metadata(target), 'metadata', path)
        tally['metadata_tags'] += len(metadata(target))
        def ld(text):
            return [json.loads(v) for tag, v in SCRIPT.findall(text) if 'application/ld+json' in tag]
        require(ld(original) == ld(target), 'structured data', path)
        tally['json_ld'] += len(ld(target))
        require([tag for tag, v in SCRIPT.findall(target) if 'application/ld+json' not in tag] == [' defer src="/interface.js"'], 'client runtime', path)
        require('app.wtf.ca' not in target and '/_next/' not in target and '/api/' not in target, 'production code', path)
        require("connect-src 'none'" in target and "form-action 'none'" in target, 'CSP', path)
        expected_lang = 'fr-CA' if (route == '/fr' or route.startswith('/fr/') or french) else 'en-CA'
        require('<html lang="' + expected_lang + '">' in target, 'lang attribute', path)
        before = SCRIPT.sub('', original)
        after = SCRIPT.sub('', target)
        hidden = Counter(' '.join(html.unescape(v).split()) for v in ANSWER.findall(after))
        require(hidden == answers[path], 'accordion answer mismatch', path, len(hidden), len(answers[path]))
        require(sum(hidden.values()) == after.count('<button class="w-full flex'), 'accordion control mismatch', path)
        tally['interactive_faq_answers'] += sum(hidden.values())
        require(clean_text(before) == clean_text(ANSWER.sub('', after)), 'server text changed', path)
        require(' action=' not in ''.join(open_tags(after, 'form')), 'outgoing form', path)
        for tag in ('form', 'select', 'input', 'option', 'textarea', 'button', 'summary', 'svg', 'table',
                    'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'video', 'source', 'iframe'):
            require(open_tags(before, tag) == open_tags(after, tag), 'changed element', path, tag)
        tally['forms'] += len(open_tags(after, 'form'))

        def local_image(m):
            tally['responsive_references'] += 1
            return resized[html.unescape(m[0])]

        for tag in ('img', 'link'):
            original_tags = [v for v in open_tags(before, tag) if 'as="script"' not in v]
            expected_tags = [VARIANT.sub(local_image, v).replace('/_next/static/', '/static/') for v in original_tags]
            actual = [v for v in open_tags(after, tag) if 'href="/interface.css"' not in v]
            require(expected_tags == actual, 'media attributes', path, tag)
        tally['image_elements'] += len(open_tags(after, 'img'))
        for uri in re.findall(r'(?:\ssrc="|\sposter="|url\([\'"]?)([^\s\'")]+)', after):
            if uri.startswith('data:'):
                continue
            if uri.startswith('#'):
                require('id="' + uri[1:] + '"' in target, 'embedded SVG target', path, uri)
            else:
                require(uri.startswith('/') and urlsplit(uri).path in digests, 'media URL', path, uri)
        for link in open_tags(after, 'link'):
            if not re.search(r'rel="(?:stylesheet|preload|icon|manifest)"', link):
                continue
            for uri in re.findall(r' href="([^"]*)"', link):
                require(uri == '/interface.css' or uri.startswith('/') and urlsplit(uri).path in digests, 'link tag', path, uri)

        ids[path] = set(re.findall(' id="([^"]+)"', after))
        if path in pairs:
            require(SWITCH.search(after)[1] == pairs[path], 'language switch', path)
            tally['paired_switches'] += 1
        def links(text):
            return [html.unescape(v) for v in re.findall(r'<a\b[^>]*?\shref="([^"]*)"', text)]
        old, new = links(before), links(after)
        require(len(old) == len(new), 'link count changed', path)
        for a, b in zip(old, new):
            if a != b:
                if a in observed and observed[a]['status'] == 404:
                    tally['broken_hrefs_repaired'] += 1
                elif a == BASE and b == '/':
                    tally['internal_absolute_hrefs_localized'] += 1
                else:
                    require(path in pairs and pairs[path] == b and a == SWITCH.search(before)[1], 'unexpected link change', path, a, b)
                    tally['paired_switches_changed'] += 1
            u = urlsplit(urljoin(BASE + route, b))
            if u.scheme not in ('http', 'https') or u.hostname not in ('porta-potty.ca', 'www.porta-potty.ca'):
                continue
            require(not u.netloc or not b.startswith(('https:', 'http:', '//')), 'absolute production link', path, b)
            require(u.path in pages, 'missing path', path, b)
            if u.query:
                require(observed[u.path + '?' + u.query]['status'] == 200, 'unverified query', path, b)
            if u.fragment:
                fragments.append((path, u.path, unquote(u.fragment)))
                if 'id="' + u.fragment + '"' not in before and b == '#main':
                    tally['repaired_skip_targets'] += 1
            tally['internal_links'] += 1
        tally['query_states' if '?' in path else 'paths'] += 1

    for source, dest, fragment in fragments:
        require(fragment in ids[dest], 'fragment', source, dest, fragment)
    tally['fragment_checks'] = len(fragments)
    redirects = json.loads((export / 'redirects.json').read_text(encoding='utf8'))
    for route, (code, dest) in redirects.items():
        row = observed[route]
        require(row['status'] == code and row['redirect'] == BASE + dest, 'redirect', route)
        seen = set()
        while dest in redirects:
            require(dest not in seen, 'loop', route)
            seen.add(dest)
            dest = redirects[dest][1]
        u = urlsplit(dest)
        require(u.path in pages or u.path in digests, 'redirect to missing address', route, dest)
        if u.fragment:
            require(u.fragment in ids[u.path], 'redirect fragment', route, dest)
    tally['explicit_redirects'] = len(redirects)
    for err in ('/404', '/fr/404'):
        body = (export / (err[1:] + '.html')).read_text(encoding='utf8')
        original = (ROOT / observed['/404']['path']).read_text(encoding='utf8')
        require('Page Not Found' in body and 'app.wtf.ca' not in body, 'error document', err)
        require(clean_text(SCRIPT.sub('', original)) == clean_text(SCRIPT.sub('', body)), 'error text', err)
        tally['error_documents'] += 1
    print(json.dumps(dict(tally), indent=2, sort_keys=True))


if __name__ == '__main__':
    inspect(Path(sys.argv[1]))
