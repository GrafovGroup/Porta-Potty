#!/usr/bin/env python3
"""Produce or check a sorted, complete SHA-256 listing of a local export or source directory."""
import argparse, hashlib, sys
from pathlib import Path

def manifest(root):
    if not root.is_dir():raise SystemExit('Missing folder '+str(root))
    result=[]
    for p in sorted(root.rglob('*'),key=lambda p:p.relative_to(root).as_posix()):
        if p.is_symlink():raise SystemExit('Unexpected link '+str(p))
        if p.is_dir():continue
        path=p.relative_to(root).as_posix()
        if not p.is_file() or any(c in path for c in ('\r','\n','\\')):raise SystemExit('Unexpected path '+path)
        h=hashlib.sha256()
        with p.open('rb') as f:
            for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
        result.append(f'{h.hexdigest()}  {path}\n')
    if not result:raise SystemExit('No files')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--check',type=Path,help='Compare content and paths, including added files')
    args=parser.parse_args()
    items=manifest(args.folder)
    if args.check:
        compare=args.check.read_text(encoding='utf-8').splitlines(keepends=True)
        if items!=compare:
            for line in sorted(set(items)^set(compare))[:20]:print(line.rstrip(),file=sys.stderr)
            raise SystemExit('File list or SHA-256 mismatch')
        print('Matched',len(items),'files by path and SHA-256')
    else:
        sys.stdout.buffer.write(''.join(items).encode('utf-8'))
