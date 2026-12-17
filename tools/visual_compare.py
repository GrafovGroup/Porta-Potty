#!/usr/bin/env python3
"""Compare each successful live base render with a loopback-only offline reconstruction.
Requires Pillow, Playwright and Chrome. Use --save for disposable local screenshots.
"""
import argparse
import asyncio
import csv
import hashlib
import io
import json
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit
from PIL import Image, ImageChops
from playwright.async_api import async_playwright
from visual import REF, MEASURE, ORIGIN, SETTLE, HERO_FRAME

GEOMETRY = ('x','y','width','height')
STYLES = ('fontFamily','fontSize','fontWeight','lineHeight','letterSpacing','color','backgroundColor',
          'borderRadius','padding','margin','gap','display','position','maxWidth','gridTemplateColumns','textTransform')

def compare_layout(a,b):
    original,current=a['components'],b['components']
    common=sorted(original.keys() & current.keys())
    boxes,css={},{}
    for key in common:
        left,right=original[key],current[key]
        diff={prop:round(right[prop]-left[prop],3) for prop in GEOMETRY if abs(left[prop]-right[prop])>1}
        changes={p:[left[p],right[p]] for p in STYLES if left[p]!=right[p]}
        if diff:boxes[key]=diff
        if changes:css[key]=changes
    return dict(componentsCompared=len(common),boxChanges=boxes,styleChanges=css,
            selectorsMissing=sorted(original.keys()-current.keys()),selectorsAdded=sorted(current.keys()-original.keys()),
            scrollWidth=[a['scrollWidth'],b['scrollWidth']],scrollHeight=[a['scrollHeight'],b['scrollHeight']])

def compare_images(original,local):
    same=original==local
    with Image.open(io.BytesIO(original)) as a,Image.open(io.BytesIO(local)) as b:
        # Both JPEGs use the same browser encoder settings. Black bars, blank padding
        # or alignment corrections could disguise lost areas. Use the shared top-left
        # rectangle for RGB error and count unmatched rows separately.
        w,h=min(a.width,b.width),min(a.height,b.height)
        common=w*h
        total=a.width*a.height+b.width*b.height-common
        unmatched=total-common
        result=dict(localWidth=b.width,localHeight=b.height,heightDelta=b.height-a.height,
                equalJPEG=same,differentAreaPixels=unmatched,
                originalSHA256=hashlib.sha256(original).hexdigest(),localSHA256=hashlib.sha256(local).hexdigest())
        if same: return dict(result, meanChannelError=0, percentOver10=0, percentOver32=0)
        diff=ImageChops.difference(a.convert('RGB'),b.convert('RGB'))
        if diff.size!=(w,h):raise ValueError('Unexpected pixel bounds')
        r,g,b=diff.split()
        sums=sum((i%256)*n for i,n in enumerate(diff.histogram()))
        bins=ImageChops.lighter(ImageChops.lighter(r,g),b).histogram()
        result.update(meanChannelError=round(sums/(3*common),5),
                      percentOver10=round(100*(unmatched+sum(bins[11:]))/total,5),
                      percentOver32=round(100*(unmatched+sum(bins[33:]))/total,5))
        return result

async def screenshot(page,width):
    style=HERO_FRAME if width>1024 and await page.locator('video').count() else None
    raw=await page.screenshot(type='jpeg',quality=91,full_page=True,style=style,timeout=45000)
    with Image.open(io.BytesIO(raw)) as shot:
        extent=shot.width
        if extent>width:
            raw=await page.screenshot(type='jpeg',quality=91,full_page=True,
                clip=dict(x=0,y=0,width=width,height=shot.height),timeout=45000)
    return raw,extent

