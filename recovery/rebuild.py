#!/usr/bin/env python3
"""Extract a standalone editable project from the preserved public responses. No network calls."""
import argparse
import csv
import html
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ORIGIN = 'https://porta-potty.ca'
SCRIPT = re.compile(r'<script\b([^>]*)>(.*?)</script>', re.S)
IMAGE = re.compile(r'/_next/image\?url=[\w.%~-]+(?:&amp;|&)w=\d+(?:&amp;|&)q=\d+')
SWITCH = re.compile(r'href="([^"]+)">(FR|EN)</a>')
COMPONENTS = {
    'navigation': re.compile(r'<header class="fixed .*?</header>', re.S),
    'footer': re.compile(r'<footer\b.*?</footer>', re.S),
    'calculator': re.compile(r'<form class="space-y-5">.*?</form>', re.S),
}
CSP = """<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; media-src 'self'; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-src 'self'; worker-src 'none'; object-src 'none'">"""
CLIENT = '<link rel="stylesheet" href="/interface.css">\n<script defer src="/interface.js"></script>'
LAYOUT = '''<!DOCTYPE html>
<html lang="{{language}}">
<head>
<meta charset="utf-8">
''' + CSP + '''
{{head}}
''' + CLIENT + '''
</head>
<body class="inter_f9776da4-module__AyHehG__variable bg-[#FAFAFA] text-[#1e293b] antialiased overflow-x-hidden" style="font-family:var(--font-inter), &#x27;Inter&#x27;, sans-serif">
{{body}}
</body>
</html>
'''
FAQ = re.compile(r'<button class="w-full flex items-center justify-between gap-4 px-6 py-5 text-left">.*?<h3[^>]*>(.*?)</h3>.*?</button>', re.S)
ANSWER = ('<div hidden class="faq-answer" id="answer-{}">'
          '<div class="px-6 pb-5 pt-0"><div class="pl-9 border-l-2 border-[#1B5E20]/20">'
          '<p class="text-[#64748b] text-sm leading-relaxed">{}</p></div></div></div>')


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode('utf8'))


def records(name):
    path = ROOT / 'archive' / (name + '.jsonl')
    return [json.loads(row) for row in path.read_text(encoding='utf8').splitlines()]


def assets(observed, draft):
    files, images = {}, {}
    browser = {r['url']: r for r in records('representations') if r['mode'] == 'browser'}
    for url, entry in observed.items():
        if entry['status'] != 200:
            continue
        path = ROOT / entry['path']
        if entry['path'].startswith('site/') and path.suffix not in ('.js', '.html'):
            destination = '/' + entry['path'][5:].replace('_next/static/', 'static/')
        elif url.startswith(ORIGIN + '/_next/image?'):
            version = browser.get(url, entry if draft else None)
            if not version or version['status'] != 200:
                raise ValueError('Missing browser representation ' + url)
            path = ROOT / version['path']
            query = parse_qs(urlsplit(url).query)
            image = query['url'][0]
            if not image.startswith('/images/') or '..' in image:
                raise ValueError(image)
            ext = {'image/jpeg': '.jpg', 'image/webp': '.webp', 'image/png': '.png',
                   'image/avif': '.avif'}[version['mime']]
            destination = '/resized/' + query['w'][0] + image.rsplit('.', 1)[0] + ext
            images[url[len(ORIGIN):]] = destination
        else:
            continue
        if destination in files or '..' in destination.split('/'):
            raise ValueError('Asset path collision ' + destination)
        files[destination] = path
    return files, images


def translations(draft):
    switches = {}
    table = ROOT / 'docs/language-pairs.csv'
    if not draft or table.exists():
        with table.open(encoding='utf-8-sig') as fh:
            for row in csv.DictReader(fh):
                en, fr = row['en_path'], row['fr_path']
                if not (en and fr):
                    continue
                switches[en] = fr
                switches[fr] = en
                for alias in row.get('secondary_en', '').split():
                    switches[alias] = fr
                for alias in row.get('secondary_fr', '').split():
                    switches[alias] = en
    return switches


