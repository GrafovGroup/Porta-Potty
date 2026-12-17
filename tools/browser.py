#!/usr/bin/env python3
"""Open each rebuilt path, both viewports, with all off-machine traffic blocked."""
from pathlib import Path
import argparse,asyncio,time,json,collections,sys,csv,re
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1]
TEST="""async () => {
 const images=[...document.images], bad=[];
 await Promise.all(images.map(async img=>{
   img.loading="eager";
   try {await img.decode();if(img.naturalWidth===0) throw Error('empty')}
   catch(e){bad.push(img.currentSrc||img.src)}
 }));
 await document.fonts.ready;
 const bounds=document.documentElement, h=document.querySelector('h1');
 const refs=Array.from(document.links, a=>a.href);
 const outside=refs.filter(h=>/^https?:\\/\\/(www\\.)?porta-potty\\.ca/i.test(h));
 const local=refs.filter(h=>h.startsWith(location.origin+'/')).map(h=>h.substring(location.origin.length));
 const missing=Array.from(document.querySelectorAll('a[href^="#"]')).filter(n=>n.hash&&!document.getElementById(decodeURIComponent(n.hash.slice(1)))).map(n=>n.hash);
 const errors = [...document.fonts].filter(f=>f.status=='error').map(f=>f.family);
 const lang=document.documentElement.lang;
 const width=innerWidth;
 const overflow=[];
 for (const elem of document.querySelectorAll('h1,h2,h3,p,button,a.btn,th,td,figcaption,form,footer,label,summary,blockquote,article li')) {
   if(elem.closest('[inert], [hidden], .submenu, [role=dialog]') || !elem.offsetWidth)continue;
   if (getComputedStyle(elem).position==='absolute' && elem.offsetWidth<=2) continue;
   const box=elem.getBoundingClientRect();
   if(box.left>=-2 && box.right<=width+2)continue;
   let parent=elem.parentElement, scrollable=false;
   while(parent && parent!==document.body) {
     const ox=getComputedStyle(parent).overflowX;
     if((ox==='auto'||ox==='scroll') && parent.scrollWidth>parent.clientWidth){scrollable=true;break}
     parent=parent.parentElement;
   }
   if(!scrollable)overflow.push(elem.tagName+' '+elem.innerText?.slice(0,32)+' '+Math.floor(box.left)+'–'+Math.ceil(box.right))
 }
 const video=[];
 for (const v of document.querySelectorAll('video')) {
   v.muted=true;
   try {
      await Promise.race([v.play(),new Promise((_,reject)=>setTimeout(()=>reject('timeout'),4000))]);
      const time=v.currentTime;
      await new Promise(r=>setTimeout(r,210));
      video.push({width:v.videoWidth,height:v.videoHeight,ready:v.readyState,duration:v.duration,advanced:v.currentTime>time,error:v.error?.code||0});
      // Finish reading the video before the next document replaces this one.
      v.pause();
   } catch(e){video.push({error:String(e)})}
 }
 const ld=[...document.querySelectorAll('script[type="application/ld+json"]')];ld.forEach(x=>JSON.parse(x.textContent));
 return {video,lang,title:document.title,h1:h?.textContent.trim(),height:bounds.scrollHeight,width,scrollWidth:bounds.scrollWidth,overflow:overflow.slice(0,4),
    js:!!document.querySelector('script[src="/interface.js"]'),fonts:[...document.fonts].filter(f=>f.status==='loaded').length,fontErrors:errors,
    images:images.length,bad,missing,outside,local,schemas:ld.length,links:refs.length,switch:document.querySelector('header nav a[class*="border-2"]')?.getAttribute('href')||''}
}"""

