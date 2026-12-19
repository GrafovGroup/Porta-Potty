#!/usr/bin/env python3
"""Check the two homepages in a local Chrome preview.

Requires Playwright for Python and Google Chrome. From the website folder run
    python3 project.py preview --port 8797
and, in another terminal,
    python3 tests/chrome.py --out /tmp/headers.json --screenshots /tmp/headers

No telephone link is activated. Each is checked by address, label and hit testing.
"""
import argparse
import asyncio
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

WIDTHS = (320, 390, 768, 1023, 1024, 1072, 1073, 1200, 1201, 1256, 1257,
          1279, 1280, 1306, 1344, 1345, 1384, 1385, 1440, 1600)
TEL = 'tel:+18555476889'
LABEL = '(855) 54-POTTY (547-6889)'

# Breakpoints and the phone label follow the preserved English and French
# templates. Test actual rendered links, including hit targets, not hidden clones.
INSPECT = r"""async ({width, lang, tel, label, state}) => {
    const errors = [];
    function check(ok, message) { if (!ok) errors.push(message) }
    const $ = s => document.querySelector(s);
    const clean = el => el.textContent.trim().replace(/\s+/g,' ');
    const rect = el => el.getBoundingClientRect();
    const visible = el => !!el && el.checkVisibility({checkOpacity:true, checkVisibilityCSS:true})
        && rect(el).width > 0 && rect(el).height > 0;
    function geometry(el) {
        const b = rect(el);
        return [b.x,b.y,b.width,b.height].map(x => Math.round(x*10)/10);
    }
    function within(el, name, target=el) {
        if (!visible(el)) {errors.push(name+' hidden'); return}
        const b = rect(el);
        check(b.left >= -0.5 && b.right <= width+0.5 && b.top >= -0.5 &&
              b.bottom <= innerHeight+0.5, name+' outside viewport');
        const hit = document.elementFromPoint(b.x+b.width/2,b.y+b.height/2);
        check(hit && target.contains(hit), name+' covered');
    }
    function phone(el, name, text, displayed) {
        check(el?.getAttribute('href')===tel, name+' number changed');
        check(el && clean(el)===text, name+' label changed');
        check(visible(el)===displayed, name+' visibility changed');
        if (displayed && el) {
            within(el, name);
            check(el.scrollWidth <= el.clientWidth+1, name+' clipped');
        }
        return displayed && el ? geometry(el) : null;
    }
    async function logo(el, expected, name) {
        if (!el) {errors.push(name+' missing'); return null}
        within(el, name, el.closest('a') || el);
        check(el.getAttribute('role')==='img' && el.getAttribute('aria-label')==='Porta-Potty.ca',
              name+' accessible label');
        const images = [...el.querySelectorAll('img')].filter(visible);
        check(images.length===1, name+' expected one visible image');
        const image = images[0];
        if (!image) return null;
        check(image.classList.contains(expected), name+' wrong background variant');
        await image.decode();
        const asset = new URL(image.currentSrc).pathname;
        check(asset===(expected==='brand-ink'?'/brand-logo.svg':'/brand-logo-reverse.svg'),
              name+' source');
        check(image.naturalWidth>0 && image.naturalHeight>0, name+' image did not load');
        const outer=rect(el), inner=rect(image);
        check(inner.width>=120 && inner.height>=20 && inner.left>=outer.left-1 &&
              inner.right<=outer.right+1 && inner.top>=outer.top-1 &&
              inner.bottom<=outer.bottom+1, name+' image dimensions or clipping');
        // Same-origin SVGs should paint enough contrasting pixels on each background.
        const canvas=document.createElement('canvas');
        canvas.width=Math.round(inner.width); canvas.height=Math.round(inner.height);
        const ctx=canvas.getContext('2d');
        ctx.drawImage(image,0,0,canvas.width,canvas.height);
        const pixels=ctx.getImageData(0,0,canvas.width,canvas.height).data;
        let contrasting=0;
        for (let i=0; i<pixels.length; i+=4) {
            const y=0.2126*pixels[i]+0.7152*pixels[i+1]+0.0722*pixels[i+2];
            if (pixels[i+3]>127 && (expected==='brand-ink' ? y<185 : y>120)) contrasting++;
        }
        check(contrasting>canvas.width*canvas.height*0.02, name+' appears blank or low contrast');
        return {asset, box:geometry(el), contrasting};
    }
    const fr=lang==='fr', home=fr?'/fr':'/', other=fr?'/':'/fr', contact=fr?'/fr/contact':'/contact';
    const compact=width<=(fr?1200:1072), showPhone=width>(fr?1384:1256);
    const header=$('header'), row=$('header nav > div');
    const [brand, navigation, actions, toggle]=row.children;
    const [homeLink, headerPhone]=brand.children;
    const [language, quote]=actions.children;
    const scrolled=state==='footer';
    const open=state==='menu';
    check(document.documentElement.lang.startsWith(lang),'wrong language');
    check(document.documentElement.scrollWidth<=width+1,'horizontal page overflow');
    check(header.classList.contains('scrolled')===scrolled,'wrong header state');
    check(visible(toggle)===compact && visible(actions)===!compact && visible(navigation)===!compact,
          'incorrect navigation mode');
    check(toggle.getAttribute('aria-expanded')===String(open),'drawer aria-expanded');
    check(visible($('#mobile-menu'))===open,'drawer visibility');
    check(homeLink.getAttribute('href')===home, 'logo destination');
    check(language.getAttribute('href')===other && quote.getAttribute('href')===contact, 'language or quote link');
    check(rect(header).top===0 && rect(row).height===(width<1024?64:80),'header moved or changed height');
    const items=[...row.querySelectorAll('a,button')].filter(el=>!el.closest('[role=menu]') && visible(el));
    let previous=null;
    for(const item of items) {
        const name=clean(item)||item.getAttribute('aria-label')||'brand';
        within(item,name);
        if(previous) check(rect(previous).right<=rect(item).left+0.5, 'overlap before '+name);
        previous=item;
    }
    check(rect(homeLink).width===176 && rect(homeLink).height===42, 'header logo footprint');
    check(!showPhone || Math.abs(rect(headerPhone).left-rect(homeLink).right-12)<1,
          'phone spacing');
    const result={state,compact,errors,headerLogo:await logo($('header .site-logo'),
        scrolled?'brand-ink':'brand-reverse','header logo'),
        phone:phone(headerPhone,'header phone',label,showPhone),
        quote:visible(quote)?geometry(quote):null};
    if(open) {
        const menu=$('#mobile-menu');
        result.drawerCall=phone(menu.querySelector('a[href^="tel:"]'),'drawer phone',label,true);
        check(menu.lastElementChild.querySelector('a[href="'+other+'"]'),'drawer language');
        check(menu.querySelector('a:last-child[href="'+contact+'"]'),'drawer quote');
        check(menu.scrollWidth<=menu.clientWidth+1,'drawer overflow');
    }
    if(scrolled) {
        result.footerLogo=await logo($('footer .site-logo'),'brand-reverse','footer logo');
        result.footerPhone=phone($('footer a[href^="tel:"]'),'footer phone',label,true);
        const bar=$('body > .fixed.bottom-0');
        check(visible(bar)===(width<1024),'mobile dock visibility');
        if (width<1024 && bar) {
            result.mobileCall=phone(bar.querySelector('a[href^="tel:"]'),'dock phone',fr?'Appeler':'Call Now',true);
            within(bar.querySelector('a[href="'+contact+'"]'),'dock quote');
        }
    }
    const all=[...document.querySelectorAll('a[href^="tel:"]')];
    check(all.length>=3 && all.every(a=>a.getAttribute('href')===tel),'page telephone links');
    return result;
}"""


