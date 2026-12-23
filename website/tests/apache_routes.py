#!/usr/bin/env python3
"""Test the production .htaccess on loopback Apache only. No DNS or provider calls."""
import argparse
import json
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from http.client import HTTPConnection, HTTPSConnection
from pathlib import Path
from unittest.mock import patch

import urls

SITE = Path(__file__).resolve().parents[1]
DOMAIN = 'porta-potty.ca'
ORIGIN = 'https://' + DOMAIN
LOOP = '127.0.0.1'


def ports():
    with socket.socket() as a, socket.socket() as b:
        a.bind((LOOP, 0))
        b.bind((LOOP, 0))
        return a.getsockname()[1], b.getsockname()[1]


def apache(args, temp, root, plain, tls):
    # This one-day certificate is only for the isolated local test process.
    subprocess.run(['openssl', 'req', '-newkey', 'rsa:2048', '-nodes', '-x509', '-days', '1',
                    '-keyout', 'loop.key', '-out', 'loop.crt', '-subj', '/CN=' + DOMAIN,
                    '-addext', 'subjectAltName=IP:' + LOOP + ',DNS:' + DOMAIN],
                   cwd=temp, check=True, stderr=subprocess.PIPE)
    modules = ['mpm_prefork', 'unixd', 'authz_core', 'dir', 'mime', 'headers', 'rewrite', 'ssl']
    loads = '\n'.join(f'LoadModule {m}_module "{args.modules}/mod_{m}.so"' for m in modules)
    conf = temp / 'loop.conf'
    conf.write_text(f"""ServerRoot "{temp}"
{loads}
ServerName {DOMAIN}
Listen {LOOP}:{plain}
Listen {LOOP}:{tls} https
ErrorLog "{temp}/error.log"
PidFile "{temp}/httpd.pid"
DefaultRuntimeDir "{temp}"
Mutex file:{temp}
TypesConfig "{args.mime}"
DocumentRoot "{root}"
<Directory "{root}">
    AllowOverride All
    Options FollowSymLinks
    Require all granted
</Directory>
# Test-only exclusion expected by the common local route suite.
Header always set X-Robots-Tag "noindex, nofollow"
MaxKeepAliveRequests 10000
<VirtualHost {LOOP}:{tls}>
    ServerName {DOMAIN}
    ServerAlias www.{DOMAIN}
    SSLEngine on
    SSLCertificateFile "{temp}/loop.crt"
    SSLCertificateKeyFile "{temp}/loop.key"
</VirtualHost>
""", encoding='utf-8')
    return [args.httpd, '-f', str(conf), '-X']


