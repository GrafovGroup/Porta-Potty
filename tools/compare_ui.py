#!/usr/bin/env python3
"""Compare the archived application and reconstruction in isolated Chrome contexts.

The original and local test copies are served exclusively from disk. Network,
analytics, form delivery and prefetch are disabled. No contact form is submitted.
The export argument is the static output directory, for example my-site/dist.
"""
import argparse
import asyncio
import sys
from collections import Counter
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[1]
ORIGIN='https://porta-potty.ca'
SANDBOX='https://preview.invalid'
CALCULATE=r"""async exhaustive=>{
  const form=document.querySelector('form:has(select)');
  const [product,period]=form.querySelectorAll('select');
  const count=form.querySelector('[type=range]');
  const [rush,remote]=form.querySelectorAll('[type=checkbox]');
  const label=form.querySelector('label[for="'+count.id+'"]');
  const result=form.querySelector('.text-4xl');
  const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;
  const change=(select,option)=>{
    select.value=option.value;
    select.dispatchEvent(new Event('change',{bubbles:true}));
  };
  const units=exhaustive ? Array.from({length:50},(_,i)=>i+1) : [1,4,5,19,20,50];
  const combos=[];
  for(const type of product.options){
    change(product,type);
    await Promise.resolve();
    for(const duration of period.options){
      change(period,duration);
      await Promise.resolve();
      for(const fees of [0,1,2,3]){
        if(rush.checked!==Boolean(fees&1))rush.click();
        if(remote.checked!==Boolean(fees&2))remote.click();
        await Promise.resolve();
        for(const n of units){
          setter.call(count,String(n));
          count.dispatchEvent(new Event('input',{bubbles:true}));
          await Promise.resolve();
          if(!label.querySelector('span') || label.querySelector('span').textContent.trim()!==String(n))throw Error('Count did not update: '+n);
          combos.push([product.value,period.value,n,Number(rush.checked),Number(remote.checked),
            label.textContent.trim().replace(/\s+/g,' '), result.textContent.trim().replace(/\s+/g,' ')]);
        }
      }
    }
  }
  if(combos.length!==units.length*120 || new Set(combos.map(c=>c[6])).size<120)throw Error('Missing calculator choices or unchanged prices');
  return combos;
}"""
FAQ=r"""async()=>{
  const entries=[],wait=()=>new Promise(resolve=>requestAnimationFrame(resolve));
  const buttons=[...document.querySelectorAll('button:has(h3)')];
  for(const button of buttons){
    button.click();
    for(let tries=0;tries<10 && !button.nextElementSibling;tries++)await wait();
    const answer=button.nextElementSibling;
    if(!answer||answer.hidden||!answer.querySelector('p'))throw Error('Answer unavailable');
    entries.push([button.querySelector('h3').textContent.trim(),answer.querySelector('p').textContent.trim()]);
  }
  if(!entries.length)throw Error('No questions found');
  return entries;
}"""
FIELDS="""()=>[...document.querySelector('form').elements].map(e=>[e.tagName,e.name,e.type,e.required,
  e.getAttribute('min'),e.getAttribute('max'),e.getAttribute('minlength'),e.getAttribute('maxlength'),
  e.getAttribute('pattern'),e.getAttribute('placeholder'),e.autocomplete])"""
LINKS="""items=>items.map(a=>[a.textContent.trim(),a.getAttribute('href')])"""

def samples(rows,quick):
    # Exercise both shared language variants of each control family plus
    # every available Toronto product page in both languages.
    pages=['/','/fr','/faq','/fr/faq','/contact','/fr/contact','/free-cost-calculator']
    if not quick:
        for url,row in sorted(rows.items()):
            if not url.startswith(ORIGIN+'/') or row['mime']!='text/html':continue
            route=url[len(ORIGIN):]
            if route in pages or ('?' in route and route!='/embed/calculator?lang=fr'):continue
            if (route.startswith(('/locations/toronto/','/fr/emplacements/toronto/')) or
                    '<select ' in (ROOT/row['path']).read_text(encoding='utf-8')):
                pages.append(route)
    return pages

