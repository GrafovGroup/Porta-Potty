#!/usr/bin/env python3
"""Check both Formspree integrations using synthetic requests and local files only."""
import argparse
import asyncio
import json
import mimetypes
import re
import subprocess
import sys
from collections import Counter
from email import policy
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.async_api import async_playwright

WEBSITE = Path(__file__).resolve().parents[1]
HOST = 'https://porta-potty.ca'
WWW = 'https://www.porta-potty.ca'
ACTION = 'https://formspree.io/f/xnpvbend'
CONTACT = ('/contact', '/fr/contact')
EXAMPLE = {'name': 'Example Zoë', 'phone': '(416) 555-0100', 'email': 'visitor@example.invalid',
           'city': 'Montréal, QC', 'quantity': '3', 'message': 'Synthetic test only — été.'}
LANG = {'/contact': 'en', '/fr/contact': 'fr'}


def check_pages(export, results):
    for path in sorted(export.rglob('*.html')):
        text = path.read_text(encoding='utf8')
        expected = '/' + path.parent.relative_to(export).as_posix() in CONTACT and path.name == 'index.html'
        dest = ACTION if expected else "'none'"
        policy_text = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', text)[1]
        assert 'connect-src ' + dest + ';' in policy_text and 'form-action ' + dest + ';' in policy_text, path
        assert (ACTION in text) == expected, path
        if expected:
            assert text.count('action="' + ACTION + '"') == 1
            results['contact_pages'] += 1
        results['static_CSP_checks'] += 1
    assert results['contact_pages'] == 2


def multipart(request):
    ctype = request.headers['content-type']
    assert ctype.startswith('multipart/form-data; boundary=')
    message = BytesParser(policy=policy.default).parsebytes(
        ('Content-Type: ' + ctype + '\r\n\r\n').encode() + request.post_data_buffer)
    fields = {}
    for part in message.iter_parts():
        key = part.get_param('name', header='content-disposition')
        assert key and key not in fields
        fields[key] = part.get_payload(decode=True).decode('utf8')
    return fields


