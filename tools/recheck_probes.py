"""Compare slash and generated route observation bodies using the other HTTP client."""
from capture import get,write
import json,csv
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
def run(d):
    u=urlsplit(d['url'])
    assert u.hostname in ('porta-potty.ca','www.porta-potty.ca') and u.scheme in ('https','http') and not u.path.startswith(('/admin','/api','/login'))
    assert not u.path.startswith('/track/')
    body,r=get(d['url'])
    ok=d['status']==r['status'] and d['location']==r['headers'].get('location','') and d['sha256']==r['sha256']
    if not ok:write(Path('archive/changes')/(r['sha256']+'.body'),body)
    return [r['url'],r['retrieved'],r['status'],r['headers'].get('location',''),r['sha256'],int(ok)]
if __name__=='__main__':
    path=Path('archive/probe-check.csv')
    done={d['url'] for d in csv.DictReader(path.open())} if path.exists() else set()
    entries=[d for d in map(json.loads,open('archive/probes.jsonl')) if d['url'] not in done]
    with ThreadPoolExecutor(3) as pool,path.open('a',newline='') as f:
        w=csv.writer(f)
        if not done:w.writerow(['url','retrieved','status','location','sha256','match'])
        for i,row in enumerate(pool.map(run,entries),1):
            if i%100==0 or not row[-1]:print(i,row[0],row[-1])
            w.writerow(row);f.flush()
