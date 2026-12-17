#!/usr/bin/env python3
"""Read-only Chrome reference capture. Run against the live site ONLY while authorized.
Install playwright and Chrome first. To keep previous work safe, use a fresh checkout
and remove the previous reference images there before recapturing. --index works offline.
"""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import json
import argparse
import time

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / 'recovery/reference'
DOM = ROOT / 'archive/rendered'
WORK = ROOT / '.work'
ORIGIN = 'https://porta-potty.ca'
DEVICES = {'desktop': (1600,1000), 'mobile': (390,844)}
# Explicit template samples. The right two fields are examples in each language.
# A dash means that the other locale has no equivalent page in this group.
PLAN = """
home / /fr
contact /contact /fr/contact
calculator /free-cost-calculator -
embed /embed/calculator /embed/calculator?lang=fr
faq /faq /fr/faq
products /products /fr/produits
standard /standard-portable-toilet /fr/toilette-portative-standard
flushable /deluxe-flushable-unit /fr/unite-luxe-chasse-eau
accessible /wheelchair-accessible-unit /fr/unite-accessible-fauteuil-roulant
trailer /luxury-restroom-trailer /fr/remorque-toilettes-luxe
construction-unit /construction-portable-toilet /fr/toilette-portative-chantier
winter /heated-winter-portable-toilet /fr/toilette-portative-chauffee-hiver
hand-wash /hand-wash-station /fr/station-lavage-mains
events /event-portable-toilet /fr/toilette-portative-evenementielle
septic /septic-pumping-service /fr/service-pompage-septique
industries /industries /fr/industries
construction /construction /fr/construction
weddings /weddings-events /fr/mariages-evenements
festivals /festivals-concerts /fr/festivals-concerts
film /film-tv-production /fr/production-cine-tele
government /municipal-government /fr/municipal-gouvernement
sports /sports-recreation /fr/sports-loisirs
agriculture /agriculture-rural /fr/agriculture-rural
disaster /disaster-emergency /fr/urgence-catastrophe
cities /cities /fr/villes
locations /locations /fr/emplacements
city /toronto /fr/toronto
montreal /montreal /fr/montreal
small-city /charlottetown /fr/charlottetown
surrey /surrey /fr/surrey
windsor /windsor /fr/windsor
local-flushable /locations/ottawa/deluxe-flushable-unit-rental /fr/emplacements/ottawa/location-deluxe-flushable-unit
local-accessible /locations/halifax/wheelchair-accessible-unit-rental /fr/emplacements/halifax/location-wheelchair-accessible-unit
local-construction /locations/calgary/construction-portable-toilet-rental /fr/emplacements/calgary/location-construction-portable-toilet
local-winter /locations/winnipeg/heated-winter-portable-toilet-rental /fr/emplacements/winnipeg/location-heated-winter-portable-toilet
local-hand-wash /locations/vancouver/hand-wash-station-rental /fr/emplacements/vancouver/location-hand-wash-station
local-events /locations/quebec-city/event-portable-toilet-rental /fr/emplacements/quebec-city/location-event-portable-toilet
local-septic /locations/fredericton/septic-pumping-service-rental /fr/emplacements/fredericton/location-septic-pumping-service
local-standard /locations/toronto/standard-portable-toilet-rental /fr/emplacements/toronto/location-standard-portable-toilet
local-trailer /locations/montreal/luxury-restroom-trailer-rental /fr/emplacements/montreal/location-luxury-restroom-trailer
ranking /best-porta-potty-rental-companies-canada /fr/meilleures-compagnies-toilettes-portatives-canada
buy /buy-portable-toilet-canada /fr/acheter-toilette-portative-canada
blog /blog /fr/blogue
event-guide /blog/how-many-portable-toilets-for-event /fr/blogue/combien-toilettes-portatives-evenement
regulations /blog/construction-portable-toilet-regulations-canada /fr/blogue/reglementations-toilettes-portatives-chantier-canada
winter-guide /blog/heated-portable-toilets-winter-guide /fr/blogue/toilettes-portatives-chauffees-guide-hiver
accessibility-guide /blog/accessible-portable-toilet-requirements-canada /fr/blogue/exigences-toilettes-portatives-accessibles-canada
pricing /portable-toilet-rental-cost /fr/cout-location-toilette-portative
luxury-rental /luxury-restroom-trailer-rental /fr/location-remorque-toilettes-luxe
construction-rental /construction-toilet-rental /fr/location-toilette-chantier
event-rental /event-portable-toilet-rental /fr/location-toilette-portative-evenement
wedding-rental /wedding-portable-toilet /fr/toilette-portative-mariage
heated-rental /heated-portable-toilet-rental /fr/location-toilette-portative-chauffee
hand-wash-rental /portable-hand-wash-station-rental /fr/location-station-lavage-mains
accessible-rental /accessible-portable-toilet /fr/toilette-portative-accessible
trailer-rental /restroom-trailer-rental /fr/location-remorque-sanitaire
near-me /porta-potty-rental-near-me /fr/location-toilette-portative-pres-de-moi
companies /porta-potty-rental-companies /fr/compagnies-location-toilette-portative
daily /porta-potty-rental-cost-per-day /fr/cout-toilette-portative-par-jour
monthly /monthly-porta-potty-rental-cost /fr/cout-mensuel-toilette-portative
same-day /same-day-porta-potty-rental /fr/location-toilette-portative-jour-meme
showers /porta-potty-with-shower-rental /fr/location-toilette-portative-avec-douche
affordable /affordable-porta-potty-rental /fr/location-toilette-portative-abordable
quebec /chemical-toilet-rental-quebec /fr/location-toilette-chimique
quebec-prices /chemical-toilet-rental-prices-quebec /fr/prix-location-toilette-chimique
about /about /fr/a-propos
terms /terms /fr/conditions
privacy /privacy /fr/confidentialite
error /404 /fr/404
"""