async def run(args):
    host=args.base.rstrip('/')
    assert re.fullmatch(r'http://127\.0\.0\.1:\d+',host)
    routes={'/'+p.parent.relative_to(args.export).as_posix().strip('.') for p in args.export.rglob('index.html')}
    urls=sorted(routes)
    if not args.paths_only:
        urls+=sorted(d['url'].split('.ca',1)[1] for d in map(json.loads,(ROOT/'archive/responses.jsonl').read_text().splitlines()) if d['url'].startswith('https://porta-potty.ca/') and d['status']==200 and d['mime']=='text/html' and '?' in d['url'])
    if args.sample:
        samples=Path(args.sample).read_text().splitlines()
        assert set(samples)<=set(urls)
        urls=sorted(set(samples))
    if args.limit:urls=urls[:args.limit]
    pairs={}
    for pair in csv.DictReader((ROOT/'docs/language-pairs.csv').open(encoding='utf-8-sig')):
        if pair['en_path'] and pair['fr_path']:pairs.update({pair['en_path']:pair['fr_path'],pair['fr_path']:pair['en_path']})
        for alias in pair.get('secondary_en','').split():pairs[alias]=pair['fr_path']
        for alias in pair.get('secondary_fr','').split():pairs[alias]=pair['en_path']
    viewports=[list(map(int,item.split('x'))) for item in args.sizes.split(',')]
    start=time.monotonic()
    results=[];problems=[];c=collections.Counter()
    args.out.parent.mkdir(exist_ok=True,parents=True)
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(channel='chrome',headless=True,args=[
          '--disable-background-networking','--proxy-server=http://127.0.0.1:1','--proxy-bypass-list=127.0.0.1',
          '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--disable-background-timer-throttling'])
        print(browser.version,len(urls),'URLs per viewport',flush=True)
        async def race(w,h):
            ctx=await browser.new_context(viewport={'width':w,'height':h},is_mobile=w<500,has_touch=w<500,device_scale_factor=1,reduced_motion='reduce',service_workers='block',locale='en-CA')
            async def reject(route):
                await route.abort()
            # Explicit interception also disables HTTP caching for this context.
            await ctx.route(re.compile(r'^(?!'+re.escape(host)+r'/|data:|blob:)'),reject)
            tasks=collections.deque(urls)
            async def worker():
                page=await ctx.new_page()
                issues=[]
                active=set()
                page.on('requestfinished',lambda r:active.discard(r))
                page.on('requestfailed',lambda r:active.discard(r))
                def request(r):
                    if r.method!='GET' or not r.url.startswith((host+'/','data:','blob:')):
                        issues.append(('nonlocal or non-GET',r.method,r.url))
                    c['requests']+=1;active.add(r)
                page.on('request',request)
                page.on('requestfailed',lambda r:issues.append(('failed',r.url,r.failure)))
                page.on('response',lambda r:issues.append(('http',r.status,r.url)) if r.status>=400 else None)
                page.on('pageerror',lambda e:issues.append(('script',str(e))))
                page.on('console',lambda m:issues.append(('console',m.text)) if m.type=='error' else None)
                retry=None
                while tasks or retry:
                    url=retry['url'] if retry else tasks.popleft();route=urlsplit(url).path
                    if retry:await asyncio.sleep(.2)
                    issues.clear();row=dict(url=url,viewport=w)
                    try:
                        response=await page.goto(host+url,wait_until='load',timeout=18000)
                        if not response or response.status!=200:issues.append(('status',response.status if response else None))
                        data=await asyncio.wait_for(page.evaluate(TEST),timeout=14)
                        for k in ('missing','bad','outside','fontErrors','overflow'):
                            if data[k]:issues.append((k,data[k]))
                        for k in (('js','title') if route=='/embed/calculator' else ('h1','js','title','fonts')):
                            if not data.get(k):issues.append(('empty',k))
                        if data['scrollWidth']>w+1 or data['width']!=w:issues.append(('width',data['scrollWidth'],data['width']))
                        if data['lang']!=('fr-CA' if route=='/fr' or route.startswith('/fr/') or 'lang=fr' in url else 'en-CA'):issues.append(('lang',data['lang']))
                        if route in ['/','/fr']:
                            vid=data['video']
                            row['video']=vid
                            if len(vid)!=1 or any(v['error'] or not v['advanced'] or v['ready']<2 or not v['width'] for v in vid):issues.append(('video',vid))
                        if route in pairs and data['switch']!=pairs[route]:issues.append(('switch',data['switch'],pairs[route]))
                        for dest in set(data['local']):
                            if urlsplit(dest).path not in routes:issues.append(('link',dest))
                        for k in ('height','scrollWidth','images','fonts','links','schemas','switch'):row[k]=data[k]
                        # Chrome may start a tab-icon GET after the load event. Let it finish before navigating.
                        await asyncio.sleep(.035)
                        until=time.monotonic()+2
                        while active and time.monotonic()<until:await asyncio.sleep(.01)
                        if active:issues.append(('in-flight', [r.url for r in active]))
                        if retry:await asyncio.sleep(.2)
                        if not retry and issues and all(x[0]=='failed' and x[2]=='net::ERR_ABORTED' for x in issues):
                            retry=dict(row,cancelled=list(issues));continue
                        if data['local']:c['internal_links']+=len(data['local'])
                    except Exception as error:issues.append(('exception',str(error)[:300]))
                    if retry:
                        c['retried_navigations']+=1;row['initial_cancellations']=retry['cancelled'];retry=None
                    row['issues']=list(issues)
                    if issues:
                        if len(problems)<4:print(row,flush=True)
                        problems.append(row)
                    results.append(row)
                    if len(results)%200==0:print(len(results),len(problems),'problem pages',round(time.monotonic()-start,2),'s',flush=True)
            await asyncio.gather(*(worker() for _ in range(args.workers)))
            await ctx.close()
        for w,h in viewports:await race(w,h)
        summary={'browser':'Google Chrome '+browser.version,'viewports':viewports,'paths':len(routes),'tests':len(results),'problems':len(problems),**c}
        args.out.write_text(json.dumps({'summary':summary,'checks':sorted(results,key=lambda x:(x['url'],x['viewport']))},ensure_ascii=False,separators=(',',':'))+'\n')
        print('All measured',summary,flush=True)
        try:await asyncio.wait_for(browser.close(),timeout=8)
        except asyncio.TimeoutError:print('Chrome close timed out after saving results',flush=True)
    print(summary,round(time.monotonic()-start,2),'s',flush=True)
    if problems:
        print(problems[:2])
        sys.exit(1)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base');p.add_argument('export',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--sample')
    p.add_argument('--limit',type=int);p.add_argument('--workers',type=int,default=6)
    p.add_argument('--sizes',default='1440x960,390x844')
    p.add_argument('--paths-only',action='store_true')
    asyncio.run(run(p.parse_args()))
