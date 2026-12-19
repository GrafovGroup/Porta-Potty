#!/usr/bin/env python3
"""Test generated routing in a private temporary Nginx process. No production changes."""
from pathlib import Path
import argparse,json,socket,subprocess,sys,tempfile,time
from http.client import HTTPConnection
import urls

SITE=Path(__file__).resolve().parents[1]

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--nginx',default='nginx')
    cli.add_argument('--mime',type=Path,required=True,help='Path to standard Nginx mime.types')
    cli.add_argument('--archive',type=Path,default=SITE.parent)
    cli.add_argument('export',nargs='?',type=Path,default=SITE/'dist')
    args=cli.parse_args()
    export=args.export.resolve()
    with tempfile.TemporaryDirectory() as temp:
        stage=Path(temp).resolve()
        (stage/'logs').mkdir()
        rules=stage/'rules'
        subprocess.run([sys.executable,'-B',SITE/'deploy/nginx.py',export,rules],check=True,stdout=sys.stderr)
        with socket.socket() as probe:
            probe.bind(('127.0.0.1',0))
            port=probe.getsockname()[1]
        (stage/'nginx.conf').write_text(f"""daemon off;
worker_processes 1;
error_log logs/errors.log;
pid logs/test.pid;
events {{ worker_connections 256; }}
http {{
    access_log off;
    include "{args.mime.resolve()}";
    include "{rules}/maps.conf";
    server {{
        listen 127.0.0.1:{port};
        server_name localhost;
        root "{export}";
        add_header X-Robots-Tag "noindex, nofollow" always;
        add_header Content-Security-Policy "connect-src 'none'; form-action 'none'" always;
        include "{rules}/routes.conf";
    }}
}}
""",encoding="utf-8")
        cmd=[args.nginx,'-p',str(stage)+'/', '-c','nginx.conf']
        subprocess.run(cmd+['-t'],check=True)
        counts,files,repairs=urls.compare(args.archive,export)
        with subprocess.Popen(cmd) as server:
            try:
                for _ in range(100):
                    if server.poll() is not None:
                        raise RuntimeError((stage/'logs/errors.log').read_text())
                    try:
                        with socket.create_connection(('127.0.0.1',port),timeout=1):
                            break
                    except OSError:
                        time.sleep(.05)
                counts.update(urls.http_checks(args.archive,export,port,files,repairs))
                http=HTTPConnection('127.0.0.1',port,timeout=10)
                http.request('GET','/videos/hero.mp4',headers={'Range':'bytes=0-255'})
                reply=http.getresponse()
                with (export/'videos/hero.mp4').open('rb') as video:
                    assert reply.status==206 and reply.read()==video.read(256)
                http.close()
                counts['video_range']=1
                print(json.dumps(dict(counts),indent=2,sort_keys=True))
            finally:
                server.terminate()

if __name__=='__main__':
    main()
