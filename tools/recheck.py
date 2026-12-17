"""Compare original public reads with an independent HTTP/2 client. No state-changing requests."""
from pathlib import Path
import httpx, csv, json, time, hashlib, threading, datetime, concurrent.futures as cf, sys
from urllib.parse import urlsplit
from collections import Counter

ARCH=Path('archive')
HEADERS={'User-Agent':'Mozilla/5.0 (compatible; Porta-Potty archive verifier/1.0)','Accept':'*/*'}
GATE=threading.Lock()
T=0
def fetch(url,client,headers=None,delay=.205):
    global T
    u=urlsplit(url)
    assert u.hostname in ('porta-potty.ca','www.porta-potty.ca') and not u.path.startswith(('/admin','/api','/login','/auth')) and not u.path.startswith("/track/")
    for i in range(5):
        with GATE:
            time.sleep(max(0,T+delay-time.monotonic()))
            T=time.monotonic()
        try:
            r=client.get(url,headers=headers or HEADERS)
            if (r.status_code==429 or r.status_code>=500) and i<4:
                time.sleep(max(5*2**i,int(r.headers.get('Retry-After','0')))); continue
            return r
        except httpx.RequestError:
            if i==4: raise
            time.sleep(3*2**i)
def compare(d,client):
    r=fetch(d['url'],client)
    sha=hashlib.sha256(r.content).hexdigest()
    status=r.status_code
    same=(d['status']==status and d['sha256']==sha and d['headers'].get('location','')==r.headers.get('location',''))
    delta=''
    if not same:
        delta='archive/changes/'+sha+'.body'
        Path(delta).parent.mkdir(exist_ok=True)
        Path(delta).write_bytes(r.content)
    return dict(url=d['url'],retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),protocol=r.http_version,status=status,location=r.headers.get('location',''),bytes=len(r.content),sha256=sha,match=int(same),changed_body=delta)

def main():
    output=ARCH/'recheck.csv'
    seen={r['url'] for r in csv.DictReader(output.open())} if output.exists() else set()
    with httpx.Client(http2=True,timeout=45,follow_redirects=False) as client, cf.ThreadPoolExecutor(4) as pool, output.open('a',newline='') as out:
        while True:
            try: rows=list(map(json.loads,(ARCH/'responses.jsonl').read_text().splitlines()))
            except ValueError:
                time.sleep(1);continue
            queue=[d for d in rows if d['url'] not in seen]
            if not queue:
                if '--follow' in sys.argv and not Path('.work/finished').exists():
                    time.sleep(5); continue
                return
            print('Compare',len(queue),flush=True)
            for row in pool.map(lambda d:compare(d,client),queue):
                writer=csv.DictWriter(out,fieldnames=row)
                if not seen:writer.writeheader()
                writer.writerow(row);seen.add(row['url']);out.flush()
                if len(seen)%100==0:print('Read',len(seen),flush=True)
                if not row['match']:print('Change',row['url'],flush=True)
if __name__=='__main__':main()