async def test_view(browser, args, lang, width):
    height = 568 if width == 320 else 844 if width <= 768 else 900
    path = '/fr' if lang == 'fr' else '/'
    row = dict(path=path, language=lang, width=width, height=height, states=[], errors=[])
    errors = row['errors']
    context = await browser.new_context(
        viewport=dict(width=width, height=height), locale=lang+'-CA',
        is_mobile=width <= 768, has_touch=width <= 768, device_scale_factor=1,
        service_workers='block', reduced_motion='reduce')

    async def guard(route):
        request = route.request
        if request.method == 'GET' and request.url.startswith(args.base + '/'):
            return await route.continue_()
        errors.append('Blocked '+request.method+' '+request.url.split('?')[0])
        await route.abort()

    await context.route('**/*', guard)
    page = await context.new_page()
    page.set_default_timeout(5000)
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('response', lambda r: errors.append(f'HTTP {r.status} {r.url}') if r.status >= 400 else None)
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)

    async def inspect(state):
        snapshot = await page.evaluate(INSPECT, dict(width=width, lang=lang, state=state,
                                                     tel=TEL, label=LABEL))
        errors.extend(state+' '+error for error in snapshot.pop('errors'))
        row['states'].append(snapshot)
        if args.screenshots:
            await page.screenshot(path=args.screenshots/f'{lang}-{width}-{state}.png')
        return snapshot

    try:
        await page.goto(args.base+path, wait_until='load', timeout=20000)
        await page.evaluate('async()=>{await document.fonts.ready; document.querySelector("video")?.pause()}')
        top = await inspect('top')
        if top['compact']:
            button = page.locator('button[aria-controls="mobile-menu"]')
            await button.click()
            call = page.locator('#mobile-menu a[href^="tel:"]')
            await call.scroll_into_view_if_needed()
            await inspect('menu')
            await page.keyboard.press('Escape')
            await page.locator('#mobile-menu').wait_for(state='hidden')
        else:
            dropdowns = page.locator('header button[aria-controls^="submenu"]')
            if await dropdowns.count() != 2:
                errors.append('Expected both desktop dropdowns')
            for button in await dropdowns.all():
                await button.hover()
                menu = page.locator('#'+await button.get_attribute('aria-controls'))
                await menu.wait_for()
                box = await menu.bounding_box()
                if box is None or box['x'] < 0 or box['x']+box['width'] > width+1:
                    errors.append('Dropdown outside viewport')
                await page.mouse.move(1, height-1)
                await menu.wait_for(state='hidden')
        await page.locator('footer .site-logo').evaluate(
            "e=>e.scrollIntoView({block:'center',behavior:'instant'})")
        await page.locator('header.scrolled').wait_for()
        await page.wait_for_timeout(350)
        footer = await inspect('footer')
        await page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
        await page.locator('header:not(.scrolled)').wait_for()
        await page.wait_for_timeout(350)
        restored = await inspect('restored')
        for key in ('phone', 'quote', 'headerLogo'):
            if top[key] != restored[key]:
                errors.append(key+' changed after scrolling back')
        for key in ('phone', 'quote'):
            if top[key] != footer[key]:
                errors.append(key+' moved after scrolling')
        if top['headerLogo'] and footer['headerLogo'] and top['headerLogo']['box'] != footer['headerLogo']['box']:
            errors.append('Header logo moved after scrolling')
    except Exception as exc:
        errors.append(str(exc))
    finally:
        await context.close()
    return row