def tests(args, root, counts, files, repairs, plain, tls, cert):
    context = ssl.create_default_context(cafile=str(cert))

    class LocalHTTPS(HTTPSConnection):
        def __init__(self, host, port, **kwargs):
            urls.check(host == LOOP and port == tls, 'Loopback required')
            super().__init__(LOOP, tls, context=context, **kwargs)

        def request(self, method, path, *args, **kwargs):
            kwargs.setdefault('headers', {}).setdefault('Host', DOMAIN)
            super().request(method, path, *args, **kwargs)

        def getresponse(self):
            response = super().getresponse()
            location = response.getheader('Location')
            if location:
                urls.check(location.startswith(ORIGIN + '/'), 'Non-canonical redirect', location)
                # The shared tests compare relative Location values. Check the full origin first.
                response.headers.replace_header('Location', location[len(ORIGIN):])
            return response

    probe = LocalHTTPS(LOOP, tls, timeout=10)
    for path, code in [('/', 200), ('/fr', 200), ('/fr/', 308),
                       ('/fr/free-cost-calculator?x=1', 301), ('/fr/missing-page', 404),
                       ('/embed/calculator?lang=fr', 200), ('/redirects.json', 404),
                       ('/_next/image?url=%2Fimages%2Fhero.jpg&w=640&q=75', 301)]:
        probe.request('GET', path)
        res = probe.getresponse()
        data = res.read()
        urls.check(res.status == code, path, res.status, res.getheader('Location'))
        if path == '/fr/missing-page':
            urls.check(data == (root / 'fr/404.html').read_bytes(), 'French 404 document')
        if path == '/fr/free-cost-calculator?x=1':
            urls.check(res.getheader('Location') == '/fr?x=1#calculator', 'Fragment was lost', res.getheader('Location'))
    probe.close()
    query = '/contact?qty=2&city=toronto'
    for client, host in [(HTTPConnection(LOOP, plain), DOMAIN),
                         (HTTPConnection(LOOP, plain), 'www.' + DOMAIN),
                         (LocalHTTPS(LOOP, tls), 'www.' + DOMAIN)]:
        client.request('GET', query, headers={'Host': host})
        res = client.getresponse()
        res.read()
        target = ('' if isinstance(client, LocalHTTPS) else ORIGIN) + query
        urls.check(res.status == 301 and res.getheader('Location') == target, host, 'Origin redirect')
        client.close()
    counts['origin_redirects'] = 3
    for path, mime in [('/manifest.webmanifest', 'application/manifest+json'),
                       ('/brand-logo.svg', 'image/svg+xml'), ('/interface.js', 'application/javascript'),
                       ('/sitemap.xml', 'application/xml'), ('/contact', 'text/html'),
                       ('/fr/contact', 'text/html'), ('/embed/calculator', 'text/html')]:
        probe.request('GET', path)
        res = probe.getresponse()
        res.read()
        urls.check(res.status == 200 and res.headers.get_content_type() == mime, 'MIME', path)
        if mime == 'text/html':
            csp = res.getheader('Content-Security-Policy', '')
            for directive in ('form-action', 'connect-src'):
                urls.check(directive + ' https://formspree.io/f/xnpvbend' in csp, 'CSP', directive)
            urls.check('frame-ancestors' not in csp and not res.getheader('X-Frame-Options'), 'Widget blocked')
    probe.request('GET', '/videos/hero.mp4', headers={'Range': 'bytes=0-255'})
    res = probe.getresponse()
    with (root / 'videos/hero.mp4').open('rb') as video:
        urls.check(res.status == 206 and res.read() == video.read(256), 'Video range')
    counts['video_range'] = 1
    probe.close()
    with patch.object(urls, 'HTTPConnection', LocalHTTPS):
        counts.update(urls.http_checks(args.archive, root, tls, files, repairs))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('export', type=Path, nargs='?', default=SITE / 'dist')
    cli.add_argument('--archive', type=Path, default=SITE.parent)
    cli.add_argument('--httpd', default='/usr/sbin/httpd')
    cli.add_argument('--modules', type=Path, default=Path('/usr/libexec/apache2'))
    cli.add_argument('--mime', type=Path, default=Path('/etc/apache2/mime.types'))
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as stage:
        temp = Path(stage).resolve()
        root = temp / 'web'
        shutil.copytree(args.export, root)
        subprocess.run([sys.executable, '-B', SITE / 'deploy/apache.py', root, temp / 'config'],
                       check=True, stdout=sys.stderr)
        rules = temp / 'config/.htaccess'
        if (root / '.htaccess').exists():
            urls.check(rules.read_bytes() == (root / '.htaccess').read_bytes(), 'Packaged rules changed')
        else:
            shutil.copyfile(rules, root / '.htaccess')
        plain, tls = ports()
        cmd = apache(args, temp, root, plain, tls)
        subprocess.run(cmd + ['-t'], check=True)
        counts, files, repairs = urls.compare(args.archive, root)
        with subprocess.Popen(cmd) as server:
            try:
                for _ in range(100):
                    if server.poll() is not None:
                        raise RuntimeError('Test Apache stopped')
                    try:
                        with socket.create_connection((LOOP, plain), timeout=1):
                            break
                    except OSError:
                        time.sleep(.05)
                tests(args, root, counts, files, repairs, plain, tls, temp / 'loop.crt')
                print(json.dumps(counts, indent=2, sort_keys=True))
            except Exception:
                if (temp / 'error.log').is_file():
                    print((temp / 'error.log').read_text()[-2000:], file=sys.stderr)
                raise
            finally:
                server.terminate()


if __name__ == '__main__':
    main()
