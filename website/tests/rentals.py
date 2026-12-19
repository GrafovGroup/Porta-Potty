#!/usr/bin/env python3
"""Exercise Maple Door artwork, the on-demand film, bilingual search and unit filters.
Run against the local loopback preview. Only local GETs are allowed.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import traceback

from playwright.sync_api import sync_playwright, expect


def run_page(page, host, width, fr, counts):
    lang = '/fr' if fr else ''
    home = host + (lang or '/')
    page.goto(home)
    page.evaluate('document.fonts.ready')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert page.locator('.hero-photo').evaluate('el=>el.complete && el.naturalWidth>0')
    assert page.locator('header .site-logo img').evaluate_all(
        'imgs=>imgs.length===2 && imgs.every(el=>el.complete && el.naturalWidth>0)')
    for icon in ['favicon.svg', 'favicon.ico', 'brand-touch.png', 'brand-app.png']:
        response = page.request.get(host + '/' + icon, max_redirects=0)
        assert response.ok and response.body() == (Path(__file__).resolve().parents[1] /
            'brand/options/01-maple-door' / {'favicon.svg':'icon.svg','favicon.ico':'favicon.ico',
             'brand-touch.png':'icon-180.png','brand-app.png':'icon-512.png'}[icon]).read_bytes()
        counts['approved_icon_checks'] += 1

    movie = page.locator('video')
    play = page.locator('.hero-play')
    assert movie.evaluate('el=>el.paused && el.preload==="none"')
    play.click()
    expect(page.locator('.home-hero.playing')).to_be_visible()
    expect(movie).to_have_js_property('paused',False)
    assert movie.evaluate('el=>el.readyState>=2')
    play.click()
    expect(movie).to_have_js_property('paused',True)
    expect(page.locator('.home-hero.playing')).to_have_count(0)
    counts['video_play_and_pause'] += 1

    field = page.locator('#city-entry')
    choices = page.locator('#city-matches li')
    submit = page.locator('.city-go')
    submit.click()
    expect(choices).to_have_count(48)
    expect(choices.first).to_be_in_viewport(ratio=0.95)
    field.press('ArrowUp')
    assert choices.last.get_attribute('aria-selected') == 'true'
    field.press('ArrowDown')
    assert choices.first.get_attribute('id') == field.get_attribute('aria-activedescendant')
    field.press('Escape')
    expect(field).to_have_attribute('aria-expanded', 'false')
    field.fill('ZZZ-unknown')
    expect(page.locator('.finder-message.has-none')).to_be_visible()
    field.press('Enter')
    assert page.url == home
    field.fill('ON')
    expect(choices).to_have_count(22)
    field.fill('QC')
    expect(choices).to_have_count(6)
    field.fill('Montreal' if fr else 'Montréal')
    expect(choices).to_have_count(1)
    if width < 500:
        choices.first.tap()
    else:
        choices.first.click()
    page.wait_for_url(host + lang + '/montreal')
    page.goto(home)
    field.fill('Toronto, ON')
    field.press('Enter')
    page.wait_for_url(host + lang + '/toronto')
    page.goto(home)
    field.fill("St John's")
    submit.click()
    page.wait_for_url(host + lang + '/st-johns')
    counts['finder_navigations'] += 3

    for path in (['/fr/villes', '/fr/emplacements'] if fr else ['/cities', '/locations']):
        page.goto(host + path)
        bar = page.locator('.area-filter')
        query = bar.locator('input')
        items = page.locator('.area-filter + * > * > .grid > div:visible')
        expect(items).to_have_count(48)
        for word, n in [('Ontario',22), ('QC',6), ('Trois Rivieres',1), ('nomatch999',0)]:
            query.fill(word)
            expect(items).to_have_count(n)
            if n == 1:
                assert items.locator('a').first.get_attribute('href') == lang + '/trois-rivieres'
            counts['directory_filters'] += 1
        bar.locator('button').click()
        expect(items).to_have_count(48)
        expect(query).to_be_focused()
        counts['directory_resets'] += 1
    page.goto(host + ('/fr/produits' if fr else '/products'))
    for name,n in [('job',4),('event',6),('wash',1),('service',1),('accessible',1),('all',9)]:
        btn = page.locator(f'.unit-filter button[data-type="{name}"]')
        btn.click()
        expect(btn).to_have_attribute('aria-pressed', 'true')
        expect(page.locator('[data-unit-types]:visible')).to_have_count(n)
        assert page.locator('.unit-filter [role=status]').inner_text().startswith(str(n))
        counts['unit_filters'] += 1
    counts['completed_cases'] += 1


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--base',default='http://127.0.0.1:8797')
    cli.add_argument('--out',type=Path)
    args = cli.parse_args()
    host = args.base.rstrip('/')
    if not __debug__ or not re.fullmatch(r'http://127[.]0[.]0[.]1:[0-9]+',host):
        raise SystemExit('Run with assertions enabled and a local preview on 127.0.0.1.')
    counts, problems = Counter(), []
    def restrict(route):
        req = route.request
        if req.method == 'GET' and req.url.startswith(host + '/'):
            return route.continue_()
        problems.append((req.method,req.url))
        route.abort()
    widths = {320:680,390:844,768:900,1440:960}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome',args=['--proxy-server=http://127.0.0.1:1',
            '--proxy-bypass-list=127.0.0.1','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        version = browser.version
        for w,h in widths.items():
            context = browser.new_context(viewport={'width':w,'height':h},reduced_motion='reduce',
                                          has_touch=w<500,is_mobile=w<500,service_workers='block')
            context.route('**/*',restrict)
            page = context.new_page()
            page.set_default_timeout(12000)
            page.on('pageerror',lambda e:problems.append(str(e)))
            page.on('response',lambda r:problems.append((r.status,r.url)) if r.status >= 400 else None)
            for french in (False,True):
                try:
                    run_page(page, host, w, french, counts)
                    print('Passed', w, 'fr' if french else 'en', file=sys.stderr, flush=True)
                except Exception:
                    traceback.print_exc()
                    raise
            context.close()
            assert not problems,problems
        browser.close()
    report = json.dumps(dict(browser=version, widths=list(widths), problems=problems, **counts),indent=2)
    if args.out:
        args.out.write_text(report+'\n')
    print(report)


if __name__ == '__main__':
    main()