async def exercise(browser, export, local, results, width, path, javascript):
    language = LANG[path]
    french = language == 'fr'
    origin = WWW if width == 390 else HOST
    context = await browser.new_context(
        viewport={'width': width, 'height': 844 if width == 390 else 960},
        locale=language + '-CA', has_touch=width == 390, is_mobile=width == 390,
        reduced_motion='reduce', java_script_enabled=javascript, service_workers='block')
    requests = []
    problems = []
    pending = asyncio.Event()
    release = asyncio.Event()
    mode = 'reject'
    headers = {'Access-Control-Allow-Origin': origin}

    async def guard(route):
        r = route.request
        # Loopback GETs are the only network operations this test ever permits.
        if r.url.startswith(local + '/') and r.method == 'GET':
            return await route.continue_()
        if r.url.startswith(origin + '/') and r.method == 'GET':
            name = unquote(urlsplit(r.url).path)
            file = (export / name.lstrip('/')).resolve()
            if file.is_dir():
                file = file / 'index.html'
            if file.is_file() and file.is_relative_to(export):
                mime = mimetypes.guess_type(str(file))[0] or 'application/octet-stream'
                if mime == 'text/html':
                    mime += '; charset=utf-8'
                return await route.fulfill(path=file, content_type=mime)
        if r.url != ACTION or r.method != 'POST' or mode == 'reject':
            problems.append(['Unexpected browser request', r.method, r.url])
            return await route.abort()
        try:
            requests.append((r, multipart(r)))
        except Exception as exc:
            problems.append(['Malformed multipart data', str(exc)])
            return await route.abort()
        if mode == 'network':
            return await route.abort('failed')
        if mode == 'timeout':
            await asyncio.sleep(.4)
            return await route.abort('timedout')
        if mode == 'delayed':
            pending.set()
            await asyncio.wait_for(release.wait(), timeout=6)
        if mode == 'native':
            return await route.fulfill(body='Mock acknowledgement', content_type='text/html')
        if mode == 'empty':
            return await route.fulfill(status=204, headers=headers, body='')
        if mode in ('invalid_json', 'gateway'):
            return await route.fulfill(status=200 if mode == 'invalid_json' else 503,
                                       headers=headers, content_type='text/html', body='Outage')
        code, payload = {
            'delayed': (200, {'ok': True, 'next': 'https://ignored.invalid/'}),
            'field': (422, {'errors': [{'field': 'email', 'message': '<em>test</em>'}]}),
            'general': (400, {'error': 'unexpected'}),
            'throttled': (429, {'errors': [{'message': 'slow down'}]}),
            'negative': (200, {'ok': False}),
        }[mode]
        return await route.fulfill(status=code, headers=headers, json=payload)

    await context.route('**/*', guard)
    page = await context.new_page()
    page.set_default_timeout(6500)
    page.on('pageerror', lambda e: problems.append(['Script error', str(e)]))
    page.on('response', lambda r: problems.append(['Resource missing', r.url])
            if r.status >= 400 and r.url != ACTION else None)
    # Shorten only the request deadline in the simulated timeout case.
    await page.add_init_script("""{
        const timer = window.setTimeout.bind(window);
        window.setTimeout = (fn, delay, ...args) =>
          timer(fn, window.mockDeadline && delay === 20000 ? 60 : delay, ...args);
    }""")
    form = page.locator('#quote-form')
    status = page.locator('#quote-status')
    button = form.locator('[type=submit]')
    alert = page.locator('#quote-error')

    async def load(site):
        response = await page.goto(site + path + '?unused=synthetic')
        assert response.status == 200
        if site == local:
            csp = response.headers['content-security-policy']
            assert "form-action 'none'" in csp and "connect-src 'none'" in csp
        assert await form.get_attribute('action') == ACTION
        assert (await form.get_attribute('method')).lower() == 'post'
        assert await page.locator('a[href="tel:+18555476889"]').count() > 0
        assert await page.locator('a[href="mailto:info@porta-potty.ca"]').count() > 0
        assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        assert await form.evaluate('f => f.noValidate') is javascript
        results['document_loads'] += 1

    async def fill(fields=EXAMPLE):
        for name, value in fields.items():
            await form.locator(f'[name="{name}"]').fill(value)

    async def submit():
        await form.evaluate('f => f.requestSubmit()')

    def verify(data, phone, quantity='3'):
        assert data['subject'] == 'Porta-Potty.ca — ' + ('Demande de soumission' if french else 'Quote request')
        expected = dict(EXAMPLE, subject=data['subject'], page=path, source=HOST + path,
                        locale=language, _gotcha='', phone=phone)
        expected['quantity'] = quantity
        assert data == expected, (data, expected)
        results['matched_multipart_requests'] += 1

    try:
        await load(local)
        await fill()
        await submit()
        if javascript:
            assert await status.get_attribute('data-state') == 'preview'
            assert ('Aperçu' if french else 'Preview') in await status.inner_text()
            assert await page.evaluate('document.activeElement.id') == 'quote-status'
        else:
            await page.wait_for_timeout(100)
        assert page.url.startswith(local + path) and not requests and not problems, problems
        results['preview_delivery_blocked'] += 1
        if javascript:
            await page.goto(local + path + '#rental?unit=heated&city=toronto&quantity=4&rush=1')
            await page.locator('#rental-selection').wait_for()
            assert page.url == local + path
            await fill({key: EXAMPLE[key] for key in ('name', 'email', 'phone', 'message')})
            await submit()
            assert await status.get_attribute('data-state') == 'preview'
            assert await form.locator('[name=city]').input_value() == 'Toronto, ON'
            assert await form.locator('[name=quantity]').input_value() == '4'
            assert not requests and not problems, problems
            results['preview_selection_delivery_blocked'] += 1
            results['document_loads'] += 1

        await load(origin)
        if not javascript:
            await submit()
            assert await page.evaluate('document.activeElement.id') == 'contact-name'
            assert not requests
            await fill()
            mode = 'native'
            await submit()
            await page.wait_for_url(ACTION)
            assert await page.locator('body').inner_text() == 'Mock acknowledgement'
            assert len(requests) == 1
            verify(requests[0][1], EXAMPLE['phone'])
            results['native_fallback_mocks'] += 1
            return

        if width == 390:
            menu = page.locator('button[aria-controls=mobile-menu]')
            assert await menu.get_attribute('aria-label') == ('Ouvrir le menu' if french else 'Open menu')
            await menu.tap()
            assert await menu.get_attribute('aria-label') == ('Fermer le menu' if french else 'Close menu')
            await page.keyboard.press('Escape')
            assert not await page.locator('#mobile-menu').is_visible()
            results['localized_menu_checks'] += 1

        original = await button.inner_text()
        await submit()
        assert await form.locator('[aria-invalid="true"]').count() == 5
        assert await page.evaluate('document.activeElement.id') == 'contact-name'
        await fill(dict(EXAMPLE, email='invalid', phone='123', quantity='0', message='short'))
        await submit()
        assert await form.locator('[aria-invalid="true"]').count() == 4
        assert await page.evaluate('document.activeElement.id') == 'contact-phone'
        await fill({'quantity': '1.5'})
        await submit()
        assert await page.locator('#contact-quantity-error').is_visible()
        await fill()
        assert await form.locator('[aria-invalid="true"]').count() == 0
        await form.evaluate("f => f.elements.namedItem('_gotcha').value = 'bot'")
        await submit()
        assert await alert.is_visible()
        await form.evaluate("f => f.elements.namedItem('_gotcha').value = ''")
        assert not requests and not problems, problems
        results['local_validation_cases'] += 3
        results['honeypot_rejections'] += 1

        for mode in ('field', 'general', 'throttled', 'gateway', 'negative', 'invalid_json', 'network', 'timeout'):
            initial = len(requests)
            await page.evaluate('v => { window.mockDeadline = v; }', mode == 'timeout')
            await submit()
            await page.locator('#quote-form[aria-busy=false]').wait_for()
            assert len(requests) == initial + 1, (mode, problems)
            assert await button.is_enabled() and await button.inner_text() == original
            assert await alert.is_visible() and not await status.inner_text()
            assert await page.locator('#contact-name').input_value() == EXAMPLE['name']
            assert await page.locator('#contact-message').input_value() == EXAMPLE['message']
            active = await page.evaluate('document.activeElement.id')
            assert active == ('contact-email' if mode == 'field' else 'quote-error'), (mode, active)
            if mode == 'field':
                assert await page.locator('#contact-email').get_attribute('aria-describedby') == 'contact-email-error'
                assert not await page.locator('#contact-email-error em').count()
            if mode == 'throttled':
                assert ('Trop de demandes' if french else 'Too many') in await alert.inner_text()
            if mode in ('invalid_json', 'network', 'timeout'):
                assert ('confirmer' if french else 'confirm') in await alert.inner_text()
            verify(requests[-1][1], '+14165550100')
            results['handled_' + mode] += 1
        await page.evaluate('window.mockDeadline = false')
        await fill({'phone': '1 416 555 0100'})
        mode = 'delayed'
        count = len(requests)
        await submit()
        await asyncio.wait_for(pending.wait(), timeout=5)
        assert await button.is_disabled() and await form.get_attribute('aria-busy') == 'true'
        assert ('Envoi' if french else 'Sending') in await button.inner_text()
        assert await page.locator('#contact-email').evaluate('e => e.readOnly')
        await submit()
        release.set()
        await page.locator('#quote-status[data-state=success]').wait_for()
        await submit()
        assert len(requests) == count + 1
        assert await form.is_hidden()
        assert await page.locator('#contact-message').input_value() == ''
        assert await page.evaluate('document.activeElement.id') == 'quote-status'
        assert ('Merci' if french else 'Thank you') in await status.inner_text()
        assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        assert page.url.startswith(origin + path)
        assert requests[-1][0].headers['accept'] == 'application/json'
        verify(requests[-1][1], '+14165550100')
        results['duplicate_submit_guards'] += 1
        results['mock_success_200'] += 1

        mode = 'empty'
        await load(origin)
        await fill(dict(EXAMPLE, phone='+33 1 23 45 67 89', quantity=''))
        await button.click()
        await page.locator('#quote-status[data-state=success]').wait_for()
        verify(requests[-1][1], '+33123456789', quantity='')
        results['mock_success_204'] += 1
        assert not await page.evaluate('localStorage.length + sessionStorage.length')
        assert not await context.cookies()
    finally:
        release.set()
        await context.close()
        if problems:
            raise AssertionError(problems)


