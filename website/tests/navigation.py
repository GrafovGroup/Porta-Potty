#!/usr/bin/env python3
"""Exercise both languages of a local preview with Google Chrome and Python Playwright.

From website/ run python3 project.py preview --port 8797, then in another terminal
python3 tests/navigation.py --out /tmp/navigation.json. Only loopback GETs are allowed.
"""
import argparse
import asyncio
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, expect

BURGER = 'header button[aria-controls="mobile-menu"]'
GROUP = 'header nav .dropdown'
PRIMARY = {
    'en': ['/', '/products', '/industries', '/cities', '/about', '/blog', '/contact'],
    'fr': ['/fr', '/fr/produits', '/fr/industries', '/fr/villes', '/fr/a-propos', '/fr/blogue', '/fr/contact'],
}


async def links(locator):
    return await locator.evaluate_all("as => as.map(a=>[a.getAttribute('href'),a.textContent.trim()])")


async def scrolled_contrast(page):
    """Check the actual header surface behind the ink logo and menu controls."""
    await page.evaluate("window.scrollTo({top:800, behavior:'instant'})")
    header = page.locator('header.scrolled')
    await header.wait_for()
    await page.wait_for_timeout(350)
    return await header.evaluate("""header => {
        const context = document.createElement('canvas').getContext('2d');
        function luminance(color) {
            context.fillStyle = color;
            context.fillRect(0, 0, 1, 1);
            const [r, g, b] = [...context.getImageData(0, 0, 1, 1).data].map(x => {
                const c = x / 255;
                return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
            });
            return 0.2126*r + 0.7152*g + 0.0722*b;
        }
        const toggle = header.querySelector('button[aria-controls="mobile-menu"]');
        const control = toggle.offsetWidth ? toggle : header.querySelector('nav > div > div:nth-child(2) > a');
        const surface = luminance(getComputedStyle(header).backgroundColor);
        const ink = luminance(getComputedStyle(control).color);
        return (Math.max(surface, ink) + 0.05) / (Math.min(surface, ink) + 0.05);
    }""")


async def panel(page, button, expanded):
    await expect(button).to_have_attribute('aria-expanded', str(expanded).lower())
    target = page.locator('#' + await button.get_attribute('aria-controls'))
    await expect(target).to_have_count(1)
    if expanded:
        await expect(target).to_be_visible()
    else:
        await expect(target).to_be_hidden()
    return target


async def follow(page, link, touch=False):
    path = await link.get_attribute('href')
    base = await page.evaluate('location.origin')
    assert path.startswith('/') and not path.startswith('//'), path
    if touch:
        await link.tap()
    else:
        await link.click()
    await expect(page).to_have_url(base + path)
    await expect(page.locator('main')).to_be_visible()
    await panel(page, page.locator(BURGER), False)
    return path


async def desktop(page, touch):
    triggers = page.locator(GROUP + ' button')
    first, other = triggers.first, triggers.last
    await panel(page, first, False)
    await expect(first).to_have_attribute('aria-haspopup', 'menu')
    if touch:
        await first.tap()
        await panel(page, first, True)
        await first.tap()
        await panel(page, first, False)
        await other.tap()
        await panel(page, other, True)
        await page.touchscreen.tap(3, 4)
        await panel(page, other, False)
    else:
        await first.hover()
        menu = await panel(page, first, True)
        # Briefly cross a neighbouring trigger on the way to the panel.
        button_box = await other.bounding_box()
        link_box = await menu.locator('a').first.bounding_box()
        await page.mouse.move(button_box['x'] + 5, button_box['y'] + 5)
        await page.mouse.move(link_box['x'] + link_box['width'] - 12, link_box['y'] + 10)
        await page.wait_for_timeout(280)
        await panel(page, first, True)
        await panel(page, other, False)
        await page.mouse.move(4, 4)
        await panel(page, first, False)
        await other.click()
        await panel(page, other, True)
        await other.click()
        await panel(page, other, False)
        await page.mouse.move(4, 4)

    for control in (first, other):
        await control.press('Enter')
        menu = await panel(page, control, True)
        items = menu.get_by_role('menuitem')
        await expect(items.first).to_be_focused()
        for key, target in [('ArrowUp', items.last), ('ArrowDown', items.first),
                            ('ArrowDown', items.nth(1)), ('End', items.last), ('Home', items.first)]:
            await page.keyboard.press(key)
            await expect(target).to_be_focused()
            assert await target.evaluate("""el => {
                const b = el.getBoundingClientRect();
                return el.contains(document.elementFromPoint(b.x+b.width/2, b.y+b.height/2));
            }"""), f'Clipped selection after {key}'
        await page.keyboard.press('Escape')
        await panel(page, control, False)
        await expect(control).to_be_focused()
        await page.keyboard.press('ArrowUp')
        await expect(items.last).to_be_focused()
        await page.keyboard.press('Tab')
        await panel(page, control, False)
    await first.press('Space')
    await page.set_viewport_size({'width': 390, 'height': 844})
    await expect(page.locator(BURGER)).to_be_visible()
    await panel(page, first, False)


