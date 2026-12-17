"""Third pass with curl, restricted to public primary paths, assets and discovery files."""
from pathlib import Path
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
import csv,hashlib,json,subprocess,time,datetime,threading
out=Path('archive/third-read.csv')
lock=threading.Lock()
last=0
def check(d):
    global last
    u=d['url'];parsed=urlsplit(u)
    assert parsed.scheme=='https' and parsed.hostname=='porta-potty.ca' and not parsed.path.startswith(('/api','/admin','/login','/auth'))
    with lock:
        time.sleep(max(0,last+.155-time.monotonic()));last=time.monotonic()
    data=subprocess.check_output(['curl','-q','-sS','--compressed','--max-time','35','--retry','3','--retry-delay','5','-w','%{http_code}',u])
    code=int(data[-3:]);body=data[:-3];digest=hashlib.sha256(body).hexdigest()
    ok=code==d['status'] and digest==d['sha256']
    when=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    if not ok:
        path=Path('archive/changes')/(digest+'.body')
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(body)
    return [u,when,code,len(body),digest,int(ok)]
def main():
    seen={d['url'] for d in csv.DictReader(out.open())} if out.exists() else set()
    rows=[d for d in map(json.loads,open('archive/responses.jsonl')) if d['status']==200 and d['url'].startswith('https://porta-potty.ca/') and d['url'] not in seen]
    rows.sort(key=lambda d:(not d['path'].startswith('site/'),d['url']))
    print(len(rows),'primary resources')
    with out.open('a',newline='') as f,ThreadPoolExecutor(4) as pool:
        writer=csv.writer(f)
        if not seen:writer.writerow(['url','retrieved','status','size','sha256','match'])
        for i,row in enumerate(pool.map(check,rows),1):
            if i%100==0 or not row[-1]:print(i,row[0],row[-1])
            writer.writerow(row);f.flush()
if __name__=='__main__':main()