def remap(path, switches, pages):
    if path == ORIGIN or path.startswith(ORIGIN + '/'):
        path = path[len(ORIGIN):] or '/'
    if path in pages or not path.startswith('/'):
        return path
    if path == '/fr/free-cost-calculator':
        return '/fr#calculator'
    if path.startswith('/fr/emplacements/'):
        city, slug = path.rsplit('/location-', 1) if '/location-' in path else ('', '')
        english = switches.get('/fr/' + slug, '')
        fixed = city + '/location-' + english[1:]
        if fixed in pages:
            return fixed
    if path.startswith('/fr/') and path[3:] in switches:
        return switches[path[3:]]
    return path


def add_answers(original, text):
    """Decode the embedded Flight FAQ payload including UTF-8 byte-counted strings."""
    questions = [html.unescape(x) for x in FAQ.findall(text)]
    if not questions:
        return text
    raw = ''.join(json.loads(t)[1] for t in re.findall(
        r'self\.__next_f\.push\((\[1,.*?\])\)</script>', original, re.S))
    answers = []
    for pos in re.finditer(r'"faqs":(?=\[)', raw):
        group = json.JSONDecoder().raw_decode(raw[pos.end():])[0]
        if [x.get('question') for x in group] != questions:
            continue
        for pair in group:
            answer = pair['answer']
            if re.fullmatch(r'\$[a-f0-9]+', answer):
                record = re.search(r'(?<![0-9a-f])' + answer[1:] + r':T([0-9a-f]+),', raw)
                size = int(record[1], 16)
                answer = raw[record.end():].encode('utf8')[:size].decode('utf8')
            answers.append(answer)
        break
    if len(answers) != len(questions):
        raise ValueError('FAQ payload mismatch ' + str(questions))
    numbered = iter(enumerate(answers, 1))

    def expand(m):
        index, answer = next(numbered)
        return m[0] + ANSWER.format(index, html.escape(answer, quote=False))
    return FAQ.sub(expand, text)


def clean(original, route, images, switches, pages, draft):
    text = SCRIPT.sub(lambda m: m[0] if 'application/ld+json' in m[1] else '', original)
    text = re.sub(r'<link [^>]*as="script"[^>]*>|<meta name="next-size-adjust"[^>]*>|<!--.*?-->', '', text, flags=re.S)
    text = text.replace('/_next/static/', '/static/')

    def local(m):
        url = html.unescape(m[0])
        if url in images:
            return images[url]
        if draft:
            return parse_qs(urlsplit(url).query)['url'][0]
        raise ValueError('Unknown responsive image ' + url)

    text = IMAGE.sub(local, text)
    text = re.sub(r'(<a\b[^>]*?\shref=")([^"]+)"',
                  lambda m: m[1] + remap(m[2], switches, pages) + '"', text)
    if route in switches:
        text = SWITCH.sub(lambda m: 'href="' + switches[route] + '">' + m[2] + '</a>', text)
    # Restore the original skip link targets and provide a destination for the French calculator.
    if 'href="#main"' in text and 'id="main"' not in text:
        if '<main' in text:
            text = text.replace('<main', '<main id="main"', 1)
        else:
            text = text.replace('<section', '<section id="main"', 1)
    if route == '/fr':
        text = text.replace('<section class="py-16 bg-[#F0F4F1]">', '<section id="calculator" class="py-16 bg-[#F0F4F1]">', 1)
    # Permit price units to wrap at the slash on narrow product cards.
    text = re.sub(r'(<p class="mt-2 text-4xl font-bold">\$[^/<]+)/', r'\1<wbr>/', text)
    # Original motion components start invisible pending hydration. Keep the
    # final layout visible without JS and let the local UI animate entries.
    text = re.sub(r'style="opacity:0;transform:([^"]+)"', r'data-reveal="\1"', text)
    return add_answers(original, text)


def prettify(block):
    # Avoid changing whitespace in text passages or inline elements.
    return re.sub(r'(?=<(?:section|article|aside|h[1-6]|p|details|table|script)\b)', '\n', block)


def component(name, block, values):
    if name == 'navigation':
        values['switch'] = SWITCH.search(block)[1]
        block = SWITCH.sub(lambda m: 'href="{{switch}}">' + m[2] + '</a>', block)
    elif name == 'calculator':
        values['control_id'] = re.search(r'<select id="([^"]+)-unit"', block)[1]
        block = block.replace(values['control_id'] + '-', '{{control_id}}-')
    return block


