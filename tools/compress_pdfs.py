#!/usr/bin/env python3
"""Shrink datasheet PDFs with Ghostscript.

Usage:
  python3 tools/compress_pdfs.py                 # compress every PDF under datasheets/
  python3 tools/compress_pdfs.py file.pdf ...    # compress named files in place

Images are downsampled to 120 dpi (mono 300 dpi) and recompressed as JPEG.
Colour is kept. Text and vector data stay as they are. A file is only replaced
when the result is at least 5% smaller, has the same page count and keeps at
least 95% of its extracted text.

This changes the working files only. Old copies stay in git history, so the
.git folder does not get smaller. Rewrite history separately if you need that.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_SAVING = 0.05

GS_ARGS = [
    '-q', '-dNOPAUSE', '-dBATCH', '-sDEVICE=pdfwrite',
    '-dCompatibilityLevel=1.6',
    '-dPDFSETTINGS=/ebook',
    '-dDetectDuplicateImages=true',
    '-dWriteObjStms=true',
    '-dDownsampleColorImages=true',
    '-dDownsampleGrayImages=true',
    '-dColorImageDownsampleThreshold=1.0',
    '-dGrayImageDownsampleThreshold=1.0',
    '-dColorImageResolution=120',
    '-dGrayImageResolution=120',
    '-dMonoImageResolution=300',
    '-dColorImageDownsampleType=/Bicubic',
    '-dGrayImageDownsampleType=/Bicubic',
    '-dMonoImageDownsampleType=/Subsample',
    '-dPassThroughJPEGImages=false',
    '-dPassThroughTIFFImages=false',
    '-dColorConversionStrategy=/LeaveColorUnchanged',
]


def _pdfinfo(path):
    exe = shutil.which('pdfinfo')
    if not exe:
        return None
    r = subprocess.run([exe, str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    info = {}
    for line in r.stdout.splitlines():
        key, _, val = line.partition(':')
        info[key.strip()] = val.strip()
    return info


def _image_ppi(path):
    """Highest image resolution in the PDF, or None if it has no images."""
    exe = shutil.which('pdfimages')
    if not exe:
        return None
    r = subprocess.run([exe, '-list', str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    best = 0
    for line in r.stdout.splitlines()[2:]:
        parts = line.split()
        if len(parts) < 14:
            continue
        try:
            best = max(best, int(parts[12]), int(parts[13]))
        except ValueError:
            continue
    return best or None


def _text_chars(path):
    exe = shutil.which('pdftotext')
    if not exe:
        return None
    r = subprocess.run([exe, '-q', str(path), '-'], capture_output=True)
    if r.returncode != 0:
        return None
    return len(b''.join(r.stdout.split()))


def compress_pdf(src, dst, min_saving=MIN_SAVING):
    """Write a compressed copy of src to dst. Keep the original if it is
    not at least min_saving smaller or if the checks fail.
    Returns (original_bytes, written_bytes, used_compressed)."""
    src = Path(src)
    dst = Path(dst)
    orig = src.stat().st_size
    dst.parent.mkdir(parents=True, exist_ok=True)
    gs = shutil.which('gs')
    if not gs:
        if src.resolve() != dst.resolve():
            shutil.copyfile(src, dst)
        return orig, orig, False

    # Already at the 120 dpi target: running Ghostscript again would only
    # recompress the same images and add loss.
    ppi = _image_ppi(src)
    if ppi is not None and ppi <= 125:
        if src.resolve() != dst.resolve():
            shutil.copyfile(src, dst)
        return orig, orig, False

    before = _pdfinfo(src)
    before_pages = before.get('Pages') if before else None
    before_chars = _text_chars(src)

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / 'out.pdf'
        r = subprocess.run([gs] + GS_ARGS + ['-sOutputFile=' + str(out), str(src)],
                           capture_output=True)
        if r.returncode != 0 or not out.is_file():
            ok = False
        else:
            new = out.stat().st_size
            ok = new <= orig * (1 - min_saving)
            if ok and before_pages is not None:
                after = _pdfinfo(out)
                ok = bool(after) and after.get('Pages') == before_pages
            if ok and before_chars is not None and before_chars > 20:
                after_chars = _text_chars(out)
                ok = after_chars is not None and after_chars >= before_chars * 0.95
            if ok:
                shutil.copyfile(out, dst)
                return orig, new, True

    if src.resolve() != dst.resolve():
        shutil.copyfile(src, dst)
    return orig, orig, False


def _one(f):
    return f, compress_pdf(f, f, MIN_SAVING)


def main():
    args = sys.argv[1:]
    targets = []
    if not args:
        targets = sorted((ROOT / 'datasheets').rglob('*.pdf'))
    else:
        for a in args:
            p = Path(a)
            if p.is_dir():
                targets.extend(sorted(p.rglob('*.pdf')))
            elif p.is_file():
                targets.append(p)
            else:
                raise SystemExit('Not found: ' + a)

    if not targets:
        print('No PDFs found')
        return

    workers = max(1, min(8, os.cpu_count() or 2))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(_one, targets))

    total_before = total_after = 0
    changed = 0
    for f, (before, after, used) in results:
        total_before += before
        total_after += after
        if used:
            changed += 1
            print(f'{f}: {before} -> {after} ({100 * (before - after) / before:.1f}% smaller)')
    print(f'{changed} of {len(targets)} PDFs compressed; '
          f'{total_before} -> {total_after} bytes '
          f'({100 * (total_before - total_after) / total_before:.1f}% smaller)')


if __name__ == '__main__':
    main()