async def run(export, local):
    results = Counter()
    check_pages(export, results)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel='chrome', headless=True, args=[
            '--disable-background-networking', '--proxy-server=http://127.0.0.1:1',
            '--proxy-bypass-list=127.0.0.1', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        for width in (1440, 390):
            for path in CONTACT:
                await exercise(browser, export, local, results, width, path, True)
                await exercise(browser, export, local, results, width, path, False)
        print(json.dumps({'browser': browser.version, 'widths': [1440, 390], 'real_submissions': 0,
                          'errors': 0, **results}, indent=2, sort_keys=True), flush=True)
        try:
            await asyncio.wait_for(browser.close(), timeout=8)
        except asyncio.TimeoutError:
            print('Chrome shutdown acknowledgement timed out after all contexts closed.', file=sys.stderr)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path, help='Fresh static export directory')
    parser.add_argument('--port', type=int, default=8942, help='Unused test port on 127.0.0.1')
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit('Testing requires Python assertions.')
    with subprocess.Popen([sys.executable, str(WEBSITE / 'project.py'), 'serve', str(args.export.resolve()),
                           '--port', str(args.port)], stdout=subprocess.PIPE, text=True) as server:
        try:
            base = 'http://127.0.0.1:' + str(args.port)
            if base not in server.stdout.readline():
                raise RuntimeError('Could not start local test server.')
            asyncio.run(run(args.export.resolve(), base))
        finally:
            server.terminate()
