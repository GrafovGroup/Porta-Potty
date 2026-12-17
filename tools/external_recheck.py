"""Recheck connection failures with curl. Respect explicit denials and never submit or follow off-site hops."""
from pathlib import Path
import csv,datetime,subprocess
from urllib.parse import urlsplit
with Path('docs/external-links.csv').open() as f:rows=list(csv.DictReader(f))
with open('docs/external-links-recheck.csv','w',newline='') as dst:
    writer=csv.writer(dst)
    writer.writerow(['url','initial','second_get','retrieved','tool'])
    for d in rows:
        if d['status']!='ConnectionError':continue
        url=d['url']
        if url!='https://purplepotties.ca':continue
        p=subprocess.run(['curl','-q','-sS','--max-time','25','--output','/dev/null','--write-out','%{http_code}',url],capture_output=True,text=True)
        writer.writerow([url,d['status'],p.stdout,datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),'curl'])