async def run(args):
    if args.save:args.save.mkdir(parents=True,exist_ok=True)
    source=json.loads((REF/'index.json').read_text(encoding='utf-8'))
    entries=[r for r in source if not r['state'] and r['status']==200]
    if args.only:entries=[r for r in entries if r['example'] in args.only]
    if not entries:raise ValueError('No matching base captures')
    layouts=json.loads((REF/'layout.json').read_text(encoding='utf-8'))
    sem=asyncio.Semaphore(args.jobs)
    pw=await async_playwright().start()
    try:
        async def single(row):
            async with sem:
                name=Path(row['image']).stem
                w,h=row['viewport']
                if not row['url'].startswith(ORIGIN+'/'):raise ValueError('Unexpected source URL')
                route=row['url'][len(ORIGIN):]
                local=args.base+route
                problems=[]
                result=dict(image=row['image'],path=route,device=row['device'],language=row['language'],
                        originalWidth=row['width'],originalHeight=row['height'],issues=problems,status=None)
                ctx=await browser.new_context(viewport=dict(width=w,height=h),device_scale_factor=1,
                      locale=row['language']+'-CA',timezone_id='America/Toronto',service_workers='block',
                      is_mobile=row['device']=='mobile',has_touch=row['device']=='mobile',reduced_motion='reduce')
                async def guard(handler):
                    req=handler.request
                    if req.method!='GET' or not req.url.startswith(args.base+'/'):
                        problems.append(['blocked',req.method,req.url])
                        return await handler.abort('blockedbyclient')
                    await handler.continue_()
                try:
                    await ctx.route('**/*',guard)
                    page=await ctx.new_page()
                    page.on('pageerror',lambda e:problems.append(['pageerror',str(e)]))
                    page.on('response',lambda r:problems.append(['http',r.status,r.url.removeprefix(args.base)]) if r.status>=400 else None)
                    page.on('console',lambda msg:problems.append(['console',msg.text]) if msg.type=='error' else None)
                    response=await page.goto(local,wait_until='load',timeout=45000)
                    result['status']=response.status
                    if response.status!=200:
                        print(name,response.status,flush=True)
                        return result
                    await page.wait_for_timeout(360)
                    detail=await page.evaluate(SETTLE)
                    if detail['problems'] or detail['hidden']:problems.append(detail)
                    if detail['videos']:
                        await page.screenshot(type='jpeg',quality=91)
                        await page.wait_for_timeout(1800)
                    measured=await page.evaluate(MEASURE)
                    result.update(compare_layout(layouts[name],measured))
                    raw,result['localChromeExtent']=await screenshot(page,w)
                    reference=REF/row['image']
                    result['originalChromeExtent']=row.get('chromeExtent',row['width'])
                    result.update(await asyncio.to_thread(compare_images,reference.read_bytes(),raw))
                    if args.save:(args.save/reference.name).write_bytes(raw)
                    if result['heightDelta'] or result['percentOver10']>=1:
                        # Isolate the effect of mobile layout repairs in a disposable local tab.
                        # Preserve the actual build result above as the primary comparison.
                        disabled=await page.evaluate("""async()=>{
                            const link=document.querySelector('link[rel="stylesheet"][href="/interface.css"]');
                            if(!link)return false;
                            link.disabled=true;
                            await document.fonts.ready;
                            await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
                            return true;
                        }""")
                        if disabled:
                            control,extent=await screenshot(page,w)
                            audit=await asyncio.to_thread(compare_images,reference.read_bytes(),control)
                            result.update(withoutInterfaceHeightDelta=audit['heightDelta'],
                                withoutInterfacePercentOver10=audit['percentOver10'],
                                withoutInterfaceMeanChannelError=audit['meanChannelError'],
                                withoutInterfaceExtent=extent)
                            if args.save:(args.save/(name+'-control.jpg')).write_bytes(control)
                    print(name,'Δh',result['heightDelta'],'MAE',result['meanChannelError'],
                        'over10',result['percentOver10'],'%',len(problems),'issues',flush=True)
                except Exception as error:
                    problems.append(['exception',str(error)])
                finally:
                    await ctx.close()
                return result
        rows=[]
        for start in range(0,len(entries),36):
            browser=await pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--no-first-run'])
            version=browser.version
            rows.extend(await asyncio.gather(*(single(r) for r in entries[start:start+36])))
            try:
                await asyncio.wait_for(browser.close(),timeout=10)
            except asyncio.TimeoutError:
                # Chrome can exit without acknowledging shutdown after many contexts.
                # Each individual tab and context has already been closed above.
                print('Timed out awaiting Chrome shutdown acknowledgement',flush=True)
        # Write all results before shutting down the driver. Some browser
        # versions leave the transport open after the last tab has closed.
        report_results(args,version,entries,rows)
    finally:
        try:
            await asyncio.wait_for(pw.stop(),timeout=10)
        except asyncio.TimeoutError:
            print('Playwright driver shutdown acknowledgement timed out',flush=True)

