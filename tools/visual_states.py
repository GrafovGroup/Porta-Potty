#!/usr/bin/env python3
"""Replay all interaction screenshots and the 404s on a loopback-only build.
Use after the base screenshot comparison. No outside traffic or form delivery.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from visual import ORIGIN, REF, SETTLE, states
from visual_compare import compare_images

def run(args):
    groups=defaultdict(dict)
    for item in json.loads((REF/'index.json').read_text(encoding='utf-8')):
        if not item['state'] and item['status']==200:continue
        if args.only and item['example'] not in args.only:continue
        k=item['example'],item['language'],item['device']
        groups[k][item['state']]=item
    if args.save:args.save.mkdir(parents=True,exist_ok=True)
    rows=[]
    warnings=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--no-first-run'])
        version=browser.version
        for (example,lang,device),bundle in groups.items():
            info=next(iter(bundle.values()))
            w,h=info['viewport']
            path=info['url'].removeprefix(ORIGIN)
            local=args.base+path
            mobile=device=='mobile'
            ctx=browser.new_context(viewport={'width':w,'height':h},locale=lang+'-CA',
                timezone_id='America/Toronto',service_workers='block',is_mobile=mobile,
                has_touch=mobile,reduced_motion='reduce')
            def guard(route):
                r=route.request
                if r.method=='GET' and r.url.startswith(args.base+'/'):return route.continue_()
                warnings.append([path,'blocked',r.method,r.url])
                return route.abort()
            ctx.route('**/*',guard)
            page=ctx.new_page()
            page.set_default_timeout(6000)
            page.on('pageerror',lambda e:warnings.append([path,'script',str(e)]))
            def check_status(r):
                if r.status>=400 and not (r.url==local and info['status']==r.status):
                    warnings.append([path,r.url,r.status])
            page.on('response',check_status)
            response=page.goto(local,wait_until='load',timeout=30000)
            if response.status!=info['status']:raise ValueError('Wrong status on '+path)
            page.wait_for_timeout(360)
            detail=page.evaluate(SETTLE)
            if detail['problems'] or detail['hidden']:warnings.append([path,detail])
            if detail['videos']:page.wait_for_timeout(1600)
            def photo(state='',label='',full=False,motion='reduce'):
                if state:page.wait_for_timeout(460)
                item=bundle[state]
                image=REF/item['image']
                raw=page.screenshot(type='jpeg',quality=91,full_page=full,timeout=35000)
                if args.save:(args.save/image.name).write_bytes(raw)
                row=dict(image=item['image'],state=state,path=path,language=lang,device=device,
                    status=response.status,referenceScrollY=item['scrollY'],localScrollY=page.evaluate('scrollY'),
                    **compare_images(image.read_bytes(),raw))
                if row['localScrollY']!=row['referenceScrollY']:
                    scroll='y=>window.scrollTo({top:y,behavior:"instant"})'
                    page.evaluate(scroll,row['referenceScrollY'])
                    page.wait_for_timeout(400)
                    check=page.screenshot(type='jpeg',quality=91)
                    row['alignedPercentOver10']=compare_images(image.read_bytes(),check)['percentOver10']
                    page.evaluate(scroll,row['localScrollY'])
                if state=='stats':
                    # Compare the same scrolled hero with parallax enabled separately.
                    page.emulate_media(reduced_motion='no-preference')
                    page.evaluate("()=>window.dispatchEvent(new Event('scroll'))")
                    page.wait_for_timeout(480)
                    check=page.screenshot(type='jpeg',quality=91)
                    row['motionPercentOver10']=compare_images(image.read_bytes(),check)['percentOver10']
                    page.emulate_media(reduced_motion='reduce')
                rows.append(row)
                print(image.name,row['percentOver10'],'%',row['localScrollY']-row['referenceScrollY'],'px scroll delta',flush=True)
            if example=='error':photo(full=True)
            else:states(page,example,device,w,h,photo)
            ctx.close()
        browser.close()
    expected=[v['image'] for b in groups.values() for v in b.values()]
    if not expected or sorted(r['image'] for r in rows)!=sorted(expected):
        raise ValueError('State inventory mismatch')
    return dict(browser=version,issues=warnings,compared=len(rows),
                states=sum(bool(r['state']) for r in rows),errorPages=sum(r['status']==404 for r in rows),
                byteIdentical=sum(r['equalJPEG'] for r in rows),
                sameScrollY=sum(r['localScrollY']==r['referenceScrollY'] for r in rows),
                medianPercentOver10=median(r['percentOver10'] for r in rows),
                note='Uses the same pixel metrics as visual_compare.py. Playing videos are not synchronized.',
                results=rows)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='http://127.0.0.1:8796')
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--save',type=Path)
    parser.add_argument('--only',nargs='+')
    args=parser.parse_args()
    args.base=args.base.rstrip('/')
    if args.base!=f'http://127.0.0.1:{urlsplit(args.base).port}':
        parser.error('Use http://127.0.0.1:PORT only')
    report=run(args)
    args.out.parent.mkdir(exist_ok=True,parents=True)
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print({k:v for k,v in report.items() if k!='results'})
    if report['issues']:raise SystemExit(1)
