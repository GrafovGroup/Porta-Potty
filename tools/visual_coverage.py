#!/usr/bin/env python3
"""Cross-check page structure, rendered references, JPEGs and offline gallery controls."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
from PIL import Image
from lxml import html
from playwright.sync_api import sync_playwright
from visual import REF, ROOT, ORIGIN

def read(name):
    return json.loads((REF/(name+'.json')).read_text(encoding='utf-8'))

def coverage():
    shots=read('index')
    observations=read('observations')
    sources={r['url']:r for r in map(json.loads,(ROOT/'archive/responses.jsonl').read_text(encoding='utf-8').splitlines())}
    examples={shot['url'][len(ORIGIN):] for shot in shots if not shot['state'] and shot['status']==200}
    families=defaultdict(list)
    for url,row in sorted(sources.items()):
        if not url.startswith(ORIGIN+'/') or row['status']!=200 or row['mime']!='text/html':continue
        tree=html.fromstring((ROOT/row['path']).read_text(encoding='utf-8'))
        signature=(tree.get('lang'),tuple(s.get('class') for s in tree.xpath('//section')),
                *(len(tree.xpath('//'+tag)) for tag in ['table','form','button','article']))
        families[signature].append(url[len(ORIGIN):])
    structure=[]
    for key,paths in families.items():
        covered=sorted(set(paths)&examples)
        if not covered:raise ValueError('Unrepresented layout on '+paths[0])
        structure.append(dict(language=key[0],sectionClasses=key[1],tables=key[2],forms=key[3],
           buttons=key[4],articles=key[5],urls=len(paths),galleryExamples=covered,paths=paths))
    activity={}
    for k in ['requests','blocked','links','renderedAssets']:
        items=sorted({v for r in observations.values() for v in r['activity'][k]})
        seen=Counter()
        for item in items:
            url=item.split('#')[0]
            if url in sources:
                seen[str(sources[url]['status'])]+=1
            elif k=='blocked':seen['denied by capture policy']+=1
            elif not url.startswith(ORIGIN+'/'):seen['external or non-HTTP']+=1
            else:raise ValueError('Missing first-party URL '+url)
        activity[k]=dict(unique=len(items),statusChoices=seen)
    by_digest=defaultdict(list)
    for shot in shots:
        p=REF/shot['image']
        with Image.open(p) as im:
            im.load()
            if im.size!=(shot['width'],shot['height']):raise ValueError(shot['image'])
        by_digest[hashlib.sha256(p.read_bytes()).hexdigest()].append(shot['image'])
    errors=[]
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--no-first-run',
            '--host-resolver-rules=MAP * ~NOTFOUND','--proxy-server=http://127.0.0.1:1'])
        browser=b.version
        for w,h in [(1440,900),(390,844)]:
            page=b.new_page(viewport={'width':w,'height':h},service_workers='block')
            page.set_default_timeout(5000)
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('requestfailed',lambda req:errors.append('Missing '+req.url))
            page.on('request',lambda req:errors.append('Unexpected '+req.url) if not req.url.startswith('file:') else None)
            page.goto((REF/'index.html').as_uri())
            def verify():
                page.wait_for_function('()=>document.querySelector("#shot").naturalWidth>0')
                if page.evaluate('()=>document.documentElement.scrollWidth>innerWidth'):raise ValueError('Gallery overflow')
            verify()
            page.locator('#mobile').click()
            page.locator('#fr').click()
            verify()
            if w<920:page.locator('#browse').click()
            page.locator('#query').fill('heated')
            page.locator('#kind').select_option('states')
            page.locator('#list button').first.click()
            page.locator('#zoom').click()
            if page.locator('#zoom').inner_text()!='Fit width':raise ValueError('Zoom not active')
            verify()
            page.close()
        b.close()
    if errors:raise ValueError(errors)
    return dict(chrome=browser,decoded=len(shots),uniqueDigests=len(by_digest),
                identicalSets=[v for v in by_digest.values() if len(v)>1],branding='Porta-Potty.ca',
                gallery='Local file view at 1440 × 900 and 390 × 844. Device, language, search, state filter, zoom, request failures and page errors checked.',
                browserActivity=activity,successfulHtml=sum(len(p) for p in families.values()),
                layoutGroups=len(structure),examples=len(examples),
                definition='Ordered section classes, HTML language, and counts of tables, forms, buttons and article elements. A structural cross-check, not proof of template identity.',
                structure=structure)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    report=coverage()
    args.out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print({k:v for k,v in report.items() if k!='structure'})
