#!/usr/bin/env python3
"""Build offline-pdfs.json: the list of datasheets cached by the offline button.

Includes every local PDF linked by product data (viewer_url and legacy_url)
plus the ASTM PDFs linked from the properties page. Each entry records the
file size and a short content fingerprint (rev) so the service worker can
refresh only new or changed PDFs. Run this after product data or PDF changes:

  python3 tools/build_offline_pdfs.py
  python3 tools/build_offline_pdfs.py --check   # check without writing
"""
import glob
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'offline-pdfs.json'
LINK_RE = re.compile(r'(?:datasheets|astm)/[^"\s<>]+?\.pdf', re.I)
REV_BYTES = 8  # 16 hex characters; enough to spot file changes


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


def file_rev(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()[:REV_BYTES * 2]


def build_manifest():
    paths = linked_pdfs()
    files = []
    missing = []
    for rel in paths:
        full = ROOT / rel
        if not full.is_file():
            missing.append(rel)
            continue
        files.append({
            'path': rel,
            'bytes': full.stat().st_size,
            'rev': file_rev(full),
        })
    if missing:
        raise SystemExit('Missing PDFs:\n' + '\n'.join(missing))
    return {
        'count': len(files),
        'bytes': sum(item['bytes'] for item in files),
        'files': files,
    }


def main():
    manifest = build_manifest()
    if '--check' in sys.argv[1:]:
        existing = None
        if OUT.is_file():
            existing = json.loads(OUT.read_text(encoding='utf-8'))
        if existing != manifest:
            print('offline-pdfs.json is out of sync with the product data and PDFs.')
            print('Run: python3 tools/build_offline_pdfs.py')
            return 1
        print('offline-pdfs.json is in sync: %d PDFs, %.1f MB.' %
              (manifest['count'], manifest['bytes'] / 1048576))
        return 0
    with open(OUT, 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    print('%s: %d PDFs, %.1f MB (%d bytes)' %
          (OUT.name, manifest['count'], manifest['bytes'] / 1048576, manifest['bytes']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
