#!/usr/bin/env python3
"""Build the editable Porta-Potty.ca project or preview it over loopback. Python 3.9+."""
import argparse
import json
import re
import shutil
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

HOME = Path(__file__).resolve().parent
TOKEN = re.compile(r'\{\{([a-zA-Z_0-9]+)\}\}')


def apply(template, fields):
    return TOKEN.sub(lambda m: fields[m[1]], template)


def build(output):
    if output.exists():
        raise SystemExit(f'Use a new export folder to protect existing edits: {output}')
    if output.resolve().is_relative_to((HOME / 'public').resolve()):
        raise SystemExit('Do not export inside public/')
    templates = {f.stem: f.read_text(encoding='utf8') for f in (HOME / 'templates').glob('*.html')}
    shutil.copytree(HOME / 'public', output)
    count = 0
    for spec in sorted((HOME / 'pages').rglob('page.json')):
        page = spec.parent
        settings = json.loads(spec.read_text(encoding='utf8'))
        components = {slot: apply(templates[name], settings['values'])
                      for slot, name in settings['components'].items()}
        body = apply((page / 'body.html').read_text(encoding='utf8'), components)
        head = (page / 'head.html').read_text(encoding='utf8')
        result = apply(templates['layout'], dict(settings, head=head, body=body))
        out = output / page.relative_to(HOME / 'pages') / 'index.html'
        if settings.get('variant') == 'embed-fr':
            out = output / 'embed/calculator-fr.html'
        if out.exists():
            raise ValueError(f'Page collides with a public asset: {out}')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(result.encode('utf8'))
        count += 1
    print(f'Built {count} pages in {output}', flush=True)


class Server(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True
    allow_reuse_address = True


def serve(root, port):
    if not (root / 'index.html').is_file():
        raise SystemExit('Build the site first.')
    redirects = json.loads((root / 'redirects.json').read_text(encoding='utf8'))

    class Handler(SimpleHTTPRequestHandler):
        disable_nagle_algorithm = True
        protocol_version = 'HTTP/1.1'
        extensions_map = {
            **SimpleHTTPRequestHandler.extensions_map,
            '.woff2': 'font/woff2', '.webp': 'image/webp', '.svg': 'image/svg+xml',
            '.js': 'text/javascript', '.webmanifest': 'application/manifest+json',
            '.mp4': 'video/mp4', '.html': 'text/html; charset=utf-8'
        }

        def __init__(self, *args):
            super().__init__(*args, directory=str(root))

        def log_message(self, *args):
            pass

        def end_headers(self):
            self.send_header('X-Robots-Tag', 'noindex, nofollow')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Cache-Control', 'no-cache')
            super().end_headers()

        def redirect(self, code, destination, query):
            # Redirect only to a local path, including when editing redirects.json.
            if not destination.startswith('/') or destination.startswith('//') or '\\' in destination:
                self.send_error(400)
                return
            if query and '?' not in destination:
                base, sep, frag = destination.partition('#')
                destination = base + '?' + query + sep + frag
            self.send_response(code)
            self.send_header('Location', destination)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def video(self, path):
            size = path.stat().st_size
            span = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range', ''))
            start, end = (int(span[1]), min(size - 1, int(span[2] or size - 1))) if span else (0, size - 1)
            if start > end:
                self.send_error(416)
                return
            self.send_response(206 if span else 200)
            self.send_header('Content-Type', 'video/mp4')
            self.send_header('Accept-Ranges', 'bytes')
            if span:
                self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.send_header('Content-Length', str(end - start + 1))
            self.end_headers()
            if self.command == 'GET':
                with path.open('rb') as fh:
                    fh.seek(start)
                    self.wfile.write(fh.read(end - start + 1))

        def send_head(self):
            u = urlsplit(self.path)
            decoded = unquote(u.path)
            if (u.netloc or u.scheme or '..' in decoded.split('/') or '\\' in decoded
                    or any(ord(c) < 32 for c in decoded)):
                self.send_error(400)
                return
            p = Path(self.translate_path(u.path))
            if not p.resolve().is_relative_to(root.resolve()):
                self.send_error(403)
                return
            if u.path == '/embed/calculator' and parse_qs(u.query).get('lang') == ['fr']:
                self.path = '/embed/calculator-fr.html'
                return super().send_head()
            if u.path in redirects:
                return self.redirect(*redirects[u.path], u.query)
            if (u.path == '/index.html' or not p.exists()
                    or (p.is_dir() and not (p / 'index.html').is_file())):
                missing = root / ('fr/404.html' if u.path.startswith('/fr/') else '404.html')
                self.send_response(404)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(missing.stat().st_size))
                self.end_headers()
                return missing.open('rb')
            if p.is_dir():
                if u.path != '/' and u.path.endswith('/'):
                    return self.redirect(308, u.path.rstrip('/'), u.query)
                self.path = u.path.rstrip('/') + '/index.html'
            elif p.suffix == '.mp4':
                return self.video(p)
            return super().send_head()

        def do_POST(self):
            self.send_error(405, 'Offline preview. No data is accepted.')

        def handle(self):
            try:
                super().handle()
            except (ConnectionResetError, BrokenPipeError):
                pass  # The browser left during a download.

    with Server(('127.0.0.1', port), Handler) as server:
        print(f'Preview at http://127.0.0.1:{server.server_port}/ (Ctrl+C to stop)', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'serve', 'preview'))
    parser.add_argument('folder', nargs='?', type=Path, default=HOME / 'dist')
    parser.add_argument('--port', type=int, default=8796)
    args = parser.parse_args()
    if args.action == 'build':
        build(args.folder)
    elif args.action == 'serve':
        serve(args.folder, args.port)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'export'
            build(folder)
            serve(folder, args.port)
