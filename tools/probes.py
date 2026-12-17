"""Record public trailing-slash, cleartext and www redirect responses. Keep GET bodies and destinations."""
from recheck import fetch
from pathlib import Path
from capture import write,ORIGIN,records,SAFE_HEADERS
import httpx,hashlib,json,datetime,time,sys
from urllib.parse import urljoin,urlsplit
from concurrent.futures import ThreadPoolExecutor

def check(client,item):
    kind,u=item
    r=fetch(u,client,delay=.202)
    sha=hashlib.sha256(r.content).hexdigest()
    path='archive/probes/'+sha+'.body'
    write(Path(path),r.content)
    return dict(url=u,kind=kind,sha256=sha,path=path,status=r.status_code,location=r.headers.get('location',''),headers={k:r.headers[k] for k in SAFE_HEADERS if k in r.headers},mime=r.headers.get('content-type','').split(';')[0],size=len(r.content),retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'))
def main():
    out=Path('archive/probes.jsonl')
    seen={d['url'] for d in map(json.loads,out.open())} if out.exists() else set()
    with httpx.Client(http2=True,timeout=40) as client,ThreadPoolExecutor(3) as pool,out.open('a') as f:
        while True:
            queue=[];raw=records()
            for u,d in sorted(raw.items()):
                if not u.startswith(ORIGIN+'/') or d['status']!=200:continue
                if not urlsplit(u).query and d['mime']=='text/html' and not u.endswith('/'):queue.append(('slash',u+'/'))
                queue.append(('www',u.replace('://','://www.')))
                if u in {ORIGIN+p for p in ['/fr','/contact','/sitemap.xml','/locations','/fr/emplacements','/embed/calculator?lang=fr']}:
                    queue.extend([('http',u.replace('https:','http:')),('http-www',u.replace('https://','http://www.'))])
            more=[q for q in queue if q[1] not in seen and q[1] not in raw]
            if not more:
                if '--follow' in sys.argv and not Path('.work/finished').exists():time.sleep(5);continue
                break
            for d in pool.map(lambda q:check(client,q),more):
                seen.add(d['url'])
                f.write(json.dumps(d,sort_keys=True)+'\n');f.flush()
                if d['status']!=(308 if d['kind']=='slash' else 301):print(d['status'],d['url'])
                if len(seen)%100==0:print(len(seen))
if __name__=='__main__':main()
