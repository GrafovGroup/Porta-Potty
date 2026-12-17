"""Point-in-time reachability of external links. No spidering, submissions or tracking beacons."""
import requests,csv,time,datetime
from urllib.parse import urlsplit,urljoin
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def read(u):
    start=u;hops=[]
    for i in range(6):
        try:
            time.sleep(.35)
            with requests.get(u,timeout=(6,13),stream=True,allow_redirects=False,headers={'User-Agent':'Mozilla/5.0 (compatible; Porta-Potty link check/1.0)'}) as r:
                status=r.status_code
                if status in (301,302,303,307,308) and r.headers.get('location'):
                    new=urljoin(u,r.headers['location'])
                    if urlsplit(new).scheme!='https' or urlsplit(new).hostname not in hosts and urlsplit(new).hostname not in {"www."+h for h in hosts}:break
                    hops.append(status);u=new;continue
                break
        except requests.RequestException as exc:status=type(exc).__name__;break
    return [start,' '.join(map(str,hops)),status,u,datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')]

if __name__=='__main__':
    urls=sorted({r['url'] for r in csv.DictReader(Path('archive/outbound.csv').open()) if r['discovery']=='a-href' and r['url'].startswith('https://') and urlsplit(r['url']).hostname not in ('porta-potty.ca','www.porta-potty.ca')})
    hosts={urlsplit(u).hostname for u in urls}
    with ThreadPoolExecutor(2) as pool,open('docs/external-links.csv','w',newline='') as f:
        w=csv.writer(f);w.writerow(['url','redirects','status','last_checked_url','retrieved'])
        for row in pool.map(read,urls):w.writerow(row);f.flush()
