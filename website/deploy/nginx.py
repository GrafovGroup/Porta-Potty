#!/usr/bin/env python3
"""Generate two Nginx includes outside the website root from a finished static export."""
from pathlib import Path
from urllib.parse import quote
import argparse,json,re

def generate(root, target):
    root, target = root.resolve(), target.resolve()
    if target.is_relative_to(root) or root.is_relative_to(target):
        raise ValueError("Use separate directories for configuration and web files")
    if not (root/'index.html').is_file():
        raise ValueError("Select a completed export")
    target.mkdir(parents=True, exist_ok=True)
    routes = ['# Generated server-scope rules. The server root must be the static export.',
              'absolute_redirect off;', 'error_page 404 /404.html;',
              'location = /404.html { internal; }',
              'location = /fr/404.html { internal; error_page 404 /fr/404.html; }',
              'location = /redirects.json { return 404; }',
              'location = /embed/calculator {',
              '    try_files $pp_widget =404;', '}',
              'location = /embed/calculator-fr.html { return 301 "/embed/calculator?lang=fr$pp_params"; }']
    maps = ['# Generated http-scope rules. Preserve campaign tags on the legacy embed filename.',
            'map $arg_lang $pp_widget {', '    default /embed/calculator/index.html;',
            '    fr /embed/calculator-fr.html;', '}',
            'map $args $pp_params {', '    "" "";', '    ~^lang=[^&]*$ "";',
            '    ~^lang=[^&]*&(.+)$ "&$1";', '    ~^(.+)&lang=[^&]*$ "&$1";',
            '    ~^(.+)&lang=[^&]*&(.+)$ "&$1&$2";', '    default "&$args";', '}',
            'map $arg_url $pp_photo {', '    default "";']
    def url(file):
        path='/'+file.relative_to(root).as_posix()
        if not re.fullmatch(r'/[A-Za-z0-9._~/\-]+',path):
            raise ValueError('Unsupported filename for generated rules '+path)
        return path
    def redirect(old,code,new,keep=True):
        if not re.fullmatch(r'/[A-Za-z0-9._~/\-]+',old) or not re.fullmatch(r'/(?!/)[A-Za-z0-9._~/\-]*(?:#[a-zA-Z0-9-]+)?',new):
            raise ValueError((old,new))
        path,hashmark,anchor=new.partition('#')
        dest=path+('$is_args$args' if keep else '')+hashmark+anchor
        routes.append(f'location = {old} {{ return {code} "{dest}"; }}')
    pages = set()
    for file in sorted(root.rglob('index.html')):
        path = url(file)
        slug = path[:-len('/index.html')] or '/'
        pages.add(slug)
        redirect(path,301,slug)
        if slug!='/':
            redirect(slug+'/',308,slug)
    for old,(code,new) in json.loads((root/'redirects.json').read_text()).items():
        if code==308 and old==new+'/' and new in pages:
            continue
        if code!=301 or old in pages or new.split('#')[0] not in pages:
            raise ValueError('Not a direct redirect to a known page '+old)
        redirect(old,code,new)
        redirect(old+'/',code,new)
    for f in sorted((root/'static').rglob('*')):
        if f.is_file() and f.suffix in {'.css','.woff2'}:
            redirect('/_next'+url(f),301,url(f))
    sizes=sorted(d for d in (root/'resized').iterdir() if d.is_dir() and d.name.isdecimal())
    for f in sorted((root/'images').rglob('*')):
        if not f.is_file():continue
        source = url(f)
        if not all((d/f.relative_to(root)).with_suffix('.webp').is_file() for d in sizes):
            continue
        dest = url(f.with_suffix('.webp'))
        for key in (source,quote(source,safe='')):
            maps.append(f'    "{key}" "{dest}";')
    maps+=['}', 'map $arg_w $pp_width {','    default "";']
    maps += [f'    {d.name} {d.name};' for d in sizes] + ['}']
    routes+=['location = /_next/image {','    if ($pp_photo = "") { return 404; }',
             '    if ($pp_width = "") { return 404; }',
             '    return 301 "/resized/$pp_width$pp_photo";','}',
             'location = /manifest.webmanifest { default_type application/manifest+json; }',
             'location /fr/ { error_page 404 /fr/404.html; try_files $uri/index.html $uri =404; }',
             'location / { try_files $uri/index.html $uri =404; }']
    (target/'maps.conf').write_text('\n'.join(maps)+'\n')
    (target/'routes.conf').write_text('\n'.join(routes)+'\n')
    print(f'Wrote routing for {len(pages)} page paths to {target}')

if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('export',type=Path)
    cli.add_argument('config',type=Path)
    args=cli.parse_args()
    generate(args.export,args.config)