async def run(args):
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    semaphore = asyncio.Semaphore(4)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel='chrome', args=[
            '--disable-background-networking', '--no-first-run',
            '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        version = browser.version

        async def one(lang, width):
            async with semaphore:
                result = await test_view(browser, args, lang, width)
                if result['errors']:
                    print(lang, width, *result['errors'], sep=' | ', flush=True)
                return result

        rows = await asyncio.gather(*(one(lang, width) for lang in ('en', 'fr') for width in WIDTHS))
        try:
            await asyncio.wait_for(browser.close(), timeout=10)
        except asyncio.TimeoutError:
            print('Chrome did not acknowledge termination after the contexts closed.')
    counts = Counter(s['state'] for r in rows for s in r['states'])
    summary = dict(browser=version, cases=len(rows), failed=sum(bool(r['errors']) for r in rows),
                   states=dict(counts), widths=list(WIDTHS), telephone=TEL, label=LABEL)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(dict(summary=summary, results=rows), indent=2, ensure_ascii=False)+'\n')
    print(json.dumps(summary, ensure_ascii=False))
    if summary['failed']:
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='http://127.0.0.1:8797')
    parser.add_argument('--out', type=Path, help='Optional JSON report')
    parser.add_argument('--screenshots', type=Path, help='Optional PNG directory')
    options = parser.parse_args()
    options.base = options.base.rstrip('/')
    if options.base != f'http://127.0.0.1:{urlsplit(options.base).port}':
        parser.error('Only an http://127.0.0.1:PORT preview is supported.')
    asyncio.run(run(options))
