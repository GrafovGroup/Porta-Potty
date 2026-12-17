"""Capture browser image negotiation and public Next.js RSC navigation bodies, and read them back."""
import json, sys, httpx, datetime, hashlib, time
from pathlib import Path
from urllib.parse import urlsplit
import concurrent.futures as cf
from recheck import HEADERS,fetch
from capture import write,records
ARCH=Path('archive')
def run(client,item):
    mode,d=item
    u=d['url']
    headers={'Accept':'image/avif,image/webp,image/apng,image/*,*/*;q=0.8'} if mode=='browser' else {'RSC':'1'}
    r=fetch(u,client,{**HEADERS,**headers},delay=.215)
    m=r.headers.get('content-type','').split(';')[0]
    assert r.status_code==200,(u,r.status_code)
    b=r.content;sha=hashlib.sha256(b).hexdigest()
    if 'request' in d:p=Path(d['path'])
    elif mode=='browser':p=ARCH/'browser'/Path(d['path']).with_suffix('.webp' if m=='image/webp' else '.jpg').name
    elif urlsplit(u).query:p=ARCH/'flight'/'queries'/Path(d['path']).with_suffix('.rsc').name
    else:p=ARCH/'flight'/Path(d['path']).relative_to('site').with_suffix('.rsc')
    if mode=='flight':assert m=='text/x-component',(u,m)
    else:assert m.startswith('image/'),(u,m)
    data=dict(mode=mode,url=u,status=r.status_code,request=headers,retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),mime=m,size=len(b),path=str(p),sha256=sha)
    if 'request' in d:
        data['match']=sha==d['sha256']
        if not data['match']:p=ARCH/'changes'/(sha+'.body');data['path']=str(p)
    write(p,b)
    return data

def main(follow):
    out=ARCH/'representations.jsonl'
    second=ARCH/'representations-recheck.jsonl'
    seen={(d['mode'],d['url']):d for d in map(json.loads,out.open())} if out.exists() else {}
    checked={(d['mode'],d['url']) for d in map(json.loads,second.open())} if second.exists() else set()
    with httpx.Client(http2=True,timeout=40) as client, cf.ThreadPoolExecutor(3) as pool:
        while True:
            try: items=records()
            except ValueError:time.sleep(1);continue
            queue=[]
            for u,d in sorted(items.items()):
                if not u.startswith('https://porta-potty.ca/') or d['status']!=200:continue
                if urlsplit(u).path=='/_next/image':mode='browser'
                elif d['mime']=='text/html':mode='flight'
                else:continue
                if (mode,u) not in seen:queue.append((mode,d))
            again=False
            if not queue:
                again=True
                queue=[(k[0],seen[k]) for k in seen if k not in checked]
            if not queue:
                if follow and not Path('.work/finished').exists():time.sleep(5);continue
                break
            print('second' if again else 'first',len(queue))
            with (second if again else out).open('a') as writer:
                for d in pool.map(lambda v:run(client,v),queue):
                    k=(d['mode'],d['url'])
                    if again:checked.add(k)
                    else:seen[k]=d
                    writer.write(json.dumps(d,sort_keys=True)+'\n');writer.flush()
                    if (len(seen)+len(checked))%100==0:print('captured',len(seen),'compared',len(checked))
if __name__=='__main__':main('--follow' in sys.argv)
