#!/usr/bin/env python3
"""Exercise reconstructed controls with synthetic inputs only, over a guarded loopback preview."""
import asyncio
import json
import re
import sys
from collections import Counter
from playwright.async_api import async_playwright


async def run(host):
    if not re.fullmatch(r'http://127\.0\.0\.1:\d+', host):
        raise SystemExit('Expected a loopback URL such as http://127.0.0.1:8796')
    results, issues = Counter(), []

    async def guard(route):
        request = route.request
        if request.method == 'GET' and request.url.startswith(host + '/'):
            return await route.continue_()
        issues.append(('blocked request', request.method, request.url))
        await route.abort()

    async def visit(path):
        response = await page.goto(host + path)
        assert response.status == 200, path
        await page.evaluate('document.fonts.ready')
        assert await page.locator('script[src="/interface.js"]').count() == 1
        assert await page.evaluate('location.origin') == host
        results['page_visits'] += 1

    async def menu(fr):
        control = page.locator('header button[aria-controls=mobile-menu]')
        actions = page.locator('header nav a[class*="border-2"]')
        target = '/' if fr else '/fr'
        assert await actions.get_attribute('href') == target
        if mobile:
            await control.tap()
            panel = page.locator('#mobile-menu')
            assert await panel.is_visible()
            assert await panel.locator('a').count() == 10
            assert await panel.locator('a').nth(7).get_attribute('href') == target
            assert await panel.locator('a').last.get_attribute('href') == contact
            await page.keyboard.press('Escape')
            assert await page.evaluate('document.activeElement.getAttribute("aria-controls")') == 'mobile-menu'
            assert not await panel.is_visible() and await control.get_attribute('aria-expanded') == 'false'
            await control.tap()
            await panel.locator('a').nth(7).tap()
            await page.wait_for_url(host + target)
            results['mobile_menus'] += 1
        else:
            for i, n in enumerate([9, 7]):
                group = page.locator('header .dropdown').nth(i)
                button = group.locator('button')
                await group.hover()
                assert await group.locator('[role=menu] a').count() == n
                assert await button.get_attribute('aria-expanded') == 'true'
                await button.focus()
                await button.press('Escape')
                assert await button.get_attribute('aria-expanded') == 'false'
                await button.press('Enter')
                assert await button.get_attribute('aria-expanded') == 'true'
                await button.press('Escape')
                results['desktop_dropdowns'] += 1
            await actions.click()
            await page.wait_for_url(host + target)
        results['language_clicks'] += 1

    async def calculator(fr):
        form = page.locator('form:has(select)')
        output = form.locator('.text-4xl')

        async def numbers():
            return [int(n) for n in re.findall(r'[0-9]+', re.sub(r'[,\s]', '', await output.inner_text()))]

        assert await numbers() == [125, 200]
        await form.locator('select').first.select_option('trailer')
        await form.locator('select').last.select_option('weekend')
        qty = form.locator('input[type=range]')
        await qty.fill('20')
        await form.locator('input[type=checkbox]').first.check()
        await form.locator('input[type=checkbox]').last.check()
        # 20 weekend trailers, volume and additional 20-unit discount, rush and distance charges.
        assert await numbers() == [19517, 72240], await numbers()
        assert ('remise' if fr else 'volume discount') in await form.inner_text()
        assert await form.locator('a').get_attribute('href') == contact
        await qty.fill('4')
        assert ('remise' if fr else 'volume discount') not in await form.inner_text()
        results['calculator_examples'] += 1

    async def quote(fr):
        await visit(contact)
        form = page.locator('form')
        button = form.locator('button[type=submit]')
        assert "form-action 'none'" in await page.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute('content')
        await button.click()
        assert await form.locator('[role=alert]').count() == 5
        assert await page.evaluate('document.activeElement.id') == 'contact-name'
        for key, text in {'name': 'Archive Example', 'phone': '123', 'email': 'invalid', 'city': 'Example',
                          'message': 'short', 'quantity': '4'}.items():
            await page.locator('#contact-' + key).fill(text)
        await button.click()
        assert await form.locator('[role=alert]').count() == 3
        assert await page.evaluate('document.activeElement.id') == 'contact-phone'
        await page.locator('#contact-email').fill('example@example.invalid')
        await page.locator('#contact-message').fill('Synthetic preview test')
        for phone in ['(416) 555-0100', '1 416 555 0100', '+33 1 23 45 67 89']:
            await page.locator('#contact-phone').fill(phone)
            assert await form.locator('[role=alert]').count() == 0
            await button.click()
            assert await form.locator('[role=alert]').count() == 0
            assert ('hors ligne' if fr else 'Offline preview') in await form.locator('[role=status]').inner_text()
            assert page.url == host + contact
            results['simulated_valid_quotes'] += 1
        results['invalid_quote_scenarios'] += 2
        assert await page.evaluate('localStorage.length + sessionStorage.length') == 0
        assert not await page.context.cookies()

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel='chrome', headless=True, args=[
            '--disable-background-networking', '--proxy-server=http://127.0.0.1:1',
            '--proxy-bypass-list=127.0.0.1', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        for mobile in (False, True):
            context = await browser.new_context(
                viewport={'width': 390, 'height': 844} if mobile else {'width': 1440, 'height': 960},
                locale='en-CA', reduced_motion='reduce', service_workers='block', has_touch=mobile, is_mobile=mobile)
            await context.route('**/*', guard)
            page = await context.new_page()
            page.set_default_timeout(7000)
            page.on('pageerror', lambda error: issues.append(('script error', str(error))))
            page.on('console', lambda m: issues.append(('console error', m.text)) if m.type == 'error' else None)
            page.on('response', lambda r: issues.append(('HTTP', r.status, r.url)) if r.status >= 400 else None)
            for fr in (False, True):
                home = '/fr' if fr else '/'
                contact = '/fr/contact' if fr else '/contact'
                await visit(home)
                await menu(fr)
                await visit(home)
                assert await page.locator('span.tabular-nums').all_text_contents() == ['49', '9', '24h', '98%']
                await page.evaluate('window.scrollTo({top: 720, behavior:"instant"})')
                await page.wait_for_selector('header.scrolled')
                if mobile:
                    dock = page.locator('body > .fixed.bottom-0')
                    assert await dock.locator('a').first.get_attribute('href') == 'tel:+18555476889'
                    assert await dock.locator('a').last.get_attribute('href') == contact
                    results['mobile_sticky_bars'] += 1
                await calculator(fr)
                await visit('/embed/calculator?lang=' + ('fr' if fr else 'en'))
                await calculator(fr)
                for path in (('/fr/faq', '/fr/emplacements/toronto/location-standard-portable-toilet')
                             if fr else ('/faq', '/locations/toronto/standard-portable-toilet-rental')):
                    await visit(path)
                    entries = page.locator('.faq-answer')
                    assert await entries.count() in (4, 15)
                    for n in range(await entries.count()):
                        answer = entries.nth(n)
                        control = page.locator('button[aria-controls="answer-' + str(n + 1) + '"]')
                        assert not await answer.is_visible()
                        await control.evaluate('b => b.click()')
                        assert await answer.is_visible() and len(await answer.inner_text()) > 20
                        await control.evaluate('b => b.click()')
                        assert not await answer.is_visible()
                        results['faq_open_close'] += 1
                await quote(fr)
            await context.close()

        # Verify the quote CTA or folded menu stays reachable between desktop and mobile widths.
        page = await browser.new_page(service_workers='block', reduced_motion='reduce')
        await page.route('**/*', guard)
        for path in ('/', '/fr'):
            await visit(path)
            for w in (320, 360, 390, 768, 1024, 1071, 1073, 1120, 1199, 1201, 1255, 1257, 1279, 1280, 1366, 1385, 1440):
                await page.set_viewport_size({'width': w, 'height': 880})
                assert await page.evaluate("""() => {
                    const [brand, links, actions, menu] = document.querySelector('header nav > div').children;
                    const rect = e => e.getBoundingClientRect();
                    if (menu.offsetWidth) return rect(menu).right <= innerWidth && rect(brand).right <= rect(menu).left;
                    return actions.offsetWidth && rect(actions).right <= innerWidth
                      && rect(links.lastElementChild).right <= rect(actions).left + 1
                      && rect(brand).right <= rect(links.firstElementChild).left + 1;
                }"""), (path, w)
                results['header_width_checks'] += 1
        await page.context.close()
        if issues:
            raise RuntimeError(issues[:10])
        print(json.dumps(dict(results, outgoing_attempts=0, errors=0), indent=2, sort_keys=True), flush=True)
        try:
            await asyncio.wait_for(browser.close(), timeout=8)
        except asyncio.TimeoutError:
            print('Chrome took too long to acknowledge shutdown after tests', file=sys.stderr)


if __name__ == '__main__':
    asyncio.run(run(sys.argv[1].rstrip('/')))
