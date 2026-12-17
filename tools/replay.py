#!/usr/bin/env python3
"""Render the captured Next.js responses from disk in an isolated Chrome profile.
No external requests, form actions, tracking, API calls or link prefetch are forwarded.
Writes separate UTF-8 post-hydration DOM evidence, including the original scripts.
"""
from pathlib import Path
from urllib.parse import urlsplit,urldefrag
from playwright.async_api import async_playwright
import argparse, asyncio, collections, csv, hashlib, json, re
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
ORIGIN='https://porta-potty.ca'
BOX='https://replay.invalid'
def read(name):
    with (ROOT/'archive'/name).open(encoding='utf8') as f:
        return {r['url']:r for r in map(json.loads,f) if r['status']==200}
def parse(s):
    doc=html.fromstring(s)
    for el in doc.xpath('//script|//style|//noscript|//template|//*[@hidden]|//*[contains(concat(" ", @class, " "), " faq-answer ")]'):
        el.drop_tree()
    def text(t):return re.sub(r'\s+|\u200b|\u00ad','',t)
    body=text(doc.find('body').text_content())
    headings=[text(e.text_content()) for e in doc.xpath('//h1|//h2|//h3|//h4|//h5|//h6')]
    return body,headings,doc.xpath('//a/@href')
async def main(args):
    records=read('responses.jsonl')
    reps=read('representations.jsonl')
    paths={u[len(ORIGIN):]:r for u,r in records.items() if r['mime']=='text/html'}
    assets={u[len(ORIGIN):]:reps.get(u,r) if u.startswith(ORIGIN+'/_next/image?') else r for u,r in records.items() if r['mime']!='text/html'}
    tasks=collections.deque(sorted(paths))
    if args.limit:tasks=collections.deque(list(tasks)[:args.limit])
    root=args.output
    root.mkdir(exist_ok=False,parents=True)
    rows=[];blocked=collections.Counter();missing=set();errors=[]
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--proxy-server=http://127.0.0.1:1','--host-resolver-rules=MAP * ~NOTFOUND'])
        ctx=await browser.new_context(service_workers='block',viewport=dict(width=1440,height=960),locale='en-CA',timezone_id='America/Toronto',reduced_motion='reduce')
        async def guard(route):
            req=route.request;url=urlsplit(req.url)
            if (not req.url.startswith(BOX+'/') or req.method!='GET' or url.path.startswith(('/admin','/api'))
                or req.resource_type not in {'document','script','image','media','font','stylesheet','manifest','other'}
                or '_rsc=' in url.query or req.headers.get('purpose')=='prefetch' or 'next-router-prefetch' in req.headers):
                blocked[req.resource_type]+=1
                return await route.abort()
            path=req.url[len(BOX):]
            data=(paths if req.resource_type=='document' else assets).get(path)
            if not data:
                missing.add(path)
                return await route.abort()
            p=ROOT/data['path']
            if not p.resolve().is_relative_to(ROOT):raise ValueError('Path outside repository')
            mime=data['mime']
            return await route.fulfill(path=p,content_type=mime+('; charset=utf-8' if mime in ('text/html','text/css','application/javascript') else ''))
        await ctx.route('**/*',guard)
        async def rendered_home(route):
            # Compare final counters with the local script's own result, not the zeroes before animation.
            local=await browser.new_context(service_workers='block',viewport=dict(width=1440,height=960),reduced_motion='reduce')
            async def serve(handler):
                r=handler.request
                if r.method!='GET' or not r.url.startswith(BOX+'/'):return await handler.abort()
                f=(args.export/urlsplit(r.url).path[1:]).resolve()
                if f.is_dir():f=f/'index.html'
                if not f.is_relative_to(args.export.resolve()) or not f.is_file():return await handler.abort()
                return await handler.fulfill(path=f)
            await local.route('**/*',serve)
            page=await local.new_page()
            await page.goto(BOX+route,timeout=28000)
            await page.wait_for_timeout(250)
            content=await page.content()
            await local.close()
            return content
        async def worker():
            page=await ctx.new_page()
            page.on('pageerror',lambda err:errors.append((page.url,str(err)[:240])))
            while tasks:
                route=tasks.popleft()
                await page.goto(BOX+route,timeout=28000)
                await page.wait_for_function('Array.isArray(self.__next_f) && !!document.body',timeout=9000)
                await page.wait_for_timeout(2550 if route in ('/','/fr') else 200)
                markup=await page.content()
                dst=root/(hashlib.sha256(route.encode()).hexdigest()[:24]+'.html.txt')
                dst.write_bytes(markup.encode())
                live,headings,links=parse(markup)
                for href in links:
                    target=urldefrag(href).url
                    if target.startswith('/') and ORIGIN+target not in all_urls:missing.add(target)
                export=args.export/urlsplit(route).path.lstrip('/')/'index.html'
                if route=='/embed/calculator?lang=fr':export=args.export/'embed/calculator-fr.html'
                copy,other,local=parse(await rendered_home(route) if route in ('/','/fr') else export.read_text(encoding='utf-8'))
                matches=live==copy
                if not matches:
                    idx=next((i for i,(a,b) in enumerate(zip(live,copy)) if a!=b),min(len(live),len(copy)))
                    if sum(1 for row in rows if not row['copy_match'])<8:print('body',route,idx,live[max(0,idx-18):idx+36],copy[max(0,idx-18):idx+36],flush=True)
                rows.append(dict(url=ORIGIN+route,file=dst.name,sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),text_sha256=hashlib.sha256(live.encode()).hexdigest(),copy_match=int(matches),headings_match=int(headings==other),headings=len(headings),links=len(links),link_count_match=int(len(links)==len(local))))
                if len(rows)%100==0:print('Replayed',len(rows),flush=True)
        all_urls={json.loads(v)['url'] for v in (ROOT/'archive/responses.jsonl').read_text().splitlines()}
        await asyncio.gather(*(worker() for i in range(args.jobs)))
        await ctx.close()
        version=browser.version
        await browser.close()
    with (root/'manifest.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(sorted(rows,key=lambda r:r['url']))
    summary=dict(browser=version,width=1440,height=960,urls=len(rows),matches={k:sum(i[k] for i in rows) for k in ['copy_match','headings_match','link_count_match']},unrecorded=sorted(missing),page_errors=errors,blocked_by_type=dict(blocked))
    (root/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(summary)
    if errors or missing:raise SystemExit('Reconcile the unexpected results.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('export',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--limit',type=int);p.add_argument('--jobs',type=int,default=4)
    asyncio.run(main(p.parse_args()))
