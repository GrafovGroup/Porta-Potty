#!/usr/bin/env python3
"""Check the published tree and read evidence offline using the Python standard library."""
import hashlib,sys,csv,json,re
from pathlib import Path
from collections import Counter
from urllib.parse import urlsplit,urljoin,parse_qs,urldefrag
ROOT=Path(__file__).resolve().parents[1]
def check(cond,*msg):
    if not cond:raise ValueError(msg)
def digest(p):
    result=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''):result.update(chunk)
    return result.hexdigest()
def verify_manifest():
    files={}
    for line in (ROOT/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        digest_hex,rel=line.split('  ',1)
        check(rel not in files and not Path(rel).is_absolute() and '..' not in Path(rel).parts,rel)
        path=ROOT/rel
        check(not path.is_symlink() and path.resolve().is_relative_to(ROOT) and digest(path)==digest_hex,'checksum',rel)
        files[rel]=digest_hex
    print('Verified',len(files),'published files against SHA256SUMS')
    return files
def mapping(name):
    with (ROOT/'archive'/name).open(encoding='utf-8') as f:
        records=list(csv.DictReader(f)) if name.endswith('.csv') else list(map(json.loads,f))
    byurl={r['url']:r for r in records}
    check(len(records)==len(byurl),'duplicate observations',name)
    return byurl
def validate():
    manifest=verify_manifest() if '--capture-only' not in sys.argv else {}
    def body(d):
        p=ROOT/d['path']
        check(p.stat().st_size==d['size'] and (manifest[d['path']] if manifest else digest(p))==d['sha256'],'body mismatch',d['path'])
    raw=mapping('responses.jsonl')
    rerun=mapping('recheck.csv')
    third=mapping('third-read.csv')
    probes=mapping('probes.jsonl')
    retests=mapping('probe-check.csv')
    check(raw.keys()==rerun.keys(),'incomplete second pass')
    check(probes.keys()==retests.keys(),'route checks')
    check({u for u,d in raw.items() if u.startswith('https://porta-potty.ca/') and d['status']==200}==set(third),'primary coverage')
    for source,second in ((raw,rerun),(probes,retests)):
        for u,d in source.items():
            body(d)
            r=second[u]
            expected=d.get('headers',{}).get('location',d.get('location',''))
            check(d['status']==int(r['status']) and r['sha256']==d['sha256'] and r['location']==expected and r['match']=='1','second pass',u)
            if u in probes and d['kind']=='slash':
                check(d['status']==308 and expected==urlsplit(u).path.rstrip('/'),'slash',u)
    print('Matched',len(raw),'URL reads and',len(probes),'separate route probes by status, redirect and digest')
    for u,c in third.items():
        primary=raw[u]
        check(int(c['status'])==primary['status']==200 and c['sha256']==primary['sha256'] and int(c['size'])==primary['size'] and c['match']=='1','third pass',u)
        alias=u.replace('://','://www.')
        host=raw.get(alias) or probes.get(alias)
        check(host['status']==301 and (host.get('redirect') or host.get('location'))==u,'www',u)
        if primary['mime']=='text/html' and '?' not in u and not u.endswith('/'):
            row=raw.get(u+'/') or probes.get(u+'/')
            check(row['status']==308 and urljoin(u+'/',row.get('redirect') or row.get('location'))==u,'slash alias',u)
    print('Matched',len(third),'successful primary responses to curl and checked all www destinations')
    first=mapping('representations.jsonl');second=mapping('representations-recheck.jsonl')
    check(first.keys()==second.keys(),'representations')
    mask=re.compile(rb'(\["\$","(?:\$L[a-f0-9]+|div)",")([\w-]{21})([vm]")')
    def stable(d):
        b=(ROOT/d['path']).read_bytes()
        matches=mask.findall(b)
        check(len(matches)==2 and matches[0][1]==matches[1][1] and [m[2] for m in matches]==[b'v"',b'm"'],'unexpected component keys',d['url'])
        return mask.sub(rb'\1\3',b)
    counts=Counter()
    for u,f in first.items():
        s=second[u]
        body(f);body(s)
        check(f['status']==s['status']==200 and s['mime']==f['mime'] and f['request']==s['request'],'header mismatch',u)
        if f['sha256']!=s['sha256']:
            check(f['mode']=='flight' and stable(f)==stable(s),'unexplained component changes',u)
            counts['only framework keys changed']+=1
        else:counts['byte identical']+=1
    print('Compared',len(first),'additional representations',dict(counts))
    for kind,subset in [('flight',[u for u in third if raw[u]['mime']=='text/html']),('browser',[u for u in third if '/_next/image?' in u])]:
        check(set(subset)=={u for u,v in first.items() if v['mode']==kind},'mode coverage',kind)
    with (ROOT/'docs/pages.csv').open(encoding='utf-8') as f:pages=list(csv.DictReader(f))
    check(set(d['path'] for d in pages)=={urlsplit(u).path for u in third if raw[u]['mime']=='text/html' and '?' not in u},'inventory')
    print('Verified coverage of',len(pages),'page records')
    with (ROOT/'docs/url-map.csv').open(encoding='utf-8') as f:inventory=list(csv.DictReader(f))
    check(len(inventory)==len(raw)+len(probes) and {d['url'] for d in inventory}==set(raw)|set(probes),'URL inventory')
    for d in inventory:
        entry=raw.get(d['url']) or probes[d['url']]
        check(d['sha256']==entry['sha256'] and d['file']==entry['path'] and d['status']==str(entry['status']),'inventory mismatch',d['url'])
        check(d['final'] in raw and not raw[d['final']]['redirect'],'redirect ends outside inventory',d['url'])
    city_product=(ROOT/'archive/seeds/city-product.txt').read_text().splitlines()
    check(len(set(city_product))==48*9*2 and all('https://porta-potty.ca'+p in third for p in city_product),'incomplete city routes')
    images={urlsplit(u).path:set() for u in third if u.startswith('https://porta-potty.ca/images/')}
    for u in third:
        parsed=urlsplit(u)
        if parsed.path=='/_next/image':
            q=parse_qs(parsed.query)
            check(q['q']==['75'],'quality',u)
            images[q['url'][0]].add(int(q['w'][0]))
    check(len(images)==87 and all(v=={32,48,64,96,128,256,384,640,750,828,1080,1200,1920,2048,3840} for v in images.values()),'responsive images')
    print('Verified 864 city-product paths and all 15 configured widths per photograph')
    gallery=ROOT/'recovery/reference'
    observations=json.loads((gallery/'observations.json').read_text(encoding='utf-8'))
    visited=set()
    for item in observations.values():
        for kind in ['links','renderedAssets','requests']:
            for url in item['activity'][kind]:
                if url.startswith('https://porta-potty.ca/'):
                    seen=urldefrag(url).url
                    check(seen in raw,'unrecorded live browser target',seen)
                    visited.add(seen)
    print('Reconciled',len(visited),'distinct first-party live browser references')
    with (ROOT/'archive/replayed/manifest.csv').open(encoding='utf-8') as f:replay=list(csv.DictReader(f))
    check(len(replay)==len(first)-len([u for u in first if first[u]['mode']=='browser']),'replay size')
    check({d['url'] for d in replay}=={u for u in first if first[u]['mode']=='flight'},'replay coverage')
    for item in replay:
        fname='archive/replayed/'+item['file']
        check(item['sha256']==(manifest[fname] if manifest else digest(ROOT/fname)),'rendered DOM',item['url'])
        check(item['copy_match']==item['headings_match']==item['link_count_match']=='1','replay comparison',item['url'])
    print('Verified',len(replay),'rendered documents and comparisons against the export')
    for name in ('browser','additional-widths'):
        report=json.loads((ROOT/'docs'/(name+'.json')).read_text(encoding='utf-8'))
        urls={u.split('.ca',1)[1] for u in third if raw[u]['mime']=='text/html'}
        details=report['checks']
        expected={(u,w) for u in urls for w,h in report['summary']['viewports']}
        check(len(details)==len(expected) and {(d['url'],d['viewport']) for d in details}==expected,'incomplete browser tests',name)
        check(all(not d['issues'] for d in details),'browser findings',name)
        print('Checked evidence for',len(details),'browser loads in',name)
if __name__=='__main__':validate()
