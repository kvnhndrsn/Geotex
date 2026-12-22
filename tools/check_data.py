#!/usr/bin/env python3
"""Check GeoMatch product data for gaps and likely errors.

Usage:
  python3 tools/check_data.py            # summary report
  python3 tools/check_data.py --all      # also list every product with missing values

Checks:
  1. Duplicate product IDs across all data files.
  2. Missing datasheet PDF files.
  3. Properties page anchors, column descriptions and ASTM links.
  4. Offline PDF manifest matches product data, PDF sizes and fingerprints.
  5. Null or absent spec values, counted per field.
  6. Stored numbers that cannot be found in the linked PDF.

Exit status is 1 when a hard error is found (checks 1, 2, 3 or 4).

The PDF number check extracts text with pdftotext, accepts common unit
conversions (metric/imperial, N vs kN, mm vs microns, etc.), and only says
whether the number appears somewhere in the PDF. It cannot prove that the
number belongs to the right product column.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from build_offline_pdfs import build_manifest

ROOT = Path(__file__).resolve().parent.parent

# Multipliers from stored metric values to other units a datasheet may print.
CONV = {
    'mass': [1 / 33.9057], 'fabric_mass': [1 / 33.9057],
    'thickness': [1 / 25.4, 1 / 0.0254, 1000],
    'grab_tensile': [1 / 1000, 1 / 4.4482216],
    'grab_tensile_md': [1 / 1000, 1 / 4.4482216],
    'grab_tensile_cd': [1 / 1000, 1 / 4.4482216],
    'cbr_puncture': [1 / 1000, 1 / 4.4482216],
    'trapezoid_tear': [1 / 1000, 1 / 4.4482216],
    'trapezoid_tear_md': [1 / 1000, 1 / 4.4482216],
    'trapezoid_tear_cd': [1 / 1000, 1 / 4.4482216],
    'fabric_grab': [1 / 1000, 1 / 4.4482216],
    'fabric_cbr': [1 / 1000, 1 / 4.4482216],
    'aos': [1 / 25.4, 1000], 'fabric_aos': [1 / 25.4, 1000],
    'aperture_md': [1 / 25.4], 'aperture_cd': [1 / 25.4],
    'water_flow': [0.264172 / 10.7639, 1 / 60, 1 / 60000],
    'fabric_flow': [0.264172 / 10.7639, 1 / 60, 1 / 60000],
    'wide_width_md': [68.5218, 5.710147],
    'wide_width_cd': [68.5218, 5.710147],
    'wide_width_2pct_md': [68.5218, 5.710147],
    'wide_width_2pct_cd': [68.5218, 5.710147],
    'wide_width_5pct_md': [68.5218, 5.710147],
    'wide_width_5pct_cd': [68.5218, 5.710147],
    'tensile_md': [68.5218], 'tensile_cd': [68.5218],
    'tensile_2_md': [68.5218], 'tensile_2_cd': [68.5218],
    'tensile_5_md': [68.5218], 'tensile_5_cd': [68.5218],
    'stiffness_05': [68.5218],
}

# Standard US sieve openings in mm. Some datasheets print AOS as a US
# sieve number (for example 70) instead of the opening in mm (0.212).
US_SIEVE_MM = {
    4: 4.75, 5: 4.00, 6: 3.35, 7: 2.80, 8: 2.36, 10: 2.00,
    12: 1.70, 14: 1.40, 16: 1.18, 18: 1.00, 20: 0.850,
    25: 0.710, 30: 0.600, 35: 0.500, 40: 0.425, 45: 0.355,
    50: 0.300, 60: 0.250, 70: 0.212, 80: 0.180, 100: 0.150,
    120: 0.125, 140: 0.106, 170: 0.090, 200: 0.075, 230: 0.063,
    270: 0.053, 325: 0.045, 400: 0.038,
}

# Plain numbers, grouped thousands (1 310 or 1,310), decimal comma (1,7),
# and leading-dot decimals (.23).
NUM_RE = re.compile(
    r'(?<![\d.])(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d+)?'
    r"|\d+(?:[.,'’]\d+)?|\.\d+)(?![\d.])"
)


def pdf_quality(text):
    if len(text.strip()) < 20:
        return 'no text'
    chars = [c for c in text if not c.isspace()]
    letters = sum(c.isalpha() for c in chars)
    private = sum(1 for c in chars if 0xE000 <= ord(c) <= 0xF8FF or c == '\ufffd')
    if letters < 20 or letters / max(1, len(chars)) < 0.25 or private > 20:
        return 'garbled'
    return 'ok'


def add_number(out, raw):
    raw = raw.replace(' ', '').replace('\u00a0', '').replace('\u202f', '')
    raw = raw.replace('’', "'")
    try:
        if "'" in raw and ',' not in raw and '.' not in raw:
            whole, frac = raw.split("'", 1)
            out.append(float(whole + '.' + frac))
            if len(frac) == 3 and whole != '0':
                out.append(float(whole + frac))
        elif ',' in raw and '.' not in raw:
            whole, frac = raw.split(',', 1)
            if len(frac) == 3 and whole != '0':
                out.append(float(raw.replace(',', '.')))
                out.append(float(whole + frac))
            else:
                out.append(float(whole + '.' + frac))
        elif '.' in raw and ',' not in raw:
            if raw.startswith('.'):
                out.append(float(raw))
            else:
                whole, frac = raw.split('.', 1)
                out.append(float(raw))
                if len(frac) == 3 and whole != '0':
                    out.append(float(whole + frac))
        else:
            out.append(float(raw))
    except ValueError:
        pass


def number_tokens(text):
    text = text.replace('\u2212', '-').replace('\u2013', '-')
    out = []
    for match in NUM_RE.finditer(text):
        add_number(out, match.group(0))
    return out


def matches_pdf(value, nums, field):
    candidates = [(value, 0.004)]
    for factor in CONV.get(field, []):
        candidates.append((value * factor, 0.012))
    for target, rel_tol in candidates:
        tol = max(0.01, abs(target) * rel_tol)
        if any(abs(x - target) <= tol for x in nums):
            return True
    if field in ('aos', 'fabric_aos'):
        for sieve, opening in US_SIEVE_MM.items():
            if abs(value - opening) <= max(0.002, abs(opening) * 0.012):
                if any(abs(x - sieve) <= 0.01 for x in nums):
                    return True
    return False


def extract_text(pdf):
    r = subprocess.run(['pdftotext', '-layout', str(pdf), '-'],
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ''


def fmt_value(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def short_list(names, limit=4):
    names = list(names)
    if len(names) <= limit:
        return ', '.join(names)
    return ', '.join(names[:limit]) + ', and %d more' % (len(names) - limit)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--all', action='store_true',
                        help='list every product with missing spec values')
    args = parser.parse_args()

    files = sorted(glob.glob(str(ROOT / 'data' / '*.json')))
    datasets = []
    all_rows = []
    for path in files:
        data = json.loads(Path(path).read_text())
        rows = data.get('products', [])
        datasets.append((os.path.basename(path), rows))
        for row in rows:
            all_rows.append((os.path.basename(path), row))

    print('GeoMatch data check')
    print('=' * 72)
    print('Files: %d   Products: %d' % (len(files), len(all_rows)))
    print()

    hard_fail = False

    # 1. Duplicate IDs.
    print('1. Duplicate IDs')
    ids = Counter(row.get('id') for _, row in all_rows)
    dups = sorted(k for k, n in ids.items() if n > 1)
    if dups:
        print('   FAIL: %d duplicate IDs: %s' % (len(dups), ', '.join(dups)))
        hard_fail = True
    else:
        print('   OK: no duplicate product IDs.')
    print()

    # 2. Missing PDF files.
    print('2. Missing PDFs')
    missing_pdfs = []
    for fname, row in all_rows:
        url = row.get('viewer_url', '')
        if not url or not (ROOT / url).is_file():
            missing_pdfs.append((fname, row.get('id'), row.get('name'), url))
        legacy = row.get('legacy_url', '')
        if legacy and (legacy.startswith(('http://', 'https://')) or not (ROOT / legacy).is_file()):
            missing_pdfs.append((fname, row.get('id'), row.get('name'), legacy))
    if missing_pdfs:
        print('   FAIL: %d products have a missing, empty or non-local datasheet.' % len(missing_pdfs))
        for item in missing_pdfs:
            print('   - %s / %s: %s' % (item[0], item[2], item[3] or '(empty)'))
        hard_fail = True
    else:
        print('   OK: all products point to existing local PDFs.')

    used_urls = set()
    for _, row in all_rows:
        for field in ('viewer_url', 'legacy_url'):
            url = row.get(field, '')
            if url:
                used_urls.add(os.path.normpath(url))
    on_disk = sorted(os.path.normpath(str(p.relative_to(ROOT)))
                     for p in (ROOT / 'datasheets').rglob('*.pdf'))
    orphan = [p for p in on_disk if p not in used_urls]
    if orphan:
        size = sum((ROOT / p).stat().st_size for p in orphan)
        print('   Note: %d PDFs in datasheets/ are not used by a product (%.2f MB):' %
              (len(orphan), size / 1e6))
        for p in orphan[:10]:
            print('   - ' + p)
        if len(orphan) > 10:
            print('   ... and %d more' % (len(orphan) - 10))
    else:
        print('   OK: every PDF in datasheets/ is used by a product.')
    print()

    # 3. Page links and ASTM links.
    print('3. Page links and ASTM links')
    app_text = (ROOT / 'app.js').read_text()
    props_text = (ROOT / 'properties.html').read_text()
    coldef_ids = re.findall(r'<div class="coldef" id="([^"]+)"', props_text)
    all_ids = set(re.findall(r'\bid="([^"]+)"', props_text))
    app_refs = set(re.findall(r'properties\.html#([A-Za-z0-9_-]+)', app_text))
    # Numeric and grid text columns link through col.info / def.info.
    app_refs.update(re.findall(r"info:\s*'([^']+)'", app_text))
    refs = set(app_refs)
    for page in sorted(ROOT.glob('*.html')):
        refs.update(re.findall(r'properties\.html#([A-Za-z0-9_-]+)', page.read_text()))
    page_fail = []

    missing_anchors = sorted(r for r in refs if r not in all_ids)
    if missing_anchors:
        page_fail.append('links to missing anchors: ' + ', '.join(missing_anchors))
    unused_coldefs = sorted(c for c in coldef_ids if c not in app_refs)
    if unused_coldefs:
        page_fail.append('columns with no link from app.js: ' + ', '.join(unused_coldefs))
    dup_coldefs = sorted(k for k, n in Counter(coldef_ids).items() if n > 1)
    if dup_coldefs:
        page_fail.append('duplicate column anchors: ' + ', '.join(dup_coldefs))

    blocks = re.findall(r'<div class="coldef" id="([^"]+)">(.*?)</div>', props_text, re.S)
    linked_total = 0
    for cid, inner in blocks:
        text = re.sub(r'<[^>]+>', ' ', inner)
        if len(text.split()) < 3:
            page_fail.append('column "%s" has no description' % cid)
        linked = []
        for tag in re.findall(r'<a\b[^>]*class="astm-link"[^>]*>', inner):
            m = re.search(r'href="astm/(D\d+)\.pdf"', tag)
            if m:
                linked.append(m.group(1))
            else:
                page_fail.append('column "%s" has an ASTM link with no astm/D####.pdf target' % cid)
        linked_total += len(linked)
        mentioned = sorted(set(re.findall(r'ASTM\s+(D\d+)', text)))
        for num in mentioned:
            pdf = ROOT / 'astm' / ('%s.pdf' % num)
            if num in linked and not pdf.is_file():
                page_fail.append('column "%s" links ASTM %s but astm/%s.pdf is missing' % (cid, num, num))
            if num not in linked and pdf.is_file():
                page_fail.append('column "%s" mentions ASTM %s and the PDF exists, but it is not linked' % (cid, num))
        for num in linked:
            if num not in mentioned:
                page_fail.append('column "%s" links ASTM %s but the text does not name it' % (cid, num))

    hints = re.findall(r"hint:\s*'([^']*)'", app_text)
    if not hints or any(not h.strip() for h in hints):
        page_fail.append('a column hint is empty')

    if page_fail:
        print('   FAIL:')
        for msg in page_fail:
            print('   - ' + msg)
        hard_fail = True
    else:
        print('   OK: %d column definitions, %d anchors, %d ASTM links all match files.' %
              (len(blocks), len(refs), linked_total))
    print()

    # 4. Offline PDF manifest.
    print('4. Offline PDF manifest')
    manifest_path = ROOT / 'offline-pdfs.json'
    try:
        existing = json.loads(manifest_path.read_text(encoding='utf-8'))
    except Exception as exc:
        print('   FAIL: cannot read offline-pdfs.json (%s).' % exc)
        print('   Run: python3 tools/build_offline_pdfs.py')
        hard_fail = True
    else:
        try:
            expected = build_manifest()
        except SystemExit as exc:
            print('   FAIL: ' + str(exc))
            hard_fail = True
        else:
            if existing == expected:
                print('   OK: %d PDFs, sizes and fingerprints match the product data and files.'
                      % expected['count'])
            else:
                old = {f.get('path'): f for f in existing.get('files', []) if isinstance(f, dict)}
                new = {f['path']: f for f in expected['files']}
                added = sorted(set(new) - set(old))
                removed = sorted(set(old) - set(new))
                changed = sorted(p for p in set(old) & set(new) if old[p] != new[p])
                print('   FAIL: offline-pdfs.json is out of sync with the product data and PDFs.')
                if added:
                    print('   - %d new PDFs: %s' % (len(added), short_list(added, 5)))
                if removed:
                    print('   - %d removed PDFs: %s' % (len(removed), short_list(removed, 5)))
                if changed:
                    print('   - %d changed PDFs: %s' % (len(changed), short_list(changed, 5)))
                print('   Run: python3 tools/build_offline_pdfs.py')
                hard_fail = True
    print()

    # 5. Missing values.
    print('5. Missing values')
    complete_rows = 0
    total_rows = 0
    for fname, rows in datasets:
        # A merged table can hold different product types with different fields.
        groups = defaultdict(list)
        for row in rows:
            groups[row.get('category', '')].append(row)
        missing = Counter()
        examples = defaultdict(list)
        empty_rows = []
        for group_rows in groups.values():
            keys = sorted({k for row in group_rows for k in row.get('specs', {})})
            for row in group_rows:
                specs = row.get('specs', {})
                row_missing = []
                for key in keys:
                    value = specs.get(key)
                    if value is None or value == '':
                        missing[key] += 1
                        examples[key].append(row.get('name', row.get('id', '?')))
                        row_missing.append(key)
                if row_missing:
                    empty_rows.append((row.get('name', row.get('id', '?')), row_missing))
                total_rows += 1
                if not row_missing:
                    complete_rows += 1
        missing_cells = sum(missing.values())
        print('   %s: %d products, %d missing spec cells' %
              (fname, len(rows), missing_cells))
        for key, count in sorted(missing.items(), key=lambda kv: (-kv[1], kv[0])):
            print('     %-24s %3d missing (%d%%)  e.g. %s' %
                  (key, count, round(100 * count / len(rows)), short_list(examples[key])))
        if empty_rows and args.all:
            for name, keys_missing in empty_rows:
                print('       - %s: %s' % (name, ', '.join(keys_missing)))
    print('   Summary: %d of %d products have every known spec field filled.'
          % (complete_rows, total_rows))
    print()

    # 6. Numbers not found in linked PDFs.
    print('6. Numbers not found in linked PDFs')
    if not shutil.which('pdftotext'):
        print('   SKIPPED: pdftotext is not installed.')
        print()
        if hard_fail:
            sys.exit(1)
        return

    urls = sorted({row.get('viewer_url', '') for _, row in all_rows
                   if row.get('viewer_url') and (ROOT / row['viewer_url']).is_file()})
    with ThreadPoolExecutor(max_workers=8) as pool:
        texts = dict(zip(urls, pool.map(lambda u: extract_text(ROOT / u), urls)))

    pdf_status = {}
    tokens = {}
    for url, text in texts.items():
        status = pdf_quality(text)
        pdf_status[url] = status
        if status == 'ok':
            tokens[url] = number_tokens(text)

    checked_rows = 0
    skipped_rows = 0
    checked_values = 0
    skipped_folders = Counter()
    skipped_examples = defaultdict(list)
    mismatches = defaultdict(list)
    for fname, row in all_rows:
        url = row.get('viewer_url', '')
        status = pdf_status.get(url, 'missing')
        if status != 'ok':
            skipped_rows += 1
            if status != 'missing':
                folder = os.path.dirname(url) or url
                skipped_folders[folder] += 1
                if len(skipped_examples[folder]) < 3:
                    skipped_examples[folder].append(row.get('name', '?'))
            continue
        checked_rows += 1
        for key, value in sorted(row.get('specs', {}).items()):
            if value is None or not isinstance(value, (int, float)):
                continue
            checked_values += 1
            if not matches_pdf(float(value), tokens[url], key):
                mismatches[url].append((row.get('manufacturer', ''), row.get('name', '?'),
                                        key, value))

    print('   Checked %d numbers across %d products with readable PDF text.'
          % (checked_values, checked_rows))
    if not mismatches:
        print('   OK: all checked numbers were found in the linked PDFs.')
    else:
        bad_count = sum(len(v) for v in mismatches.values())
        print('   %d numbers in %d PDFs were not found in their linked PDF:'
              % (bad_count, len(mismatches)))
        for url in sorted(mismatches, key=lambda u: (-len(mismatches[u]), u)):
            rows = mismatches[url]
            print('     %s (%d values)' % (url, len(rows)))
            for maker, name, key, value in rows:
                print('       - %s / %s: %s = %s' %
                      (maker, name, key, fmt_value(value)))
    skipped_pdfs = [u for u, status in pdf_status.items() if status != 'ok']
    status_counts = Counter(pdf_status[u] for u in skipped_pdfs)
    print('   Not checked: %d products in %d PDFs have no readable text '
          '(%d no text, %d garbled).'
          % (skipped_rows, len(skipped_pdfs),
             status_counts['no text'], status_counts['garbled']))
    for folder in sorted(skipped_folders, key=lambda f: (-skipped_folders[f], f)):
        print('     %-36s %3d products  e.g. %s' %
              (folder, skipped_folders[folder], short_list(skipped_examples[folder], 3)))
    print()
    print('Note: the PDF check matches numbers with common unit conversions,')
    print('but it only proves a number appears somewhere in the PDF, not that')
    print('it belongs to the right product column.')
    if hard_fail:
        sys.exit(1)


if __name__ == '__main__':
    main()
