#!/usr/bin/env python3
"""Read-only public capture. Run in a new directory. Never overwrite an existing good body."""
from pathlib import Path
import gzip, time, hashlib, json, csv, re, html, sys, threading, datetime as dt
import concurrent.futures as cf
from urllib.parse import urljoin, urlsplit, parse_qs, urldefrag, unquote
from collections import defaultdict, Counter
import requests
from lxml import html as lh

ORIGIN='https://porta-potty.ca'
HOSTS={'porta-potty.ca','www.porta-potty.ca'}
SAFE_HEADERS='content-type content-language cache-control last-modified etag vary link location content-encoding x-robots-tag'.split()
START=['/', '/fr','/contact','/fr/contact','/free-cost-calculator','/toronto','/fr/toronto','/locations','/fr/emplacements','/robots.txt','/sitemap.xml','/sitemap-images.xml','/llms.txt','/llms-full.txt','/favicon.ico','/site.webmanifest','/manifest.json','/sitemap_index.xml','/feed.xml','/rss.xml','/blog/rss.xml','/404','/index.html','/fr/','https://www.porta-potty.ca/','http://www.porta-potty.ca/','http://porta-potty.ca/']
ARCH=Path('archive')
STATE=ARCH/'responses.jsonl'
local=threading.local()
lock=threading.Lock()
last=0
def get(url):
    global last
    if not hasattr(local,'client'):
        local.client=requests.Session()
    s=local.client
    for attempt in range(4):
        with lock:
            time.sleep(max(0,last+.128-time.monotonic()))
            last=time.monotonic()
        s.cookies.clear()
        try:
            r=s.get(url,timeout=35,allow_redirects=False,headers={'User-Agent':'Mozilla/5.0 (compatible; Porta-Potty public preservation/1.0)','Accept':'*/*'})
            if (r.status_code>=500 or r.status_code==429) and attempt<3:
                time.sleep(max(4*2**attempt,int(r.headers.get('Retry-After','0'))))
                continue
            return r.content,dict(url=url,status=r.status_code,headers={k:r.headers[k] for k in SAFE_HEADERS if k in r.headers},mime=r.headers.get('Content-Type','').split(';')[0],sha256=hashlib.sha256(r.content).hexdigest(),size=len(r.content),retrieved=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),redirect=urljoin(url,r.headers['Location']) if 'Location' in r.headers else '')
        except requests.RequestException as e:
            if attempt==3: raise
            time.sleep(3*2**attempt)

def location(d):
    url=d['url']; u=urlsplit(url)
    key=hashlib.sha256(url.encode()).hexdigest()[:24]
    if d['status']!=200 or u.netloc!='porta-potty.ca' or u.scheme!='https':
        ext='.html' if d['mime']=='text/html' else '.bin'
        return ARCH/'observations'/str(d['status'])/(key+ext)
    if u.path=='/_next/image':
        q=parse_qs(u.query)
        return ARCH/'variants'/(key+('.jpg' if d['mime']=='image/jpeg' else Path(q['url'][0]).suffix))
    if u.query:
        return ARCH/'queries'/(key+('.html' if d['mime']=='text/html' else Path(u.path).suffix))
    if not re.fullmatch(r'/[a-zA-Z0-9_./~%-]*',u.path) or '..' in u.path:
        raise ValueError(url)
    p=Path('site')/u.path.lstrip('/')
    return p/'index.html' if d['mime']=='text/html' else p

def write(p,body):
    p.parent.mkdir(exist_ok=True,parents=True)
    if p.exists() and p.read_bytes()!=body: raise ValueError('collision '+str(p))
    if not p.exists(): p.write_bytes(body)

def records():
    return {d['url']:d for d in map(json.loads,STATE.read_text().splitlines())} if STATE.exists() else {}
