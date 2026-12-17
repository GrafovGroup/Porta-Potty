"""Close gaps using the published product, city, image and language route builders."""
import re,html,json,sys
from pathlib import Path
from urllib.parse import urlsplit,quote,unquote,parse_qs
from collections import defaultdict
from capture import ORIGIN,records
urls=defaultdict(set)
def add(s,kind):
    urls[kind].add(s)
for p in ['/fr/404','/fr/robots.txt','/fr/sitemap.xml','/fr/llms.txt','/sitemap-index.xml','/sitemap.txt','/image-sitemap.xml','/en','/fr-ca','/en-ca','/sitemap.xml.gz','/sitemap-0.xml','/sitemap-locations.xml','/blog/feed.xml','/feed','/favicon-32x32.png','/humans.txt','/apple-touch-icon.png','/apple-touch-icon-precomposed.png','/fr/calculateur-de-couts','/fr/calculateur-gratuit','/fr/locations','/toronto/standard-portable-toilet','/locations/toronto','/fr/emplacements/toronto','/locations/toronto/standard-portable-toilet','/locations/toronto/weddings-events','/locations/toronto/construction-rental','/fr/emplacements/toronto/location-evenement','/fr/emplacements','/emplacements','/sitemap-index.xml','/index.htm']:
    add(p,'discovery')
for s in ['/embed/calculator','/embed/calculator?lang=en','/embed/calculator?lang=fr']:
    add(s,'embed')
for p in re.findall(r'<loc>https://porta-potty.ca(.*?)</loc>',Path('site/sitemap.xml').read_text()):
    if p and p!='/fr':add(p[3:] if p.startswith('/fr/') else '/fr'+p,'language-alias')
    for stem in ['/blog/','/fr/blogue/']:
        if p.startswith(stem):add(('/fr/blogue/' if stem=='/blog/' else '/blog/')+p.split('/')[-1],'language-alias')
bundle='\n'.join(p.read_text() for p in sorted(Path('site/_next/static/chunks').glob('*.js')))
slugs=re.findall(r'slug:"([a-z0-9-]+)"',bundle)
i=slugs.index('standard-portable-toilet')
cities=slugs[slugs.index('toronto'):i]
products=slugs[i:i+9]
if len(cities)!=48 or len(set(products))!=9:
    src=next(p.read_text() for p in sorted(Path('site/_next/static/chunks').glob('*.js')) if '/locations/${a.slug}' in p.read_text())
    cities=re.findall(r'slug:"([a-z0-9-]+)"',src)[:48]
    products=re.findall(r'slug:"([a-z0-9-]+)"',src)[48:57]
assert len(set(cities))==48 and len(set(products))==9 and products[-1]=='septic-pumping-service'
for c in cities:
    for p in products:
        add(f'/locations/{c}/{p}-rental','city-product')
        add(f'/fr/emplacements/{c}/location-{p}','city-product')
pictures=json.loads(re.search(r'new Set\((\["abbotsford".*?\])\)',bundle)[1])
assert len(pictures)==60
for c in pictures:
    add('/images/cities/'+c+'-hero.webp','media-builder')
    if c not in cities:
        for p in ['/'+c,'/fr/'+c,'/locations/'+c+'/standard-portable-toilet-rental','/fr/emplacements/'+c+'/location-standard-portable-toilet']:
            add(p,'extra-city')
for i in range(1,9):add(f'/images/cities/generic-urban-{i}.webp','media-builder')
for v in re.findall(r'(?<![\w])static/(?:chunks|media)/[a-zA-Z0-9_.~-]+\.(?:js|css|woff2)',bundle):add('/_next/'+v,'chunk')
# Record dependencies of error layouts as well.
for p in Path('archive/observations/404').glob('*.html'):
    for v in re.findall(r'(?:/_next/)?static/(?:chunks|media)/[a-zA-Z0-9_.~-]+\.(?:js|css|woff2)',p.read_text()):add('/_next/'+v.replace('/_next/',''),'error-layout')
if '--sizes' in sys.argv:
    rows=records()
    widths=re.search(r'deviceSizes:\[([0-9,]+)\],imageSizes:\[([0-9,]+)\],qualities:\[([0-9]+)\]',bundle)
    wanted={(w,widths[3]) for w in (widths[1]+','+widths[2]).split(',')}
    assert len(wanted)==15
    for u,d in rows.items():
        if u.startswith(ORIGIN+'/_next/image?') and d['status']==200:
            q=parse_qs(urlsplit(u).query)
            wanted.add((q['w'][0],q['q'][0]))
    for u,d in rows.items():
        if u.startswith(ORIGIN+'/images/') and d['status']==200 and d['mime'] in ('image/jpeg','image/webp','image/png'):
            for width,quality in sorted(wanted):
                add('/_next/image?url='+quote(urlsplit(u).path,safe='')+'&w='+width+'&q='+quality,'responsive')
for key,entries in sorted(urls.items()):
    path=Path('archive/seeds')/(key+'.txt')
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(''.join(s+'\n' for s in sorted(entries)))
    print(key,len(entries))