def report_results(args,version,entries,rows):
    compared=[r for r in rows if 'equalJPEG' in r]
    def summarize(values):
        return dict(compared=len(values),byteIdentical=sum(r['equalJPEG'] for r in values),
            sameDimensions=sum(r['originalWidth']==r['localWidth'] and r['heightDelta']==0 for r in values),
            unchangedSharedBoxes=sum(not r['boxChanges'] for r in values),
            unchangedSharedStyles=sum(not r['styleChanges'] for r in values),
            medianMeanChannelError=median([r['meanChannelError'] for r in values]) if values else None,
            medianPercentOver10=median([r['percentOver10'] for r in values]) if values else None,
            underOnePercentOver10=sum(r['percentOver10']<1 for r in values))
    report=dict(browser=version,referenceBrowsers=sorted({r['chrome'] for r in entries}),
        requested=len(entries),rowsWithIssues=sum(bool(r['issues']) for r in rows),
        definitions=dict(meanChannelError='Average absolute RGB channel difference on shared top-left extent, 0 to 255.',
            percentOver10='Percent of union area with a channel difference greater than 10 or missing extent. No realignment.',
            percentOver32='Same rule with threshold 32.',heightDelta='Offline height minus reference height in CSS pixels.',
            boxChanges='Shared first matches with any x, y, width or height change greater than one CSS pixel. Values are signed deltas.',
            styleChanges='Different selected computed style values, [reference,offline]. Background image URLs excluded.',
            withoutInterface='Diagnostic second render with /interface.css disabled on height changes or >=1% differing pixels over 10. Primary results retain all offline changes.',
            localChromeExtent='Unclipped screenshot width. Image comparison is confined to viewport width at full document height.'),
        summary=summarize(compared),desktop=summarize([r for r in compared if r['device']=='desktop']),
        mobile=summarize([r for r in compared if r['device']=='mobile']),results=rows)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.with_suffix('.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    columns=['path','image','device','language','status','originalWidth','originalHeight','localWidth','localHeight',
         'heightDelta','originalChromeExtent','localChromeExtent','componentsCompared','boxChanges','styleChanges',
         'selectorsMissing','selectorsAdded','equalJPEG','meanChannelError','percentOver10','percentOver32',
         'withoutInterfaceHeightDelta','withoutInterfacePercentOver10','withoutInterfaceMeanChannelError',
         'issues']
    with args.out.with_suffix('.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow({k:' | '.join(map(str,v)) if isinstance(v,(dict,list)) else v for k,v in row.items()})
    print(report['summary'],'rows with issues',report['rowsWithIssues'])
    if len(compared)!=len(entries) or report['rowsWithIssues']:raise SystemExit(1)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='http://127.0.0.1:8796')
    parser.add_argument('--jobs',type=int,choices=range(1,7),default=3)
    parser.add_argument('--out',required=True,type=Path,help='Destination stem for .json and .csv reports')
    parser.add_argument('--save',type=Path,help='Optional scratch directory for local JPEGs')
    parser.add_argument('--only',nargs='+',help='Restrict to matching example names from the gallery')
    args=parser.parse_args()
    args.base=args.base.rstrip('/')
    address=urlsplit(args.base)
    if address.scheme!='http' or address.hostname!='127.0.0.1' or address.netloc!=f'127.0.0.1:{address.port}' or address.path or address.query or address.fragment:
        parser.error('Use http://127.0.0.1:PORT only')
    asyncio.run(run(args))