def extract(output, draft=False):
    if output.exists():
        raise SystemExit('Choose a new project directory to protect your edits.')
    observed = {r['url']: r for r in records('responses')}
    files, images = assets(observed, draft)
    switches = translations(draft)
    pages = {url[len(ORIGIN):]: ROOT / r['path'] for url, r in observed.items()
             if r['path'].startswith('site/') and r['mime'] == 'text/html' and r['status'] == 200}
    redirects = {url[len(ORIGIN):]: [d['status'], d['redirect'][len(ORIGIN):]]
                 for url, d in sorted(observed.items())
                 if url.startswith(ORIGIN + '/') and d['status'] in (301, 302, 307, 308)
                 and d['redirect'].startswith(ORIGIN + '/')}
    out = output / 'public'
    put(out / 'redirects.json', json.dumps(redirects, ensure_ascii=False, indent=2) + '\n')
    for route in ('/404', '/fr/404'):
        r = observed.get(ORIGIN + route, observed[ORIGIN + '/404'] if draft else None)
        if not r or r['status'] != 404:
            raise ValueError('Error response expected for ' + route)
        # The French 404 initially ships an empty shell. In the live browser
        # it hydrates to the very same English screen rendered directly at /404.
        if route == '/fr/404':
            r = observed[ORIGIN + '/404']
        text = clean((ROOT / r['path']).read_text(encoding='utf8'), route, images, switches, pages, draft)
        text = text.replace('<head>', '<head>' + CSP).replace('</head>', CLIENT + '</head>')
        put(out / (route[1:] + '.html'), text)
    for destination, f in files.items():
        target = out / destination.lstrip('/')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, target)
    for ui in ('interface.js', 'interface.css'):
        shutil.copyfile(HERE / ui, out / ui)
    shutil.copyfile(HERE / 'project.py', output / 'project.py')
    if (HERE / 'PROJECT.md.in').is_file():
        shutil.copyfile(HERE / 'PROJECT.md.in', output / 'README.md')
    put(output / 'templates/layout.html', LAYOUT)
    templates, count = {}, Counter()
    french = '/embed/calculator?lang=fr'
    if not draft or ORIGIN + french in observed:
        pages[french] = ROOT / observed[ORIGIN + french]['path']
    for route, source in sorted(pages.items()):
        original = source.read_text(encoding='utf8')
        text = clean(original, route, images, switches, pages, draft)
        lang = re.search(r'<html lang="([^"]+)">', text)[1]
        head = re.search(r'<head>(.*?)</head>', text, re.S)[1].replace('<meta charSet="utf-8"/>', '')
        body = re.search(r'<body[^>]*>(.*?)</body>', text, re.S)[1]
        folder = route.lstrip('/')
        if route == french:
            lang, folder = 'fr-CA', '_variants/embed-fr'
        data = {'language': lang, 'components': {}, 'values': {}}
        if route == french:
            data['variant'] = 'embed-fr'
        for key, rx in COMPONENTS.items():
            blocks = rx.findall(body)
            if not blocks:
                continue
            if len(blocks) != 1:
                raise ValueError((route, key))
            block = component(key, blocks[0], data['values'])
            name = lang[:2] + '-' + key
            if name not in templates:
                templates[name] = block
                put(output / 'templates' / (name + '.html'), prettify(block))
            elif templates[name] != block:
                raise ValueError('Unexpected template variation ' + route + ' ' + key)
            data['components'][key] = name
            body = body.replace(blocks[0], '{{' + key + '}}', 1)
        p = output / 'pages' / folder
        put(p / 'head.html', head.replace('><', '>\n<'))
        put(p / 'body.html', prettify(body))
        put(p / 'page.json', json.dumps(data, ensure_ascii=False, indent=2) + '\n')
        count[lang] += 1
    print('Standalone sources', dict(count), len(templates) + 1, 'templates,', len(files), 'public assets')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--draft', action='store_true', help='Allow an incomplete archive during acquisition only')
    args = parser.parse_args()
    extract(args.directory, args.draft)