# Chromium's full-page resize restarts the delayed fade on the large-screen
# hero callout. Seek that reveal to its final frame for the screenshot only.
HERO_FRAME = 'section:first-of-type .animate-fade-in-up { animation-delay:-3s !important; }'
MEASURE = """() => {
 const vals = el => {
  const {x,y,width,height} = el.getBoundingClientRect(), s=getComputedStyle(el);
  return {x,y,width,height,...Object.fromEntries(
   ['fontFamily','fontSize','fontWeight','lineHeight','letterSpacing','color',
    'backgroundColor','backgroundImage','borderRadius','padding','margin','gap',
    'display','position','maxWidth','gridTemplateColumns','textTransform']
    .map(k => [k, k==='backgroundImage' && s[k].includes('data:') ? '(embedded)' : s[k]]))};
 };
 const components = ['body','header','header nav','header nav > div','header nav svg',
   'header [aria-controls^=submenu]','header [aria-controls=mobile-menu]','header [role=menu]',
   'header a[href^="tel"]','main','section','section:first-of-type > div','section:first-of-type img',
   'section:nth-of-type(2)','section:nth-of-type(2) .grid','section:nth-of-type(4) a.group',
   'section a[href$="/contact"]','h1','h2','h3','p','video','img','button:has(h3)','form','form label',
   'input[type=text]:not([name=website])','input[type=range]','input[type=checkbox]','button[type=submit]',
   'select','textarea','article','table','table th','table td','footer','footer > div','footer .grid'];
 return {scrollWidth:document.documentElement.scrollWidth,scrollHeight:document.documentElement.scrollHeight,
         components:Object.fromEntries(components.filter(k=>document.querySelector(k))
           .map(k=>[k,vals(document.querySelector(k))]))}
}"""
LINKS = """() => ({
 links:[...document.querySelectorAll('a[href],area[href]')].map(x=>x.href).filter(u=>typeof u==='string'),
 renderedAssets:[...document.querySelectorAll('[src],link[href],video[poster]')].flatMap(x=>[x.src,x.currentSrc,x.href,x.poster]).filter(u=>typeof u==='string' && u.startsWith('http'))
})"""
# Trigger the production IntersectionObserver reveals by actually traversing the page.
# Keep source markup unchanged. The initial video is paused only for comparison.
SETTLE = """async()=> {
  const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve));
  const images=[...document.images];
  const original=images.map(i=>i.getAttribute('loading'));
  const problems=[];
  await Promise.all(images.map(async (img,j)=>{
    img.loading='eager';
    try{await img.decode()}catch{}
    if(!img.complete||!img.naturalWidth)problems.push(img.currentSrc||img.src);
    if(original[j]===null)img.removeAttribute('loading');else img.setAttribute('loading',original[j]);
  }));
  await document.fonts.ready;
  for(let y=0;y<document.documentElement.scrollHeight;y+=innerHeight*.65) {
    window.scrollTo({top:y,behavior:'instant'});
    await frame(); await frame();
  }
  window.scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'});
  await frame(); await frame();
  window.scrollTo({top:0,behavior:'instant'});
  const hidden=()=>Array.from(document.querySelectorAll('[style*="opacity"]'))
    .filter(el=>getComputedStyle(el).opacity<.99 && el.style.transform && el.getBoundingClientRect().height>0 && el.textContent.trim());
  await pause(520);
  for(let tries=0;tries<25 && hidden().length;tries++)await pause(100);
  if(document.querySelector('video')){
    for(const video of document.querySelectorAll('video')){
      video.pause();
      if(video.readyState<2){problems.push('No video: '+video.currentSrc);continue}
      video.currentTime=0;
      for(let t=0;video.seeking && t<25;t++)await pause(60);
    }
    await pause(1200);
  }
  await document.fonts.ready;
  await frame();await frame();
  return {problems,hidden:hidden().map(el=>el.textContent.trim().slice(0,50)),
    videos:[...document.querySelectorAll('video')].map(v=>({src:v.currentSrc,frameTime:v.currentTime,width:v.videoWidth,height:v.videoHeight}))};
}"""