async def inspect(browser,rows,pages,export):
    original=export is None
    blocked=Counter()
    errors=[]
    results={}
    async def guard(route):
        r=route.request
        u=urlsplit(r.url)
        if (u.netloc!='preview.invalid' or r.method!='GET' or u.scheme!='https'
                or r.resource_type not in {'document','script','stylesheet','font','image','media','other'}
                or u.path.startswith(('/admin','/api')) or '_rsc=' in u.query):
            blocked[r.resource_type]+=1
            return await route.abort()
        if original:
            url=ORIGIN+r.url[len(SANDBOX):]
            row=rows.get(url)
            if not row:
                errors.append('Missing archive asset '+url)
                return await route.abort()
            p=(ROOT/row['path']).resolve()
            if not p.is_relative_to(ROOT):raise ValueError('Invalid path')
            return await route.fulfill(path=p,content_type=row['mime']+('; charset=utf-8' if row['mime']=='text/html' else ''))
        p=(export/u.path.lstrip('/')).resolve()
        if u.path=='/embed/calculator' and u.query=='lang=fr':p=export/'embed/calculator-fr.html'
        if p.is_dir():p=p/'index.html'
        if not p.is_relative_to(export) or not p.is_file():
            errors.append('Missing export asset '+u.path)
            return await route.abort()
        return await route.fulfill(path=p)
    for mobile in [False,True]:
        ctx=await browser.new_context(service_workers='block',reduced_motion='reduce',locale='en-CA',
            is_mobile=mobile,has_touch=mobile,viewport=dict(width=390,height=844) if mobile else dict(width=1600,height=1000))
        await ctx.route('**/*',guard)
        page=await ctx.new_page()
        page.set_default_timeout(8000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        for route in (['/','/fr'] if mobile else pages):
            # The route must already be a known, preserved public page.
            if ORIGIN+route not in rows:raise ValueError('Missing page '+route)
            print('archive' if original else 'export', 'mobile' if mobile else 'desktop', route, file=sys.stderr, flush=True)
            await page.goto(SANDBOX+route)
            if original:await page.wait_for_timeout(175)
            state={}
            if mobile:
                await page.locator('button[aria-controls=mobile-menu]').click()
                await page.locator('#mobile-menu').wait_for()
                state['mobile_links']=await page.locator('#mobile-menu a').evaluate_all(LINKS)
                await page.locator('button[aria-controls=mobile-menu]').click()
                await page.locator('#mobile-menu').wait_for(state='hidden')
                await page.evaluate('window.scrollTo({top:820,behavior:"instant"})')
                await page.locator('body > .fixed.bottom-0 a').first.wait_for()
                state['mobile_ctas']=await page.locator('body > .fixed.bottom-0 a').evaluate_all(LINKS)
            else:
                if route in ('/','/fr'):
                    for idx,group in enumerate(['products','industries']):
                        btn=page.locator('header button[aria-controls^=submenu]').nth(idx)
                        await btn.hover()
                        selector='#'+await btn.get_attribute('aria-controls')
                        await page.locator(selector).wait_for()
                        state[group+'_links']=await page.locator(selector+' a').evaluate_all(LINKS)
                    await page.mouse.move(1,900)
                if await page.locator('form select').count():
                    state['calculator']=await page.evaluate(CALCULATE,route in ('/','/fr'))
                if await page.locator('button:has(h3)').count():state['answers']=await page.evaluate(FAQ)
                if await page.locator('#contact-name').count():state['fields']=await page.evaluate(FIELDS)
            if not state or not all(state.values()):raise ValueError('No interactive results for '+route)
            results[('mobile ' if mobile else 'desktop ')+route]=state
        await ctx.close()
    if errors:raise ValueError(errors[:12])
    return results,blocked

def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode('utf-8')).hexdigest()

async def run(args):
    rows={r['url']:r for r in map(json.loads,(ROOT/'archive/responses.jsonl').read_text().splitlines()) if r['status']==200}
    pages=samples(rows,args.quick)
    async with async_playwright() as pw:
        b=await pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--no-first-run',
            '--host-resolver-rules=MAP * ~NOTFOUND','--proxy-server=http://127.0.0.1:1'])
        app,denied=await inspect(b,rows,pages,None)
        local,attempted=await inspect(b,rows,pages,args.export.resolve())
        version=b.version
        try:
            await asyncio.wait_for(b.close(),timeout=10)
        except asyncio.TimeoutError:
            # All contexts have closed. Some Chrome versions exit before acknowledging shutdown.
            print('Chrome shutdown acknowledgement timed out after all comparisons',file=sys.stderr)
    totals=Counter()
    if attempted:raise ValueError('Unexpected export activity '+str(dict(attempted)))
    for p,data in app.items():
        for key,items in data.items():
            if local[p].get(key)!=items:
                bad=next(((a,b) for a,b in zip(items,local[p].get(key,[])) if a!=b),'different lengths')
                raise ValueError((p,key,bad))
            totals[key]+=len(items)
        if local[p]!=data:raise ValueError('Additional results on '+p)
    return dict(chrome=version,urls=len(pages),contextsCompared=len(app),matched=totals,
                source='Original captured scripts and independent export. Disk responses only, no form submissions.',
                calculator='All 6 unit types, 5 periods, 4 fee combinations and counts 1 to 50 on each homepage. Counts 1, 4, 5, 19, 20, 50 on other calculator pages.',
                originalBlocked=denied,exportBlocked=attempted,
                digest='SHA-256 of JSON-encoded states with sorted keys, independently matched.',
                results={k:dict(matched={j:len(v) for j,v in state.items()},sha256=digest(state)) for k,state in app.items()})

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export',type=Path)
    parser.add_argument('--quick',action='store_true',help='Only home, FAQ, contacts and standalone calculator')
    print(json.dumps(asyncio.run(run(parser.parse_args())),ensure_ascii=False,indent=2))
