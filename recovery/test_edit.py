#!/usr/bin/env python3
"""Prove page and template edits propagate only to their intended destinations in a disposable project."""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inventory(folder):
    return {f.relative_to(folder).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in folder.rglob('*') if f.is_file()}


def drill(directory):
    target = directory / 'project'
    subprocess.run([sys.executable, '-I', str(ROOT / 'recovery/rebuild.py'), str(target)],
                   check=True, cwd=directory, stdout=subprocess.DEVNULL)

    def build(name):
        output = directory / name
        subprocess.run([sys.executable, '-I', str(target / 'project.py'), 'build', str(output)],
                       check=True, cwd=directory, stdout=subprocess.DEVNULL)
        return inventory(output)

    expected = {}
    for line in (ROOT / 'docs/export.sha256').read_text(encoding='utf8').splitlines():
        digest, relative = line.split('  ', 1)
        expected[relative] = digest
    initial = build('baseline')
    if initial != expected:
        raise ValueError('The fresh export differs from the original tested build.')
    marker = '<p>Synthetic edit for recovery verification</p>'
    for relative in ['pages/fr/toronto/body.html', 'templates/en-footer.html', 'templates/fr-calculator.html']:
        with (target / relative).open('a', encoding='utf8') as fh:
            fh.write(marker)
    edited = build('changes')
    if edited.keys() != initial.keys():
        raise ValueError('Unintended change to the export file set.')
    changed = {path for path, value in edited.items() if initial[path] != value}
    intended = set()
    for page in (target / 'pages').rglob('page.json'):
        settings = json.loads(page.read_text(encoding='utf8'))
        uses = settings['components'].values()
        if 'en-footer' in uses or 'fr-calculator' in uses or page == target / 'pages/fr/toronto/page.json':
            dest = page.parent.relative_to(target / 'pages') / 'index.html'
            if settings.get('variant') == 'embed-fr':
                dest = Path('embed/calculator-fr.html')
            if marker not in (directory / 'changes' / dest).read_text(encoding='utf8'):
                raise ValueError('Edit absent from ' + dest.as_posix())
            intended.add(dest.as_posix())
    if changed != intended:
        raise ValueError('Unexpected difference after editing', sorted(changed ^ intended)[:5])
    return {'project_files': sum(f.is_file() for f in target.rglob('*')), 'matching_export_hashes': len(initial),
            'synthetic_edits': 3, 'changed_as_expected': len(changed), 'unchanged': len(edited) - len(changed)}


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='porta-edit-check-') as tmp:
        print(json.dumps(drill(Path(tmp)), indent=2), flush=True)