def save(file, data):
    file.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n',encoding='utf-8')

def states(page,example,device,w,h,photo):
    """Apply the same non-submitting UI actions for live and local screenshots."""
    def center(selector,idx=0):
        target=page.locator(selector).nth(idx)
        target.evaluate("x=>x.scrollIntoView({block:'center',behavior:'instant'})")
        page.wait_for_timeout(150)
        return target
    if example=='home':
        if device=='desktop':
            for i,title in enumerate(['Products','Industries']):
                item=page.locator('header [aria-controls^=submenu]').nth(i)
                item.hover()
                page.locator('#'+item.get_attribute('aria-controls')).wait_for(state='visible')
                photo('nav-'+title.lower(),title+' dropdown')
            page.mouse.move(1,h-1)
        else:
            page.locator('button[aria-controls=mobile-menu]').click()
            page.locator('#mobile-menu').wait_for()
            page.wait_for_timeout(590)
            photo('nav','Mobile navigation')
            page.locator('button[aria-controls=mobile-menu]').click()
            page.wait_for_timeout(480)
        center('main section:nth-of-type(2)')
        photo('stats','Scrolled header and animated totals')
        card='main section:nth-of-type(4) a.group'
        if device=='desktop':
            center(card).hover()
            photo('hover','Product card hover')
            page.mouse.move(1,h-1)
        page.evaluate("window.scrollTo({top:document.body.scrollHeight,behavior:'instant'})")
        photo('footer','Footer and language controls')
    if example in ('home','calculator','embed','pricing') and page.locator('form select').count():
        center('form')
        photo('estimate','Rental calculator')
        page.locator('form select').first.select_option('heated')
        page.locator('form select').nth(1).select_option('weekend')
        page.locator('form input[type=range]').fill('4')
        for checkbox in page.locator('form input[type=checkbox]').all():checkbox.check()
        center('form')
        photo('rush','Four heated units for a weekend, rush and remote fees')
    if example in ('home','faq','local-standard','local-trailer'):
        faq='button:has(h3)'
        center(faq).click()
        page.wait_for_timeout(360)
        center(faq)
        photo('answer','Expanded first answer')
    if example=='contact':
        center('textarea').focus()
        photo('focus','Focused quote message')
        center('#contact-name').focus()
        photo('name','Focused name field')
    if example=='home':
        page.emulate_media(reduced_motion='no-preference')
        page.evaluate("""() => {
          window.scrollTo({top:0,behavior:'instant'});
          document.querySelector('video').play();
        }""")
        page.mouse.move(w-30,120)
        page.wait_for_timeout(1560)
        photo('motion','Playing hero video',motion='no-preference')