async def mobile(page, width, height, language, tree):
    burger = page.locator(BURGER)
    await panel(page, burger, False)
    await burger.press('Enter')
    drawer = await panel(page, burger, True)
    await expect(drawer.locator('a').first).to_be_focused()
    buttons = drawer.locator('button')
    await expect(buttons).to_have_count(2)
    # The compact navigation has the same links, labels and order, then language, call and quote.
    all_links = await links(drawer.locator('a'))
    assert all_links[:-3] == tree, 'Mobile and desktop menus disagree'
    assert [a[0] for a in all_links[-3:]] == [
        '/' if language == 'fr' else '/fr', 'tel:+18555476889', PRIMARY[language][-1]]
    for i, count in enumerate([9, 7]):
        button = buttons.nth(i)
        await expect(button).to_have_attribute('aria-label', await page.locator(GROUP+' button').nth(i).get_attribute('aria-label'))
        await panel(page, button, False)
        await button.press('Space')
        section = await panel(page, button, True)
        await expect(section.locator('a')).to_have_count(count)
        await page.keyboard.press('Tab')
        await expect(section.locator('a').first).to_be_focused()
        await page.keyboard.press('Escape')
        await panel(page, button, False)
        await expect(button).to_be_focused()
        await button.press('ArrowUp')
        await expect(section.locator('a').last).to_be_focused()
        await page.keyboard.press('Escape')
    await page.keyboard.press('Escape')
    await expect(burger).to_be_focused()
    await panel(page, burger, False)
    await burger.press('Space')
    await drawer.locator('a').last.press('Tab')
    await panel(page, burger, False)
    assert await page.evaluate("document.body.style.overflow !== 'hidden'"), 'Tab left body locked'
    await page.evaluate("window.scrollTo({top:800, behavior:'instant'})")
    await burger.tap()
    await buttons.first.tap()
    await panel(page, buttons.first, True)
    await buttons.last.tap()
    await panel(page, buttons.first, False)
    section = await panel(page, buttons.last, True)
    assert await drawer.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), 'Drawer overflow'
    assert await section.evaluate("""list => [...list.querySelectorAll('a')].every(a=>
        a.getBoundingClientRect().height>=44 && a.scrollWidth<=a.clientWidth+1)"""), 'Targets'
    await page.touchscreen.tap(3, 4)
    await panel(page, burger, False)
    await burger.tap()
    await panel(page, buttons.last, False)
    await buttons.first.tap()
    await page.set_viewport_size({'width': 1440, 'height': 900})
    await panel(page, burger, False)
    assert await page.evaluate("document.body.style.overflow !== 'hidden' && scrollY>600"), 'Scroll lock'
    await page.set_viewport_size({'width': width, 'height': height})
    await burger.tap()
    await buttons.first.tap()
    units = await panel(page, buttons.first, True)
    return await follow(page, units.locator('a').first, touch=True)


