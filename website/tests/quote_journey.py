#!/usr/bin/env python3
"""Verify catalogue and estimator handoff in Chrome with every HTTP request intercepted."""
import argparse
import asyncio
import json
import mimetypes
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.async_api import async_playwright

from quote import ACTION, CONTACT, EXAMPLE, HOST, multipart

PRODUCTS = {
    'standard': ('standard-portable-toilet', 'toilette-portative-standard'),
    'deluxe': ('deluxe-flushable-unit', 'unite-luxe-chasse-eau'),
    'accessible': ('wheelchair-accessible-unit', 'unite-accessible-fauteuil-roulant'),
    'trailer': ('luxury-restroom-trailer', 'remorque-toilettes-luxe'),
    'construction': ('construction-portable-toilet', 'toilette-portative-chantier'),
    'heated': ('heated-winter-portable-toilet', 'toilette-portative-chauffee-hiver'),
    'handwash': ('hand-wash-station', 'station-lavage-mains'),
    'event': ('event-portable-toilet', 'toilette-portative-evenementielle'),
    'septic': ('septic-pumping-service', 'service-pompage-septique'),
}
WIDTHS = (1440, 390, 320)


def catalogue(root):
    cities = sorted(path.name for path in (root / 'locations').iterdir() if path.is_dir())
    assert len(cities) == 48
    expected = {}
    for city in cities:
        expected['/' + city] = expected['/fr/' + city] = {'city': city}
        for token, (en, fr) in PRODUCTS.items():
            expected['/locations/' + city + '/' + en + '-rental'] = {'unit': token, 'city': city}
            expected['/fr/emplacements/' + city + '/location-' + en] = {'unit': token, 'city': city}
    for token, (en, fr) in PRODUCTS.items():
        expected['/' + en] = expected['/fr/' + fr] = expected['/fr/' + en] = {'unit': token}
    for en, fr, choice in [
        ('accessible-portable-toilet', 'toilette-portative-accessible', {'unit': 'accessible'}),
        ('construction-toilet-rental', 'location-toilette-chantier', {'unit': 'construction'}),
        ('event-portable-toilet-rental', 'location-toilette-portative-evenement', {'unit': 'event'}),
        ('heated-portable-toilet-rental', 'location-toilette-portative-chauffee', {'unit': 'heated'}),
        ('luxury-restroom-trailer-rental', 'location-remorque-toilettes-luxe', {'unit': 'trailer'}),
        ('restroom-trailer-rental', 'location-remorque-sanitaire', {'unit': 'trailer'}),
        ('portable-hand-wash-station-rental', 'location-station-lavage-mains', {'unit': 'handwash'}),
        ('same-day-porta-potty-rental', 'location-toilette-portative-jour-meme', {'rush': '1'}),
        ('monthly-porta-potty-rental-cost', 'cout-mensuel-toilette-portative', {'duration': 'month'}),
        ('porta-potty-rental-cost-per-day', 'cout-toilette-portative-par-jour', {'duration': 'day'}),
    ]:
        expected['/' + en] = expected['/fr/' + fr] = choice
    for path in expected:
        html = (root / path[1:] / 'index.html').read_text(encoding='utf8')
        link = CONTACT[path.startswith('/fr/')]
        assert 'href="' + link + '"' in html and 'src="/quote-journey.js"' in html, path
    return expected


def calculators(root):
    paths = []
    for name in root.rglob('*.html'):
        if 'type="range"' in name.read_text(encoding='utf8'):
            path = '/' + name.relative_to(root).as_posix().removesuffix('index.html')
            if path == '/embed/calculator-fr.html':
                path = '/embed/calculator?lang=fr'
            paths.append(path.rstrip('/') or '/')
    assert len(paths) >= 19
    return sorted(paths + ['/embed/calculator?lang=en'])