def capture(args):
    from playwright.sync_api import sync_playwright
    for d in [WORK/'visual',REF/'images', DOM]:
        d.mkdir(parents=True,exist_ok=True)
    cache={}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--no-first-run'])
        for line in PLAN.strip().splitlines():
            example,en,fr = line.split()
            if args.only and example not in args.only: continue
            for lang,path in [('en',en),('fr',fr)]:
                if path=='-' or (args.lang and args.lang!=lang): continue
                for device,(w,h) in DEVICES.items():
                    if args.device and args.device!=device: continue
                    name=f'{example}-{lang}-{device}'
                    log = WORK/'visual'/(name+'.json')
                    if log.exists() and not args.repeat: continue
                    if (REF/'images'/(name+'.jpg')).exists() and not args.repeat:
                        raise SystemExit(f'{name} already captured. Preserve it before using --repeat.')
                    print(name, path, flush=True)
                    ctx=browser.new_context(viewport={'width':w,'height':h},locale=lang+'-CA',
                          timezone_id='America/Toronto',service_workers='block',
                          is_mobile=device=='mobile',has_touch=device=='mobile',reduced_motion='reduce')
                    activity={k:set() for k in ('requests','blocked','links','renderedAssets')}
                    errors=[]
                    def guard(route):
                        req=route.request
                        u=urlsplit(req.url)
                        if '_rsc=' in u.query or 'next-router-prefetch' in req.headers or req.headers.get('purpose')=='prefetch':
                            return route.abort('blockedbyclient')
                        if (req.method!='GET' or u.hostname!='porta-potty.ca' or u.scheme!='https' or
                            u.path.startswith(('/admin','/api')) or req.resource_type not in
                              ('document','script','stylesheet','font','image','media','manifest','other')):
                            activity['blocked'].add(req.url)
                            return route.abort('blockedbyclient')
                        activity['requests'].add(req.url)
                        if req.resource_type=='document':
                            if req.url!=ORIGIN+path: return route.abort('blockedbyclient')
                            return route.continue_()
                        if req.url not in cache:
                            # Same-session subresource cache. Preserve browser image negotiation.
                            time.sleep(.16)
                            result=route.fetch(max_redirects=0,headers={k:v for k,v in req.headers.items() if k!='range'},timeout=24000)
                            if result.status in (403,429): raise SystemExit('Pause on restriction')
                            cache[req.url]=dict(status=result.status,body=result.body(),content_type=result.headers.get('content-type','application/octet-stream'))
                            result.dispose()
                        return route.fulfill(**cache[req.url])
                    ctx.route('**/*',guard)
                    page=ctx.new_page()
                    page.set_default_timeout(5000)
                    page.on('pageerror',lambda e: errors.append(str(e)))
                    page.on('response',lambda r:errors.append([r.status,r.url]) if r.status>=400 else None)
                    records=[]
                    def photo(state='',label='Full page',full=False,motion='reduce'):
                        slug = (example+('-'+state if state else '')+'-'+lang+'-'+device)
                        if state:
                            page.wait_for_timeout(460)
                        for key,values in page.evaluate(LINKS).items():activity[key].update(values)
                        file='images/'+slug+'.jpg'
                        style=HERO_FRAME if full and device=='desktop' and example=='home' else None
                        raw = page.screenshot(type='jpeg',quality=91,full_page=full,style=style,timeout=30000)
                        if style: page.wait_for_timeout(1410)
                        # Read JPG SOF0 information from the Chrome export.
                        pos=max(raw.find(b'\xff\xc0'),raw.find(b'\xff\xc2'))
                        h2,w2=[int.from_bytes(raw[pos+i:pos+i+2],'big') for i in [5,7]]
                        extent=w2
                        if full and w2>w:
                            # Retain the intended viewport if a wide price block overflows.
                            # Recapture at native viewport width and full document height.
                            raw=page.screenshot(type='jpeg',quality=91,full_page=True,clip=dict(x=0,y=0,width=w,height=h2),timeout=30000)
                            pos=max(raw.find(b'\xff\xc0'),raw.find(b'\xff\xc2'))
                            h2,w2=[int.from_bytes(raw[pos+i:pos+i+2],'big') for i in [5,7]]
                        (REF/file).write_bytes(raw)
                        records.append(dict(example=example,language=lang,device=device,viewport=[w,h],
                           url=ORIGIN+path,finalUrl=page.url,status=response.status,title=page.title(),
                           captured=datetime.now(timezone.utc).isoformat(),chrome=browser.version,
                           state=state,description=label,fullPage=full,motion=motion,
                           image=file,width=w2,height=h2,chromeExtent=extent,scrollY=page.evaluate('scrollY')))
                    try:
                        response=page.goto(ORIGIN+path,wait_until='load',timeout=35000)
                        if response.status>=400 and example!='error':
                            print('STATUS',response.status,flush=True)
                            if response.status in (403,429): raise SystemExit('Pause on restriction')
                            continue
                        page.wait_for_timeout(360)
                        details=page.evaluate(SETTLE)
                        if details['problems'] or details['hidden']:errors.append(details)
                        if details['videos']:
                            # A compositor warm-up is necessary after the scroll. Chrome may
                            # initially leave the blurred hero panel only partially painted.
                            page.screenshot(type='jpeg',quality=91)
                            page.wait_for_timeout(1800)
                        markup=page.content()
                        (DOM/(name+'.html.txt')).write_text(markup,encoding='utf-8')
                        layout=page.evaluate(MEASURE)
                        layout['videos']=details['videos']
                        photo(full=True,label={'error':'Error page'}.get(example,'Full page'))
                        states(page,example,device,w,h,photo)
                        print(len(records),'captures',errors,flush=True)
                    except Exception as e:
                        print('CAPTURE FAILED',name,str(e)[:500],flush=True)
                        errors.append(str(e)[:500])
                    finally:
                        ctx.close()
                        if records:
                            save(log,dict(captures=records,layout=layout,issues=errors,activity={k:sorted(v) for k,v in activity.items()}))
                        time.sleep(.16)
        browser.close()

