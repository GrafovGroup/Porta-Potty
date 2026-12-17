#!/usr/bin/env python3
"""Measure the effect of the reconstruction's narrow price-card line breaks.
Revert only that fix in temporary browser tabs. No site files are changed.
"""
import argparse
import asyncio
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
from visual import REF, ORIGIN, SETTLE
from visual_compare import compare_images, screenshot

PRODUCTS=('standard','flushable','accessible','trailer','construction-unit','winter','hand-wash','events','septic')
PROBE="""restoreOriginal=>{
    const price=document.querySelector('p.mt-2.text-4xl');
    if(!price)throw Error('Missing price');
    if(restoreOriginal){
        for(const br of price.querySelectorAll('wbr'))br.remove();
        price.style.overflowWrap='normal';
    }
    const card=price.parentElement;
    return {text:price.textContent,boxHeight:price.clientHeight,boxWidth:price.clientWidth,
        textOverflow:price.scrollWidth-price.clientWidth,cardOverflow:card.scrollWidth-card.clientWidth,
        pageWidth:document.documentElement.scrollWidth};
}"""

async def compare(args):
    samples=[r for r in json.loads((REF/'index.json').read_text()) if r['example'] in PRODUCTS and not r['state']]
    semaphore=asyncio.Semaphore(2)
    issues=[]
    async with async_playwright() as pw:
        b=await pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--no-first-run'])
        version=b.version
        async def item(row):
            async with semaphore:
                w,h=row['viewport']
                mobile=row['device']=='mobile'
                path=row['url'].removeprefix(ORIGIN)
                ctx=await b.new_context(viewport=dict(width=w,height=h),locale=row['language']+'-CA',
                    timezone_id='America/Toronto',service_workers='block',is_mobile=mobile,has_touch=mobile,
                    reduced_motion='reduce')
                async def guard(route):
                    r=route.request
                    if r.method=='GET' and r.url.startswith(args.base+'/'):return await route.continue_()
                    issues.append([path,r.method,r.url])
                    return await route.abort()
                await ctx.route('**/*',guard)
                page=await ctx.new_page()
                page.on('pageerror',lambda e:issues.append([path,str(e)]))
                response=await page.goto(args.base+path)
                if response.status!=200:raise ValueError('Missing route '+path)
                await page.wait_for_timeout(360)
                detail=await page.evaluate(SETTLE)
                if detail['problems'] or detail['hidden']:issues.append([path,detail])
                fixed=await page.evaluate(PROBE,False)
                original=await page.evaluate(PROBE,True)
                for measurement in (fixed,original):
                    measurement['pageOverflow']=max(0,measurement['pageWidth']-w)
                if fixed['text']!=original['text']:raise ValueError('Price text changed on '+path)
                data,extent=await screenshot(page,w)
                metrics=await asyncio.to_thread(compare_images,(REF/row['image']).read_bytes(),data)
                await ctx.close()
                return dict(image=row['image'],path=path,device=row['device'],offline=fixed,control=original,
                            controlExtent=extent,controlVersusLive=metrics)
        results=await asyncio.gather(*(item(r) for r in samples))
        try:await asyncio.wait_for(b.close(),timeout=10)
        except asyncio.TimeoutError:print('Chrome exit acknowledgement timed out after contexts closed')
    if len(results)!=36:raise ValueError('Incomplete product sample')
    return dict(chrome=version,issues=issues,compared=len(results),
        definition='Offline is the actual export. Control removes only the discretionary price breaks and emergency wrapping in disposable tabs. Overflow fields show extra CSS pixels. Image metrics compare controls to the original captures.',
        changedHeights=sum(r['offline']['boxHeight']!=r['control']['boxHeight'] for r in results),
        worstControlPercentOver10=max(r['controlVersusLive']['percentOver10'] for r in results),
        results=results)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='http://127.0.0.1:8796')
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    args.base=args.base.rstrip('/')
    if args.base!=f'http://127.0.0.1:{urlsplit(args.base).port}':
        parser.error('Use http://127.0.0.1:PORT only')
    report=asyncio.run(compare(args))
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print({k:v for k,v in report.items() if k!='results'})
    if report['issues']:raise SystemExit(1)