async def check_routes(page, paths):
    # Verify each routing decision in one DOM. Real navigations are tested below.
    for pos in range(0, len(paths), 40):
        sample = list(paths)[pos:pos + 40]
        found = await page.evaluate("""routes => {
            const source = location.href;
            const link = document.createElement('a');
            document.body.append(link);
            const results = {};
            link.addEventListener('click', event => {
              event.preventDefault();
              const params = link.hash.split('?')[1];
              results[location.pathname] = Object.fromEntries(new URLSearchParams(params));
            });
            for (const route of routes) {
              history.replaceState(null, '', route);
              link.href = route.startsWith('/fr/') ? '/fr/contact' : '/contact';
              link.click();
            }
            link.remove();
            history.replaceState(null, '', source);
            return results;
        }""", sample)
        for path in sample:
            assert found[path] == paths[path], (path, found[path], paths[path])


async def exercise(browser, export, width, shots, counts):
    mobile = width < 768
    context = await browser.new_context(viewport={'width': width, 'height': 844 if mobile else 960},
                                        is_mobile=mobile, has_touch=mobile, reduced_motion='reduce',
                                        service_workers='block')
    posts = []
    problems = []
    mode = 'block'
    hold = asyncio.Event()
    started = asyncio.Event()

    async def guard(route):
        req = route.request
        if req.url.startswith(HOST + '/') and req.method == 'GET':
            url = urlsplit(req.url)
            path = unquote(url.path)
            if path == '/embed/calculator' and url.query == 'lang=fr':
                path = '/embed/calculator-fr.html'
            file = (export / path.lstrip('/')).resolve()
            if file.is_dir():
                file = file / 'index.html'
            if file.is_file() and file.is_relative_to(export):
                mime = mimetypes.guess_type(str(file))[0] or 'application/octet-stream'
                if mime == 'text/html':
                    mime += '; charset=utf-8'
                return await route.fulfill(path=file, content_type=mime)
        if req.url == ACTION and req.method == 'POST' and mode != 'block':
            posts.append(multipart(req))
            if mode == 'error':
                started.set()
                await asyncio.wait_for(hold.wait(), 8)
                return await route.fulfill(status=422, headers={'Access-Control-Allow-Origin': HOST},
                                           json={'errors': [{'field': 'city'}]})
            return await route.fulfill(status=200, headers={'Access-Control-Allow-Origin': HOST}, json={'ok': True})
        problems.append((req.method, req.url))
        return await route.abort()

    await context.route('**/*', guard)
    page = await context.new_page()
    page.set_default_timeout(4500)
    page.on('pageerror', lambda error: problems.append(str(error)))
    form = page.locator('#quote-form')
    section = page.locator('#rental-selection')
    unit = page.locator('#rental-unit')
    term = page.locator('#rental-duration')
    city = page.locator('#contact-city')
    quantity = page.locator('#contact-quantity')
    rush = page.locator('#rental-rush')
    remote = page.locator('#rental-remote')
    remove = page.locator('#rental-remove')

    async def navigate(link, fr):
        dest = CONTACT[fr]
        assert await link.get_attribute('href') == dest
        await link.evaluate('e => e.scrollIntoView({block:"center", behavior:"instant"})')
        if mobile:
            await link.tap()
        else:
            await link.click()
        await section.wait_for()
        assert page.url == HOST + dest, page.url
        assert await page.locator('link[rel=canonical]').get_attribute('href') == HOST + dest
        assert await form.get_attribute('action') == ACTION
        assert await page.evaluate('document.activeElement.id') == 'rental-selection'
        assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        assert await form.locator('[name=quantity]').count() == await form.locator('[name=city]').count() == 1
        assert await section.evaluate('f => f.getBoundingClientRect().top >= 75'), await section.bounding_box()
        counts['real_navigations_to_selection'] += 1

    async def check_choices(product='', duration='', qty='', local='', today=False, distant=False):
        for control, key in [(unit, product), (term, duration)]:
            assert await control.evaluate("c => c.selectedOptions[0].dataset.token || ''") == key
        assert await quantity.input_value() == qty and await city.input_value() == local
        assert await rush.is_checked() == today and await remote.is_checked() == distant
        counts['selection_checks'] += 1

    async def screenshot(name):
        if shots:
            await page.evaluate('document.fonts.ready')
            await page.screenshot(path=shots / f'{name}-{width}.png', animations='disabled')

    try:
        if width == WIDTHS[0]:
            await page.goto(HOST + '/toronto')
            paths = catalogue(export)
            await check_routes(page, paths)
            counts['catalogue_path_checks'] += len(paths)
            for bad in ['unit=unknown', 'city=example', 'quantity=0', 'quantity=51', 'quantity=-12',
                        'duration=year', 'rush=true', 'remote=0', 'unit=event&unit=septic',
                        'unit=trailer&email=bad', '__proto__=x', 'city=' + 'x' * 150]:
                await page.goto(HOST + '/toronto')
                await page.goto(HOST + '/contact#rental?' + bad)
                assert page.url == HOST + '/contact' and await section.count() == 0
                counts['rejected_invalid_fragments'] += 1
        if width != 320:
            await page.goto(HOST + '/')
            await page.locator('main a[href="/contact"]').first.click()
            await form.wait_for()
            assert page.url == HOST + '/contact' and await section.count() == 0
            counts['untouched_estimator_general_links'] += 1
            for path in calculators(export):
                fr = path == '/fr' or path.startswith('/fr/') or path.endswith('=fr')
                await page.goto(HOST + path)
                estimate = page.locator('form:has(input[type=range])')
                await estimate.locator('select[id$="-unit"]').select_option('trailer')
                await estimate.locator('select[id$="-duration"]').select_option('multi-month')
                await estimate.locator('input[type=range]').fill('50')
                for box in await estimate.locator('input[type=checkbox]').all():
                    await box.evaluate('e => e.scrollIntoView({block:"center", behavior:"instant"})')
                    await box.check()
                await navigate(estimate.locator('a[href]'), fr)
                await check_choices('trailer', 'multi-month', '50', '', True, True)
                counts['calculator_ctas'] += 1
            if mobile:
                await page.goto(HOST + '/fr')
                await page.locator('select[id$="-unit"]').select_option('heated')
                await page.locator('input[type=range]').fill('9')
                await page.evaluate("scrollTo({top: 960, behavior:'instant'})")
                await navigate(page.locator('body > .fixed.bottom-0 a[href="/fr/contact"]'), True)
                await check_choices('heated', 'month', '9')
                counts['sticky_quote_button'] += 1
            await page.goto(HOST + '/')
            await page.locator('select[id$="-unit"]').select_option('handwash')
            await page.locator('input[type=range]').fill('7')
            if mobile:
                await page.locator('header button[aria-controls=mobile-menu]').tap()
                link = page.locator('#mobile-menu a[href="/contact"]').last
            else:
                link = page.locator('header a[data-cta=primary][href="/contact"]')
            await navigate(link, False)
            await check_choices('handwash', 'month', '7')
            await city.fill('Example private location')
            await quantity.fill('13')
            await rush.check()
            await term.select_option(index=1)
            await page.locator('#contact-name').fill('Example Private')
            if mobile:
                await page.locator('header button[aria-controls=mobile-menu]').tap()
                language = page.locator('#mobile-menu a[href="/fr/contact"]')
            else:
                language = page.locator('header a[href="/fr/contact"]')
            # Observe the exact outbound href during activation, before the destination
            # strips the fragment. Cancel once to keep the source form intact.
            outgoing = await language.evaluate("""link => {
                let target;
                link.addEventListener('click', event => {
                  event.preventDefault();
                  target = link.getAttribute('href');
                }, {once: true});
                link.click();
                return target;
            }""")
            assert outgoing == '/fr/contact#rental?unit=handwash&duration=day&rush=1'
            if mobile and not await language.is_visible():
                await page.locator('header button[aria-controls=mobile-menu]').tap()
            await navigate(language, True)
            await check_choices('handwash', 'day', today=True)
            assert not await page.locator('#contact-name').input_value()
            await remove.click()
            assert await section.count() == 0
            assert await page.evaluate('document.activeElement.id') == 'contact-name'
            await page.goto(HOST + '/fr')
            await navigate(page.locator('form:has(input[type=range]) a[href]'), True)
            await check_choices('standard', 'month', '1')
            await remove.click()
            assert not await quantity.input_value()
            counts['calculator_default_clear'] += 1
            counts['language_handoff_without_private_fields'] += 1
        for fr in (False, True):
            src = ('/fr/emplacements/montreal/location-wheelchair-accessible-unit' if fr else
                   '/locations/montreal/wheelchair-accessible-unit-rental')
            await page.goto(HOST + src)
            await navigate(page.locator('main a[href="' + CONTACT[fr] + '"]').first, fr)
            await check_choices('accessible', local='Montréal, QC' if fr else 'Montreal, QC')
            if width == 1440:
                await navigate(page.locator('header a[href="' + CONTACT[not fr] + '"]'), not fr)
                await check_choices('accessible', local='Montreal, QC' if fr else 'Montréal, QC')
                await navigate(page.locator('header a[href="' + CONTACT[fr] + '"]'), fr)
                counts['city_translation_round_trips'] += 1
            await term.select_option(index=3)
            await quantity.fill('4')
            await rush.check()
            await screenshot('fr' if fr else 'en')
            await city.fill('Test City')
            await remove.click()
            assert await section.count() == 0 and await city.input_value() == 'Test City'
            assert await quantity.input_value() == '4'
            counts['remove_keeps_edited_fields'] += 1

            await page.goto(HOST + ('/fr/london-on' if fr else '/london-on'))
            await navigate(page.locator('main a[href="' + CONTACT[fr] + '"]').first, fr)
            await check_choices(local='London, ON')
            await unit.select_option(index=2)
            await term.select_option(index=4)
            await remote.check()
            for key in ('name', 'phone', 'email', 'message', 'quantity'):
                await form.locator(f'[name="{key}"]').fill(EXAMPLE[key])
            mode = 'error'
            started.clear()
            hold.clear()
            await form.evaluate('f => f.requestSubmit()')
            await asyncio.wait_for(started.wait(), 6)
            assert await unit.is_disabled() and await term.is_disabled() and await remove.is_disabled()
            assert await remote.is_disabled() and await rush.is_disabled()
            hold.set()
            await page.locator('#contact-city-error').wait_for()
            assert await page.evaluate('document.activeElement.id') == 'contact-city'
            assert await unit.is_enabled() and await remove.is_enabled()
            await check_choices('deluxe', 'month', '3', 'London, ON', False, True)
            await city.fill('London')
            await rush.check()
            mode = 'ok'
            await form.locator('[type=submit]').click()
            await page.locator('#quote-status[data-state=success]').wait_for()
            mode = 'block'
            data = posts[-1]
            assert 'same_day' not in posts[-2]
            assert data['same_day'] == ('Livraison le jour même' if fr else 'Same-day delivery')
            assert data['remote_location'] == ('Lieu éloigné' if fr else 'Remote location')
            assert data['unit'] == ('Unité de luxe avec chasse' if fr else 'Deluxe flushable unit')
            assert data['duration'] == ('1 mois' if fr else '1 month')
            assert data['city'] == 'London' and data['quantity'] == '3'
            assert data['source'] == HOST + CONTACT[fr] and data['phone'] == '+14165550100'
            assert data['email'] == EXAMPLE['email'] and data['_gotcha'] == ''
            assert data['locale'] == ('fr' if fr else 'en')
            assert not await page.evaluate('localStorage.length + sessionStorage.length')
            assert not await context.cookies()
            counts['verified_mock_posts'] += 2
        assert len(posts) == 4
    finally:
        hold.set()
        await context.close()
        assert not problems, problems


async def run(export, shots):
    counts = Counter()
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel='chrome', headless=True, args=[
            '--disable-background-networking', '--proxy-server=http://127.0.0.1:1',
            '--host-resolver-rules=MAP * ~NOTFOUND'])
        statuses = await asyncio.gather(*(exercise(browser, export, w, shots, counts) for w in WIDTHS),
                                        return_exceptions=True)
        for status in statuses:
            if isinstance(status, BaseException):
                raise status
        print(json.dumps(dict(browser=browser.version, widths=WIDTHS, real_submissions=0,
                              errors=0, **counts), indent=2, sort_keys=True), flush=True)
        try:
            await asyncio.wait_for(browser.close(), timeout=8)
        except asyncio.TimeoutError:
            print('Chrome shutdown acknowledgement timed out after all contexts closed.', file=sys.stderr)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path)
    parser.add_argument('--screenshots', type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit('Testing requires Python assertions.')
    asyncio.run(run(args.export.resolve(), args.screenshots))