def gather():
    items={}
    if not (WORK/'visual').is_dir(): return items
    for file in sorted((WORK/'visual').glob('*.json')):
        items[file.stem]=json.loads(file.read_text())
    keys=['requests','blocked','links','renderedAssets']
    activity={k:sorted({v for record in items.values() for v in record['activity'][k]}) for k in keys}
    save(WORK/'visual-urls.json',activity)
    return items

def index():
    items=gather()
    if items:
        order=[ln.split()[0] for ln in PLAN.strip().splitlines()]
        images=sorted((r for it in items.values() for r in it['captures']),
            key=lambda r:(order.index(r['example']),r['state'],r['language'],r['device']))
        save(REF/'index.json',images)
        save(REF/'layout.json',{k:r['layout'] for k,r in items.items()})
        save(REF/'observations.json',{k:dict(activity=r['activity'],issues=r['issues']) for k,r in items.items()})
    else:
        images=json.loads((REF/'index.json').read_text(encoding='utf-8'))
    template=(Path(__file__).parent/'visual-template.html').read_text(encoding='utf-8')
    (REF/'index.html').write_text(template.replace('/*CATALOG*/',json.dumps(images, ensure_ascii=False).replace('<','\\u003c')),encoding='utf-8')

def check():
    """Check file relationships without Chrome or internet access."""
    import hashlib
    def require(ok,label):
        if not ok: raise ValueError(label)
    rows,layout,observations=[json.loads((REF/(name+'.json')).read_text(encoding='utf-8'))
                              for name in ('index','layout','observations')]
    expected={f'{case}-{lang}-{device}':ORIGIN+url
              for case,en,fr in map(str.split, PLAN.strip().splitlines())
              for lang,url in [('en',en),('fr',fr)] if url!='-' for device in DEVICES}
    files={str(p.relative_to(REF)) for p in (REF/'images').glob('*.jpg')}
    hashes=set()
    require(len(rows)==len(files)==len(set(r['image'] for r in rows)), 'JPEG count')
    require(set(expected)==layout.keys()==observations.keys(), 'Layout or network inventory')
    require({p.name for p in DOM.glob('*.html.txt')}=={s+'.html.txt' for s in expected}, 'DOM inventory')
    bases=set()
    for row in rows:
        image=row['image']
        require(image in files, image)
        raw=(REF/image).read_bytes()
        pos=max(raw.find(b'\xff\xc0'),raw.find(b'\xff\xc2'))
        require(pos>0 and raw.startswith(b'\xff\xd8') and raw.endswith(b'\xff\xd9'),image)
        h,w=[int.from_bytes(raw[pos+i:pos+i+2],'big') for i in (5,7)]
        require((w,h)==(row['width'],row['height']) and w==row['viewport'][0],image)
        require(tuple(row['viewport'])==DEVICES[row['device']],image)
        hashes.add(hashlib.sha256(raw).hexdigest())
        if not row['state']:
            key=Path(image).stem
            require(row['url']==expected[key] and row['fullPage'],key)
            require(h>=layout[key]['scrollHeight']-2,key)
            require('<body' in (DOM/(key+'.html.txt')).read_text(encoding='utf-8'),key)
            bases.add(key)
    require(bases==expected.keys(),'A base capture is missing')
    template=(Path(__file__).parent/'visual-template.html').read_text(encoding='utf-8')
    require((REF/'index.html').read_text(encoding='utf-8')==template.replace('/*CATALOG*/',
            json.dumps(rows, ensure_ascii=False).replace('<','\\u003c')),'Gallery HTML index out of date')
    print(f'{len(rows)} JPEG captures, {len(hashes)} unique digests, {len(bases)} base renders, '
          f'{len(rows)-len(bases)} state captures. File relationships OK.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--live',action='store_true',help='Explicitly enable original site reads.')
    p.add_argument('--index',action='store_true',help='Regenerate offline HTML from local records.')
    p.add_argument('--check',action='store_true',help='Check the published gallery offline.')
    p.add_argument('--repeat',action='store_true',help='Overwrite named working captures.')
    p.add_argument('--only',nargs='+')
    p.add_argument('--device',choices=DEVICES)
    p.add_argument('--lang',choices=['en','fr'])
    args=p.parse_args()
    if args.live: capture(args)
    if args.index: index()
    if args.check: check()
    if not (args.live or args.index or args.check): p.print_help()
