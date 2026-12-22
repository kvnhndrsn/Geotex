#!/usr/bin/env python3
"""Build offline-pdfs.json: the list of datasheets cached by the offline button.

Includes every local PDF linked by product data (viewer_url and legacy_url)
plus the ASTM PDFs linked from the properties page. Run this after product
data changes:

  python3 tools/build_offline_pdfs.py
"""
import glob
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'offline-pdfs.json'
LINK_RE = re.compile(r'(?:datasheets|astm)/[^"\s<>]+?\.pdf', re.I)


def linked_pdfs():
    paths = set()
    for name in sorted(glob.glob(str(ROOT / 'data' / '*.json'))):
        with open(name, encoding='utf-8') as fh:
            data = json.load(fh)
        for product in data.get('products', []):
            for key in ('viewer_url', 'legacy_url'):
                value = product.get(key)
                if not isinstance(value, str):
                    continue
                for match in LINK_RE.findall(value):
                    paths.add(match)
    for path in glob.glob(str(ROOT / 'astm' / '*.pdf')):
        paths.add(Path(path).relative_to(ROOT).as_posix())
    return sorted(paths)


def main():
    paths = linked_pdfs()
    files = []
    missing = []
    for rel in paths:
        full = ROOT / rel
        if not full.is_file():
            missing.append(rel)
            continue
        files.append({'path': rel, 'bytes': full.stat().st_size})
    if missing:
        raise SystemExit('Missing PDFs:\n' + '\n'.join(missing))
    manifest = {
        'count': len(files),
        'bytes': sum(item['bytes'] for item in files),
        'files': files,
    }
    with open(OUT, 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    mib = manifest['bytes'] / 1048576
    print(f'{OUT.name}: {manifest["count"]} PDFs, {mib:.1f} MB ({manifest["bytes"]} bytes)')


if __name__ == '__main__':
    main()