def save(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.part');tmp.write_text(''.join(json.dumps(d,ensure_ascii=False,sort_keys=True)+'\n' for d in data));tmp.replace(path)
def discover(d,add):
    source=d['url']
    def note(value,kind):
        if value: add(html.unescape(value),source,kind)
    if d['redirect']: note(d['redirect'],'redirect')
    for v in re.findall('<([^>]+)>',d['headers'].get('link','')):note(v,'preload-header')
    if d['status']!=200: return
    mime=d['mime']
    if not (mime.startswith('text/') or any(k in mime for k in ['xml','json','javascript'])):return
    body=Path(d['path']).read_text()
    if mime=='text/html':
        dom=lh.fromstring(body)
        d['language']=dom.get('lang','')
        for n in dom.xpath('//*[@href or @src or @srcset or @imagesrcset or @poster or @data-src or @data-srcset]'):
            for attr in ('href','src','poster','data-src'):
                note(n.get(attr),n.tag+'-'+attr)
            for attr in ('srcset','imagesrcset','data-srcset'):
                for row in n.get(attr,'').split(','):
                    if row.strip():note(row.split()[0],attr)
        for n in dom.xpath('//meta[@content]'):
            if n.get('property','').endswith((':image',':url')) or n.get('name','').endswith(':image'):note(n.get('content'),'meta')
        for block in dom.xpath('//script[@type="application/ld+json"]/text()'):
            for url in re.findall(r'https?://[^\s"<>]+',block):note(url,'schema')
        for f in re.findall(r'(?:_next/)?static/(?:chunks|media)/[\w.~/-]+\.(?:js|css|woff2)',body): note('/_next/'+f.replace('_next/',''),'hydration')
    if 'xml' in mime or 'plain' in mime or 'json' in mime:
        for url in re.findall(r'https?://(?:[\w.-]+\.)?porta-potty\.ca[^\s"<>]*',body):note(url,'discovery')
    if 'css' in mime or 'html' in mime:
        for v in re.findall(r'''(?:url\(\s*|@import\s+)['"]?([^)'"\s]+)''',body):note(v,'css')
    clean=body.replace(r'\"','"').replace(r'\/','/').replace(r'\u0026','&')
    for v in re.findall(r'''["'(](/(?:images/|fonts/|icons/|videos/|downloads/|_next/image\?)[^"'\s<>)}]+)''',clean):
        if '.' in v and '$' not in v: note(v,'embedded-media')
    if 'javascript' in mime or 'html' in mime:
        for v in re.findall(r'''["'`](/(?:[\w.-]+/)*[\w.-]+(?:\?[\w%&=.-]+)?)["'`]''',clean):
            if v.startswith(('/_next/','/images/','/icons/','/fonts/','/videos/')):continue
            if ('javascript' in mime and not v.startswith(('/_','/api','/admin','/a/')) and re.fullmatch(r'/[a-z0-9-]+(?:/[a-z0-9-]+)*',v)) or v.startswith(('/fr','/locations','/quote','/blog','/portable','/guides','/industries','/free-cost','/buy-','/contact')) or v.endswith(('.png','.jpg','.webp','.pdf','.ico','.svg','.js','.json','.txt','.mp4','.woff2')):note(v,'script-literal')

def main(extra):
    found=defaultdict(set); other=defaultdict(set); done=records()
    def add(v,source,kind):
        if v.startswith(('data:','javascript:','blob:')):return
        url=urldefrag(urljoin(source if source.startswith('http') else ORIGIN+'/',v.strip())).url.replace("'",'%27')
        u=urlsplit(url)
        if u.hostname not in HOSTS or u.scheme not in ['http','https'] or u.path.startswith(('/admin','/api','/login','/logout','/auth','/dashboard')) or u.path.startswith('/track/') or re.search(r'[^a-zA-Z0-9/._~?=&%:+-]',url) or '..' in u.path or (u.query and not set(parse_qs(u.query))<=set('w url q v city type use product province service mode model lang'.split())):
            other[url].add((source,kind))
            return
        if not u.path:url=ORIGIN+'/' if url==ORIGIN else url+'/'
        found[url].add((source,kind))
        if u.path=='/_next/image':
            raw=parse_qs(u.query).get('url',[''])[0]
            if raw.startswith('/'):add(raw,source,'image-original')
    for v in START:add(v,'seed','public')
    for name in extra:
        if name.startswith('--'):continue
        for v in Path(name).read_text().splitlines():
            if v and not v.startswith('#'): add(v,str(Path(name).name),'additional')
    if done and all((ARCH/f).exists() for f in ('sources-apex.csv.gz','sources-www.csv.gz','outbound.csv')):
        for f in ('sources-apex.csv.gz','sources-www.csv.gz','outbound.csv'):
            with (gzip.open(ARCH/f,'rt',encoding='utf8',newline='') if f.endswith('.gz') else (ARCH/f).open(encoding='utf8',newline='')) as prior:
                for r in csv.DictReader(prior):
                    table=other if f=='outbound.csv' else found
                    table[r['url']].add((r['source'],r['discovery']))
        for u,d in done.items():
            if u not in found:discover(d,add)
    else:
        for r in list(done.values()):discover(r,add)
    for u in sorted(found):
        if '--aliases' in sys.argv and u.startswith(ORIGIN+'/') and not u.endswith('/') and u in done and done[u]['status']==200 and done[u]['mime']=='text/html':
            add(u.replace(ORIGIN,'https://www.porta-potty.ca'),u,'host-alias')
    with cf.ThreadPoolExecutor(4) as pool:
        while True:
            batch=[u for u in found if u not in done]
            if not batch:break
            print('Wave',len(batch),'known',len(done),flush=True)
            for url,(body,r) in zip(batch,pool.map(get,batch)):
                p=location(r);write(p,body);r['path']=str(p)
                done[url]=r
                discover(r,add)
                if r['status']!=200:print(url,r['status'],r['redirect'],flush=True)
                if len(done)%25==0:print(len(done),'found',len(found),flush=True); save(STATE,done.values())
            save(STATE,done.values())
    for url,r in done.items():
        r['sources']=sorted(set(v for _,v in found[url]))
        r['source_count']=len(found[url])
        t=url;seen=set()
        while t in done and done[t]['redirect'] and t not in seen:
            seen.add(t);t=done[t]['redirect']
        r['final_url']=t
    save(STATE,[done[k] for k in sorted(done)])
    for name,table in [('sources-apex',{u:s for u,s in found.items() if urlsplit(u).netloc=='porta-potty.ca'}),
                       ('sources-www',{u:s for u,s in found.items() if urlsplit(u).netloc=='www.porta-potty.ca'}),('outbound',other)]:
        with (gzip.open(ARCH/(name+'.csv.gz'),'wt',encoding='utf8',newline='') if name.startswith('sources-') else (ARCH/(name+'.csv')).open('w',encoding='utf8',newline='')) as f:
            writer=csv.writer(f);writer.writerow(['url','source','discovery'])
            for url in sorted(table):
                for source,kind in sorted(table[url]):writer.writerow([url,source,kind])
    print(Counter((d['status'],d['mime']) for d in done.values()))
if __name__=='__main__':main(sys.argv[1:])