async def exercise(browser, base, language, mode, width, height):
    touch = mode != 'mouse'
    row = dict(language=language, mode=mode, width=width, height=height, errors=[])
    errors = row['errors']
    context = await browser.new_context(viewport=dict(width=width, height=height),
        has_touch=touch, is_mobile=touch, service_workers='block', locale=language+'-CA',
        reduced_motion='no-preference' if width in (390, 1440) else 'reduce')

    async def guard(route):
        request = route.request
        if request.method == 'GET' and request.url.startswith(base + '/'):
            return await route.continue_()
        errors.append('Blocked '+request.method+' '+request.url.split('?')[0])
        await route.abort()

    await context.route('**/*', guard)
    page = await context.new_page()
    page.set_default_timeout(4500)
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('response', lambda r: errors.append(f'HTTP {r.status} {r.url}') if r.status >= 400 else None)
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    try:
        await page.goto(base + PRIMARY[language][0], wait_until='load', timeout=20000)
        await page.evaluate("async()=>{await document.fonts.ready; document.querySelector('video')?.pause()}")
        tree = await links(page.locator('header nav > div > :nth-child(2) a'))
        primary = await links(page.locator('header nav > div > :nth-child(2) a:not([role=menu] a)'))
        assert [a[0] for a in primary] == PRIMARY[language], primary
        assert len(tree) == 23 and all(a[1] for a in tree), tree
        contrast = await scrolled_contrast(page)
        row['scrolledContrast'] = round(contrast, 2)
        if contrast < (3 if mode == 'compact' else 4.5):
            errors.append('Insufficient contrast between the scrolled header and its navigation controls')
        assert await page.evaluate('document.documentElement.scrollWidth') <= width+1, 'Horizontal overflow'
        if mode == 'compact':
            row['followed'] = await mobile(page, width, height, language, tree)
        else:
            await desktop(page, touch)
            await page.set_viewport_size(dict(width=width, height=height))
            control = page.locator(GROUP+' button').last
            await control.press('ArrowDown')
            menu = await panel(page, control, True)
            row['followed'] = await follow(page, menu.locator('a').first, touch)
        if width == 390:
            # Independently request each destination, including those beyond the viewport.
            paths = sorted({path for path, _ in tree})
            for path in paths:
                assert path.startswith('/') and not path.startswith('//'), path
                response = await context.request.get(base + path, max_redirects=0)
                assert response.status == 200, (path, response.status)
                await response.dispose()
            row['destinations'] = paths
    except Exception as exc:
        errors.append(f'{type(exc).__name__}: {exc}')
    finally:
        await context.close()
    if errors:
        print(language, mode, width, errors, flush=True)
    return row


async def run(args):
    rows = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel='chrome', args=[
            '--disable-background-networking', '--no-first-run',
            '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        for mode, width, height in [('mouse',1440,900), ('mouse',1280,375), ('tablet',1440,900),
                                    ('compact',320,568), ('compact',390,844), ('compact',None,540)]:
            rows.extend(await asyncio.gather(*(exercise(browser, args.base, lang, mode,
                width or (1072 if lang == 'en' else 1200), height) for lang in ('en','fr'))))
        summary = dict(browser=browser.version, cases=len(rows), failed=sum(bool(r['errors']) for r in rows),
                       destinations=sum(len(r.get('destinations', [])) for r in rows))
        await browser.close()
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(dict(summary=summary, results=rows), indent=2, ensure_ascii=False)+'\n')
    print(json.dumps(summary))
    if summary['failed']:
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='http://127.0.0.1:8797')
    parser.add_argument('--out', type=Path, help='Optional JSON report')
    options = parser.parse_args()
    options.base = options.base.rstrip('/')
    if options.base != f'http://127.0.0.1:{urlsplit(options.base).port}':
        parser.error('Only an http://127.0.0.1:PORT preview is supported.')
    asyncio.run(run(options))
