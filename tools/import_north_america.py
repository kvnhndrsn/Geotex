#!/usr/bin/env python3
"""Import North American makers: US Fabrics, Typar, Maccaferri, Tenax, TenCate, Tensar.

Usage:
  python3 tools/import_north_america.py /path/to/geotextile-repo /path/to/downloads

The first path is the local geotextile library (pdfs/us-fabrics, pdfs/typar,
pdfs/maccaferri, logos/tencate.svg, logos/typar.svg, logos/usfabrics.svg).
The second path holds downloaded files:
  tenax/*.pdf, tencate/polyfelt-ts.pdf, tencate/polyfelt-f.pdf,
  tensar/bx1120.pdf, tensar/bxsq100.pdf, logos/*.png

The script copies the linked PDFs to datasheets/, copies logos, adds rows to
data/woven.json, data/nonwoven.json and data/grids.json, and adds makers to
the source strings. It does not change app.js or the HTML files.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from compress_pdfs import compress_pdf

ROOT = Path(__file__).resolve().parent.parent

TENSAR = 'Tensar International Corporation'
MACCA = 'Maccaferri'
TY = 'Typar'
USF = 'US Fabrics'
TENAX = 'Tenax'
TENCATE = 'TenCate Geosynthetics'


def num(text):
    return float(text.replace(',', ''))


def pair(cell):
    """Return (first, second) numbers from a metric cell like '1,335 x 1,112.5 N'."""
    m = re.match(r'\s*([\d,]+(?:\.\d+)?)(?:\s*x\s*([\d,]+(?:\.\d+)?))?', cell)
    if not m:
        raise ValueError('Cannot parse number from: ' + cell)
    a = num(m.group(1))
    b = num(m.group(2)) if m.group(2) else None
    return a, b


def single(num_value):
    return None if num_value is None else round(num_value, 3)


# ---------------------------------------------------------------- spec helpers

WOVEN_SPEC_KEYS = [
    'mass', 'thickness', 'grab_tensile_md', 'grab_tensile_cd', 'grab_elongation',
    'wide_width_md', 'wide_width_cd', 'wide_width_2pct_md', 'wide_width_2pct_cd',
    'wide_width_5pct_md', 'wide_width_5pct_cd', 'cbr_puncture', 'trapezoid_tear',
    'trapezoid_tear_md', 'trapezoid_tear_cd', 'aos', 'water_flow', 'permittivity',
    'uv_percent', 'uv_hours',
]

NW_SPEC_KEYS = [
    'mass', 'thickness', 'grab_tensile_md', 'grab_tensile_cd', 'grab_elongation',
    'wide_width_md', 'wide_width_cd', 'cbr_puncture', 'trapezoid_tear',
    'trapezoid_tear_md', 'trapezoid_tear_cd', 'aos', 'water_flow', 'permittivity',
    'uv_percent', 'uv_hours',
]

GRID_SPEC_KEYS = [
    'tensile_md', 'tensile_cd', 'tensile_2_md', 'tensile_2_cd',
    'tensile_5_md', 'tensile_5_cd', 'stiffness_05', 'aperture_md', 'aperture_cd',
    'junction_efficiency', 'fabric_mass', 'fabric_grab', 'fabric_cbr',
    'fabric_flow', 'fabric_aos',
]


def make_specs(keys, **values):
    missing = set(values) - set(keys)
    if missing:
        raise ValueError('Unknown spec keys: %s' % missing)
    out = {k: None for k in keys}
    out.update(values)
    return out


def woven(pid, name, maker, series, desc, pdf, date, **spec):
    return {
        'id': pid, 'name': name, 'manufacturer': maker, 'category': 'woven',
        'series': series, 'polymer': spec.pop('polymer', 'Polypropylene'),
        'description': desc, 'specs': make_specs(WOVEN_SPEC_KEYS, **spec),
        'viewer_url': 'datasheets/' + pdf, 'source_date': date,
    }


def nonwoven(pid, name, maker, series, desc, pdf, date, nw_type, **spec):
    if nw_type == 'Civil':
        # Site convention: civil non-wovens leave mass and thickness empty.
        spec.pop('mass', None)
        spec.pop('thickness', None)
    return {
        'id': pid, 'name': name, 'manufacturer': maker, 'category': 'nonwoven',
        'series': series, 'polymer': spec.pop('polymer', 'Polypropylene'),
        'description': desc, 'type': nw_type,
        'specs': make_specs(NW_SPEC_KEYS, **spec),
        'viewer_url': 'datasheets/' + pdf, 'source_date': date,
    }


def grid(pid, name, maker, cat, gtype, series, desc, pdf, date, **spec):
    return {
        'id': pid, 'name': name, 'manufacturer': maker, 'category': cat,
        'type': gtype, 'polymer': spec.pop('polymer', 'PP'), 'series': series,
        'description': desc, 'specs': make_specs(GRID_SPEC_KEYS, **spec),
        'viewer_url': 'datasheets/' + pdf, 'source_date': date,
    }


# ---------------------------------------------------------------- PDF parsing

def pdftotext(path):
    r = subprocess.run(['pdftotext', '-layout', str(path), '-'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('pdftotext failed: ' + str(path))
    return r.stdout


def parse_usfabrics(path):
    lines = pdftotext(path).splitlines()
    mi = start = None
    for i, line in enumerate(lines):
        if 'PROPERTY' in line and 'TEST' in line and 'METRIC' in line:
            mi = line.index('METRIC')
            start = i + 1
            break
    if mi is None:
        raise ValueError('No property table in ' + str(path))
    rows = {}
    for line in lines[start:]:
        if not line.strip():
            continue
        s = line.strip()
        if s.startswith('(') or s.startswith('US ') or 'Shipping' in s:
            break
        prop = line[:mi].strip()
        cell = line[mi:].strip()
        if not cell or not prop:
            continue
        prop = re.split(r'\s{2,}', prop)[0].strip()
        if not prop or prop.isupper():
            continue
        rows.setdefault(prop, cell)

    spec = {}
    for prop, cell in rows.items():
        p = prop.lower()
        if p.startswith('weight'):
            spec['mass'] = round(pair(cell)[0], 2)
        elif p.startswith('thickness'):
            spec['thickness'] = round(pair(cell)[0], 3)
        elif 'grab tensile' in p:
            md, cd = pair(cell)
            spec['grab_tensile_md'] = round(md, 1)
            spec['grab_tensile_cd'] = None if cd is None else round(cd, 1)
        elif 'elongation' in p:
            spec['grab_elongation'] = round(pair(cell)[0], 1)
        elif 'wide width tensile' in p:
            md, cd = pair(cell)
            if '@ 2' in p:
                spec['wide_width_2pct_md'] = round(md, 2)
                spec['wide_width_2pct_cd'] = None if cd is None else round(cd, 2)
            elif '@ 5' in p:
                spec['wide_width_5pct_md'] = round(md, 2)
                spec['wide_width_5pct_cd'] = None if cd is None else round(cd, 2)
            elif '@ 10' not in p:
                spec['wide_width_md'] = round(md, 2)
                spec['wide_width_cd'] = None if cd is None else round(cd, 2)
        elif 'cbr puncture' in p:
            spec['cbr_puncture'] = round(pair(cell)[0], 1)
        elif 'trapezoidal tear' in p:
            md, cd = pair(cell)
            if cd is None:
                spec['trapezoid_tear'] = round(md, 1)
            else:
                spec['trapezoid_tear_md'] = round(md, 1)
                spec['trapezoid_tear_cd'] = round(cd, 1)
        elif 'apparent opening' in p:
            spec['aos'] = round(pair(cell)[0], 3)
        elif 'permittivity' in p:
            spec['permittivity'] = round(pair(cell)[0], 3)
        elif 'water flow' in p:
            spec['water_flow'] = round(pair(cell)[0], 1)
        elif 'uv resistance' in p and '500' in p:
            spec['uv_percent'] = round(pair(cell)[0], 1)
            spec['uv_hours'] = 500
    return spec


US_WOVEN = {
    '200': ('US Woven', 'Woven polypropylene. Separation and stabilization.'),
    '250': ('US Woven', 'Woven polypropylene. Separation and stabilization.'),
    '270': ('US Woven', 'Woven polypropylene. Separation and stabilization.'),
    '315': ('US Woven', 'Woven polypropylene. Separation and stabilization.'),
    '1540': ('US Filtration Woven', 'Woven polypropylene. Filtration.'),
    '2020': ('US Filtration Woven', 'Woven polypropylene monofilament. Filtration.'),
    '230': ('US Filtration Woven', 'Woven polypropylene. Filtration.'),
    '230c': ('US Filtration Woven', 'Woven polypropylene. Filtration.'),
    '350': ('US Filtration Woven', 'Woven polypropylene. Filtration.'),
    '640': ('US Filtration Woven', 'Woven polypropylene monofilament. Filtration.'),
    '670': ('US Filtration Woven', 'Woven polypropylene. Filtration.'),
    '830': ('US Filtration Woven', 'Woven polypropylene. Filtration.'),
    '840': ('US Filtration Woven', 'Woven polypropylene. Filtration.'),
    '2400': ('US Reinforcement Woven', 'High-strength woven polypropylene. Reinforcement and stabilization.'),
    '2500': ('US Reinforcement Woven', 'High-strength woven polypropylene. Reinforcement and stabilization.'),
    '2700': ('US Reinforcement Woven', 'High-strength woven polypropylene. Reinforcement and stabilization.'),
    '2800': ('US Reinforcement Woven', 'High-strength woven polypropylene. Reinforcement and stabilization.'),
    '3600': ('US Reinforcement Woven', 'High-strength woven polypropylene. Reinforcement and stabilization.'),
    '4800': ('US Reinforcement Woven', 'High-strength woven polypropylene. Reinforcement and stabilization.'),
    '5280': ('US Reinforcement Woven', 'High-strength woven polypropylene. Reinforcement and stabilization.'),
    '7200': ('US Reinforcement Woven', 'High-strength woven polypropylene. Reinforcement and stabilization.'),
    'ht300': ('US High Modulus Woven', 'High-modulus woven polypropylene. Reinforcement.'),
    'ht400': ('US High Modulus Woven', 'High-modulus woven polypropylene. Reinforcement.'),
    'ht500': ('US High Modulus Woven', 'High-modulus woven polypropylene. Reinforcement.'),
}

US_NW = {
    '80nw': 'Civil', '90nw': 'Civil', '100nw': 'Civil', '120nw': 'Civil',
    '135nw': 'Civil', '160nw': 'Civil', '180nw': 'Civil', '205nw': 'Civil',
    '250nw': 'Civil', '300nw': 'Civil', '380nw': 'Civil',
    '105nwe': 'Environmental', '165nwe': 'Environmental', '200nwe': 'Environmental',
    '225nwe': 'Environmental', '270nwe': 'Environmental', '330nwe': 'Environmental',
    '390nwe': 'Environmental', '425nwe': 'Environmental', '450nwe': 'Environmental',
    '500nwe': 'Environmental', '550nwe': 'Environmental', '600nwe': 'Environmental',
}


def usfabrics_products(src_repo):
    out = []
    for stem, (series, desc) in US_WOVEN.items():
        pdf = 'datasheets/us-fabrics/us-%s.pdf' % stem.lower()
        spec = parse_usfabrics(src_repo / 'pdfs/us-fabrics' / (stem + '.pdf'))
        out.append(woven('usfabrics-' + stem, 'US ' + stem.upper(), USF, series,
                         desc, pdf.replace('datasheets/', ''), 'Current', **spec))
    for stem, nw_type in US_NW.items():
        pdf = 'datasheets/us-fabrics/us-%s.pdf' % stem.lower()
        spec = parse_usfabrics(src_repo / 'pdfs/us-fabrics' / (stem + '.pdf'))
        if nw_type == 'Environmental':
            series = 'US Environmental Nonwoven'
            desc = 'Needle-punched non-woven polypropylene. Containment, drainage and filtration.'
        else:
            series = 'US Nonwoven'
            desc = 'Needle-punched non-woven polypropylene. Separation, filtration and drainage.'
        out.append(nonwoven('usfabrics-' + stem, 'US ' + stem.upper(), USF,
                            series, desc, pdf.replace('datasheets/', ''), 'Current',
                            nw_type, **spec))
    return out


# ---------------------------------------------------------------- Typar

TYPAR_STYLES = [
    ('SF20', 300, 500, 150, 0.55, 3.04, 14400),
    ('SF24', 420, 700, 200, 0.49, 2.10, 11400),
    ('SF27', 450, 750, 210, 0.35, 2.00, 10500),
    ('SF32', 625, 1000, 260, 0.30, 1.85, 6600),
    ('SF33', 650, 1100, 230, 0.46, 1.30, 6780),
    ('SF37', 725, 1200, 290, 0.22, 1.20, 4800),
    ('SF40', 750, 1250, 340, 0.21, 1.20, 4500),
    ('SF44', 900, 1575, 350, 0.20, 1.10, 4200),
    ('SF45', 940, 1600, 270, 0.25, 0.80, 4080),
    ('SF49', 1050, 1800, 290, 0.12, 0.56, 3000),
    ('SF56', 1100, 1850, 400, 0.10, 0.65, 3600),
    ('SF65', 1400, 2350, 390, 0.08, 0.45, 2100),
    ('SF78', 1680, 2900, 400, 0.075, 0.35, 1380),
    ('SF85', 1750, 3150, 530, 0.075, 0.40, 1800),
    ('SF95', 2050, 3500, 470, 0.075, 0.30, 900),
]
# Typar SF tensile strength, EN ISO 10319, kN/m (same values on old ASTM D4595 sheet)
TYPAR_SF_TENSILE = [3.4, 5.0, 5.5, 7.0, 8.0, 8.5, 9.0, 10.3, 12.0, 12.6,
                    13.1, 16.5, 20.0, 21.3, 25.0]

TYPAR_CLASSIC = [
    # style, grab lb, elong, tear lb, cbr lb, sieve, permittivity, flow gpm/ft2, uv
    ('3151', 35, 60, 15, None, None, 1.5, 235, None),
    ('3201', 60, 60, 25, None, 0.595, 1.0, 190, None),
    ('3301', 120, 60, 35, None, 0.297, 0.8, 95, None),
    ('3341', 120, 60, 40, None, 0.25, 0.7, 85, 70),
    ('3401', 130, 60, 60, 225, 0.21, 0.7, 60, 70),
    ('3501', 160, 60, 60, 310, 0.21, 0.5, 50, 70),
    ('3601', 240, 60, 90, 370, 0.105, 0.1, 15, 70),
    ('3801', 300, 60, 95, 510, 0.088, 0.1, 8, 70),
    ('3100', 335, 61, 74, 697, None, 0.123, None, None),
]


def typar_products():
    out = []
    for i, (style, grab, cbr, tear, aos, perm, flow) in enumerate(TYPAR_STYLES):
        out.append(nonwoven(
            'typar-' + style.lower(), 'Typar ' + style, TY, 'Typar SF',
            'Thermally bonded continuous-filament non-woven polypropylene. Separation and filtration.',
            'typar/typar-sf-tds.pdf', '2023', 'Civil',
            wide_width_md=TYPAR_SF_TENSILE[i], grab_tensile_md=grab,
            cbr_puncture=cbr, trapezoid_tear=tear, aos=aos, water_flow=flow,
            permittivity=perm,
        ))
    for style, grab, elong, tear, cbr_lb, aos, perm, gpm, uv in TYPAR_CLASSIC:
        out.append(nonwoven(
            'typar-' + style, 'Typar ' + style, TY, 'Typar Classic',
            'Heat-bonded continuous-filament non-woven polypropylene. Separation, drainage and filtration.',
            'typar/typar-classic-geotextiles.pdf', 'January 2013', 'Civil',
            grab_tensile_md=round(grab * 4.4482216, 1), grab_elongation=elong,
            trapezoid_tear=round(tear * 4.4482216, 1),
            cbr_puncture=None if cbr_lb is None else round(cbr_lb * 4.4482216, 1),
            aos=aos, water_flow=None if gpm is None else round(gpm * 40.746, 1),
            permittivity=perm, uv_percent=uv, uv_hours=500 if uv else None,
        ))
    out.append(nonwoven(
        'typar-3100t', 'Typar 3100T', TY, 'Typar Classic',
        'Heavyweight heat-bonded continuous-filament non-woven polypropylene. Separation, drainage and filtration.',
        'typar/typar-3100t.pdf', 'June 2013', 'Civil',
        grab_tensile_md=round(454 * 4.4482216, 1),
        grab_tensile_cd=round(422 * 4.4482216, 1),
        trapezoid_tear_md=round(127 * 4.4482216, 1),
        trapezoid_tear_cd=round(94 * 4.4482216, 1),
        cbr_puncture=round(697 * 4.4482216, 1), aos=0.074,
        permittivity=0.123, uv_percent=70, uv_hours=500,
    ))
    return out


# ---------------------------------------------------------------- Maccaferri

SYNTEEN_SC = [
    # product, file, ult kN/m, @5% kN/m or None, date
    ('SC14K', 'TDS-US-Synteen-SC14K-July-25.pdf', 210.2, 105.1, 'Rev. 00, July 2025'),
    ('SC20K', 'TDS-US-Synteen-SC20K-July-25.pdf', 300.3, 103.6, 'Rev. 00, July 2025'),
    ('SC30K', 'TDS-US-Synteen-SC30K-Apr-25.pdf', 437.8, None, 'Rev. 00, April 2025'),
    ('SC41K', 'TDS-US-Synteen-SC41K-July-25.pdf', 600.7, 204.3, 'Rev. 00, July 2025'),
    ('SC46K', 'TDS-US-Synteen-SC46K-July-25.pdf', 673.5, 277.3, 'Rev. 00, July 2025'),
    ('SC52K', 'TDS-US-Synteen-SC52K-July-25.pdf', 758.9, 291.9, 'Rev. 00, July 2025'),
    ('SC62K', 'TDS-US-Synteen-SC62K-Apr-25.pdf', 934.0, None, 'Rev. 00, April 2025'),
    ('SC68K', 'TDS-US-Synteen-SC68K-July-25.pdf', 986.5, 343.0, 'Rev. 00, July 2025'),
    ('SC7200', 'TDS-US-Synteen-SC7200-July-25.pdf', 105.1, 37.9, 'Rev. 00, July 2025'),
    ('SC9600', 'TDS-US-Synteen-SC9600-July-25.pdf', 140.1, 58.4, 'Rev. 00, July 2025'),
]

SYNTEEN_SFB = [
    ('SF20B', 30.6, 19.0, 24.0),
    ('SF35B', 52.5, 20.0, 28.0),
    ('SF55B', 74.4, 21.0, 28.0),
]


def maccaferri_products():
    """Return (woven, nonwoven, grid) lists."""
    w = []
    w.append(woven(
        'maccaferri-mactex-mxw13', 'MacTex MXW13', MACCA, 'MacTex Woven',
        'Woven polypropylene stabilization geotextile.',
        'maccaferri/mactex-mxw13.pdf', 'Rev. 01, January 2009',
        mass=214, grab_tensile_md=1401, grab_elongation=15,
        cbr_puncture=4450, trapezoid_tear=512, aos=0.425, water_flow=160,
        permittivity=0.05, uv_percent=70, uv_hours=500,
    ))
    w.append(woven(
        'maccaferri-mactex-w1-065s', 'MacTex W1 065S', MACCA, 'MacTex W1',
        'Woven polypropylene geotextile.',
        'maccaferri/mactex-w1-065s.pdf', 'Rev. 03a, July 2024',
        wide_width_md=65, wide_width_cd=65, cbr_puncture=8000, aos=0.225,
    ))
    for sku, width, cbr_k, flow_l, o90 in [
        ('10S', 110, 10.20, 1.20, 80.0),
        ('15S', 160, 15.00, 32.0, 120.0),
    ]:
        w.append(woven(
            'maccaferri-mactex-w2-' + sku.lower(), 'MacTex W2 ' + sku, MACCA,
            'MacTex W2', 'High-strength woven polyester geotextile.',
            'maccaferri/mactex-w2-%s.pdf' % sku.lower(), 'Rev. 03a, June 2024',
            polymer='Polyester', wide_width_md=width, wide_width_cd=width,
            cbr_puncture=round(cbr_k * 1000, 1),
            water_flow=round(flow_l * 60, 1), aos=round(o90 / 1000.0, 3),
        ))
    for sku, src, ult, five, date in SYNTEEN_SC:
        spec = dict(wide_width_md=ult, polymer='Polyester')
        if five is not None:
            spec['wide_width_5pct_md'] = five
        w.append(woven(
            'maccaferri-synteen-' + sku.lower(), 'Synteen ' + sku, MACCA,
            'Synteen SC', 'High-strength woven polyester reinforcement geotextile (uniaxial, MD).',
            'maccaferri/synteen-%s.pdf' % sku.lower(), date, **spec,
        ))

    nw = []
    nw.append(nonwoven(
        'maccaferri-mactex-h5000', 'MacTex H5000', MACCA, 'MacTex H',
        'Needle-punched and thermocalendered non-woven polypropylene. Separation and filtration.',
        'maccaferri/mactex-h5000.pdf', 'Rev. 02a, July 2024', 'Civil',
        wide_width_md=31, wide_width_cd=31, cbr_puncture=5600, aos=0.065,
        water_flow=2400,
    ))
    for sku, tens, cbr, o90 in [('500', 6, 1050, 0.095), ('1000', 8, 1500, 0.090)]:
        nw.append(nonwoven(
            'maccaferri-mactex-ht' + sku, 'MacTex HT ' + sku, MACCA, 'MacTex HT',
            'Needle-punched and thermocalendered non-woven polypropylene. Separation and filtration.',
            'maccaferri/mactex-ht.pdf', 'Rev. 00b, January 2020', 'Civil',
            wide_width_md=tens, cbr_puncture=cbr, aos=o90,
        ))

    g = []
    for sku, ult, ap_md, ap_cd in SYNTEEN_SFB:
        g.append(grid(
            'maccaferri-synteen-' + sku.lower(), 'Synteen ' + sku, MACCA,
            'geogrid', 'Biaxial', 'Synteen SF',
            'PVC-coated woven polyester biaxial geogrid.',
            'geogrids/maccaferri/synteen-%s.pdf' % sku.lower(),
            'Rev. 00, January 2025',
            polymer='PET', tensile_md=ult, tensile_cd=ult,
            aperture_md=ap_md, aperture_cd=ap_cd,
        ))
    return w, nw, g


# ---------------------------------------------------------------- Tenax

TENAX_LBO = [
    # label, id slug, file, ult md/cd, @2 md/cd, @5 md/cd, aperture md/cd, junction
    ('LBO 170', 'lbo-170', 'LBO-170-Data-Sheet.pdf', (12.8, 13.5), (4.1, 5.5), (8.0, 10.5), (35, 42), 93),
    ('LBO 170L', 'lbo-170l', 'LBO-170L-Data-Sheet.pdf', (12.4, 12.4), (4.1, 4.1), (8.0, 8.0), (35, 42), 93),
    ('LBO 170LL', 'lbo-170ll', 'LBO-170LL-Data-Sheet.pdf', (11.7, 11.7), (3.6, 3.6), (6.6, 6.6), (35, 42), 93),
    ('LBO 190', 'lbo-190', 'LBO-190-Data-Sheet.pdf', (15.0, 15.0), (6.0, 6.0), (11.0, 11.0), (35, 45), 93),
    ('LBO 202 Type 1', 'lbo-202', 'LBO-202-Type-1-Data-Sheet.pdf', (12.4, 19.0), (4.1, 6.6), (8.5, 13.4), (27, 37), 93),
    ('LBO 220', 'lbo-220', 'LBO-220-Data-Sheet.pdf', (20.0, 20.0), (7.0, 7.0), (14.0, 14.0), (36, 31), 93),
    ('LBO 225', 'lbo-225', 'LBO-225-Data-Sheet.pdf', (25.0, 25.0), (8.9, 8.9), (16.9, 16.9), (40, 27), 93),
    ('LBO 302 Type 2', 'lbo-302', 'LBO-302-Type-2-Data-Sheet.pdf', (19.2, 28.8), (6.0, 9.0), (11.8, 19.6), (28, 38), 93),
    ('LBO 330', 'lbo-330', 'LBO-330-Data-Sheet.pdf', (30.0, 30.0), (10.5, 10.5), (21.0, 21.0), (40, 27), 93),
    ('LBO 370', 'lbo-370', 'LBO-370-Data-Sheet.pdf', (26.3, 28.0), (10.0, 9.5), (17.5, 17.5), (65, 65), 93),
    ('LBO 440', 'lbo-440', 'LBO-440-Data-Sheet.pdf', (40.0, 40.0), (14.0, 15.0), (28.0, 30.0), (35, 45), 93),
]

TENAX_LBO_HM = [
    # label, slug, file, aperture md/cd, stiffness_05, @2 md/cd, @5 md/cd, date
    ('LBO HM 2', 'lbo-hm-2', 'Data_Sheet_TENAX_LBO_HM_2_e.pdf', (41, 31), None, (8.0, 8.0), (14.5, 14.5), 'Rev. 04/2013'),
    ('LBO HM 3', 'lbo-hm-3', 'Data_Sheet_TENAX_LBO_HM_3_e.pdf', (40, 27), 5.0, (12.0, 12.0), (None, None), 'Rev. 01/2011'),
    ('LBO HM 3 L', 'lbo-hm-3l', 'Data_Sheet_TENAX_LBO_HM_3L_e.pdf', (55, 60), 5.0, (12.0, 12.0), (None, None), '2015'),
    ('LBO HM 4', 'lbo-hm-4', 'Data_Sheet_TENAX_LBO_HM_4_e.pdf', (40, 27), 6.0, (15.5, 16.5), (None, None), 'Rev. 02/2012'),
]

TENAX_GT = [
    # label, slug, lbo key, file, junction
    ('GT 202', 'gt-202', 'lbo-202', 'GT-202-Data-Sheet.pdf', 93),
    ('GT 220', 'gt-220', 'lbo-220', 'GT-220-Data-Sheet.pdf', 93),
    ('GT 302', 'gt-302', 'lbo-302', 'GT-302-Data-Sheet.pdf', 93),
    ('GT 330', 'gt-330', 'lbo-330', 'GT-330-Data-Sheet.pdf', 90),
    ('GT 440', 'gt-440', 'lbo-440', 'GT-440-Data-Sheet.pdf', 93),
]

TENAX_GT_HM = [
    # label, slug, file, aperture md/cd, stiffness, @2 md/cd, date
    ('GT HM 2', 'gt-hm-2', 'Data_Sheet_TENAX_GT_HM_2_e.pdf', (41, 31), 8.0, (14.5, 14.5), 'Rev. 12/2014'),
    ('GT HM 3', 'gt-hm-3', 'Data_Sheet_TENAX_GT_HM_3_e.pdf', (40, 27), 5.0, (12.0, 12.0), 'Rev. 12/2011'),
    ('GT HM 4', 'gt-hm-4', 'Data_Sheet_TENAX_GT_HM_4_e.pdf', (40, 27), 6.5, (15.5, 16.5), 'Rev. 11/2011'),
]


def tenax_products():
    g, c = [], []
    lbo_map = {}
    for label, slug, src, ult, t2, t5, ap, junction in TENAX_LBO:
        lbo_map['lbo-' + slug.split('-')[-1]] = (ult, t2, t5, ap, junction)
        g.append(grid(
            'tenax-' + slug, label, TENAX, 'geogrid', 'Biaxial', 'TENAX LBO',
            'Biaxial polypropylene geogrid for soil stabilization and base reinforcement.',
            'geogrids/tenax/%s.pdf' % slug, 'Rev. 25.1',
            tensile_md=ult[0], tensile_cd=ult[1],
            tensile_2_md=t2[0], tensile_2_cd=t2[1],
            tensile_5_md=t5[0], tensile_5_cd=t5[1],
            aperture_md=ap[0], aperture_cd=ap[1], junction_efficiency=junction,
        ))
    for label, slug, src, ap, stiff, t2, t5, date in TENAX_LBO_HM:
        vals = dict(tensile_md=None, tensile_cd=None,
                    tensile_2_md=t2[0], tensile_2_cd=t2[1],
                    stiffness_05=stiff,
                    aperture_md=ap[0], aperture_cd=ap[1])
        if t5[0] is not None:
            vals['tensile_5_md'] = t5[0]
            vals['tensile_5_cd'] = t5[1]
        g.append(grid(
            'tenax-' + slug, label, TENAX, 'geogrid', 'Biaxial', 'TENAX LBO HM',
            'High-modulus biaxial polypropylene geogrid for base reinforcement.',
            'geogrids/tenax/%s.pdf' % slug, date, **vals,
        ))
    for label, slug, lbo_key, src, junction in TENAX_GT:
        ult, t2, t5, ap, _ = lbo_map[lbo_key]
        flow = 5689 if slug != 'gt-330' else 4480
        c.append(grid(
            'tenax-' + slug, label, TENAX, 'composite', 'Biaxial', 'TENAX GT',
            'Geogrid-geotextile composite: biaxial polypropylene geogrid bonded to nonwoven polypropylene geotextile. Separation, filtration and reinforcement.',
            'composites/tenax/%s.pdf' % slug, 'Rev. 25.1',
            tensile_md=ult[0], tensile_cd=ult[1],
            tensile_2_md=t2[0], tensile_2_cd=t2[1],
            tensile_5_md=t5[0], tensile_5_cd=t5[1],
            aperture_md=ap[0], aperture_cd=ap[1], junction_efficiency=junction,
            fabric_flow=flow, fabric_aos=0.212,
        ))
    for label, slug, src, ap, stiff, t2, date in TENAX_GT_HM:
        c.append(grid(
            'tenax-' + slug, label, TENAX, 'composite', 'Biaxial', 'TENAX GT HM',
            'High-modulus geogrid-geotextile composite: biaxial polypropylene geogrid bonded to nonwoven polypropylene geotextile.',
            'composites/tenax/%s.pdf' % slug, date,
            tensile_2_md=t2[0], tensile_2_cd=t2[1], stiffness_05=stiff,
            aperture_md=ap[0], aperture_cd=ap[1],
            fabric_mass=165, fabric_aos=0.06,
        ))
    return g, c


# ---------------------------------------------------------------- TenCate Polyfelt

POLYFELT_TS = [
    # grade, tensile md=cd kN/m, CBR N, perm l/m2s, O90 um
    ('TS 10', 8, 1240, 140, 130),
    ('TS 20', 10, 1500, 125, 115),
    ('TS 30', 12, 1800, 105, 100),
    ('TS 40', 14, 2100, 125, 100),
    ('TS 50', 16, 2350, 115, 100),
    ('TS 60', 20, 3050, 90, 95),
    ('TS 65', 22, 3350, 85, 95),
    ('TS 70', 25, 3850, 80, 90),
    ('TS 80', 29, 4400, 75, 90),
]

POLYFELT_F = [
    # grade, tensile md=cd, CBR N, perm l/m2s, O90 um
    ('F 60', 30, 4600, 60, 80),
    ('F 70', 32, 4800, 45, 80),
    ('F 80', 35, 6500, 30, 80),
]


def tencate_products():
    out = []
    for grade, tensile, cbr, perm_l, o90 in POLYFELT_TS:
        out.append(nonwoven(
            'tencate-polyfelt-ts' + grade.split()[1], 'Polyfelt ' + grade, TENCATE,
            'Polyfelt TS',
            'Mechanically bonded continuous-filament non-woven polypropylene. Separation and filtration.',
            'tencate/polyfelt-ts.pdf', '2016', 'Civil',
            wide_width_md=tensile, wide_width_cd=tensile,
            cbr_puncture=cbr, aos=round(o90 / 1000.0, 3),
            water_flow=round(perm_l * 60, 1),
        ))
    for grade, tensile, cbr, perm_l, o90 in POLYFELT_F:
        out.append(nonwoven(
            'tencate-polyfelt-' + grade.replace(' ', '').lower(), 'Polyfelt ' + grade,
            TENCATE, 'Polyfelt F',
            'Two-layer continuous-filament non-woven polypropylene. Filtration and protection.',
            'tencate/polyfelt-f.pdf', '2011', 'Civil',
            wide_width_md=tensile, wide_width_cd=tensile,
            cbr_puncture=cbr, aos=round(o90 / 1000.0, 3),
            water_flow=round(perm_l * 60, 1),
        ))
    return out


# ---------------------------------------------------------------- Tensar

def tensar_products():
    return [
        grid('tensar-bx1120', 'BX1120', TENSAR, 'geogrid', 'Biaxial',
             'Tensar Biaxial BX', 'Integrally formed biaxial polypropylene geogrid.',
             'geogrids/tensar/bx1120.pdf', 'December 2024',
             tensile_md=12.4, tensile_cd=19.0,
             tensile_2_md=4.1, tensile_2_cd=6.6,
             tensile_5_md=8.5, tensile_5_cd=13.4,
             aperture_md=25, aperture_cd=33),
        grid('tensar-bxsq100', 'BXSQ100', TENSAR, 'geogrid', 'Biaxial',
             'Tensar Biaxial Square SQ', 'Integrally formed biaxial polypropylene square geogrid.',
             'geogrids/tensar/bxsq100.pdf', 'July 2020',
             tensile_md=12.5, tensile_cd=12.5,
             tensile_2_md=4.5, tensile_2_cd=4.5,
             tensile_5_md=8.5, tensile_5_cd=8.5,
             aperture_md=38, aperture_cd=38, junction_efficiency=93),
    ]


# ---------------------------------------------------------------- file copy

SOURCE_FILES = {}


def add_copy(src, rel_dst, key):
    SOURCE_FILES.setdefault(key, (Path(src), 'datasheets/' + rel_dst))


def plan_sources(src_repo, ext):
    # US Fabrics
    for stem in list(US_WOVEN) + list(US_NW):
        add_copy(src_repo / 'pdfs/us-fabrics' / (stem + '.pdf'),
                 'us-fabrics/us-%s.pdf' % stem.lower(), 'usfabrics-' + stem)
    # Typar
    add_copy(src_repo / 'pdfs/typar/SF_TDS.pdf',
             'typar/typar-sf-tds.pdf', 'typar-sf')
    add_copy(src_repo / 'pdfs/typar/Geotextiles.pdf',
             'typar/typar-classic-geotextiles.pdf', 'typar-classic')
    add_copy(src_repo / 'pdfs/typar/3100T.pdf',
             'typar/typar-3100t.pdf', 'typar-3100t')
    # Maccaferri
    add_copy(src_repo / 'pdfs/maccaferri/TDS-MacTex-MXW13.pdf',
             'maccaferri/mactex-mxw13.pdf', 'maccaferri-mactex-mxw13')
    add_copy(src_repo / 'pdfs/maccaferri/TDS-UK-MacTex-W1-065S.pdf',
             'maccaferri/mactex-w1-065s.pdf', 'maccaferri-mactex-w1-065s')
    for sku in ('10S', '15S'):
        add_copy(src_repo / ('pdfs/maccaferri/TDS-UK-MacTex-W2-%s.pdf' % sku),
                 'maccaferri/mactex-w2-%s.pdf' % sku.lower(),
                 'maccaferri-mactex-w2-' + sku.lower())
    for sku, src, _, _, _ in SYNTEEN_SC:
        add_copy(src_repo / 'pdfs/maccaferri' / src,
                 'maccaferri/synteen-%s.pdf' % sku.lower(),
                 'maccaferri-synteen-' + sku.lower())
    add_copy(src_repo / 'pdfs/maccaferri/TDS-UK-MacTex-H.pdf',
             'maccaferri/mactex-h5000.pdf', 'maccaferri-mactex-h5000')
    add_copy(src_repo / 'pdfs/maccaferri/TDS-UK-MacTex-HT.pdf',
             'maccaferri/mactex-ht.pdf', 'maccaferri-mactex-ht')
    for sku, _, _, _ in SYNTEEN_SFB:
        add_copy(src_repo / ('pdfs/maccaferri/TDS-US-Synteen-%s-Apr-25.pdf' % sku),
                 'geogrids/maccaferri/synteen-%s.pdf' % sku.lower(),
                 'maccaferri-synteen-' + sku.lower())
    # Tenax
    for label, slug, src, *_ in TENAX_LBO:
        add_copy(ext / 'tenax' / src, 'geogrids/tenax/%s.pdf' % slug, 'tenax-' + slug)
    for label, slug, src, *_ in TENAX_LBO_HM:
        add_copy(ext / 'tenax' / src, 'geogrids/tenax/%s.pdf' % slug, 'tenax-' + slug)
    for label, slug, lbo, src, _ in TENAX_GT:
        add_copy(ext / 'tenax' / src, 'composites/tenax/%s.pdf' % slug, 'tenax-' + slug)
    for label, slug, src, *_ in TENAX_GT_HM:
        add_copy(ext / 'tenax' / src, 'composites/tenax/%s.pdf' % slug, 'tenax-' + slug)
    # TenCate
    add_copy(ext / 'tencate/polyfelt-ts.pdf',
             'tencate/polyfelt-ts.pdf', 'tencate-polyfelt-ts')
    add_copy(ext / 'tencate/polyfelt-f.pdf',
             'tencate/polyfelt-f.pdf', 'tencate-polyfelt-f')
    # Tensar
    add_copy(ext / 'tensar/bx1120.pdf', 'geogrids/tensar/bx1120.pdf', 'tensar-bx1120')
    add_copy(ext / 'tensar/bxsq100.pdf', 'geogrids/tensar/bxsq100.pdf', 'tensar-bxsq100')


def viewer_map():
    m = {}
    for key, (src, rel) in SOURCE_FILES.items():
        m[key] = rel.replace('datasheets/', '')
    return m


def copy_datasheets():
    done = set()
    for key, (src, rel) in SOURCE_FILES.items():
        if rel in done:
            continue
        dst = ROOT / rel
        if not src.is_file():
            raise FileNotFoundError(str(src))
        compress_pdf(src, dst)
        done.add(rel)
    print('PDFs copied/compressed: %d' % len(done))


# ---------------------------------------------------------------- JSON merge

def set_ids_viewers(products):
    """Fix viewer_url for shared/multiple source keys using product ids."""
    for p in products:
        maker = p['manufacturer']
        if maker == USF:
            p['viewer_url'] = 'datasheets/us-fabrics/us-%s.pdf' % p['id'].split('-', 1)[1]
        elif maker == TY:
            pass
        elif maker == MACCA:
            if p['category'] == 'nonwoven':
                p['viewer_url'] = 'datasheets/maccaferri/mactex-h5000.pdf' if p['id'].endswith('h5000') else 'datasheets/maccaferri/mactex-ht.pdf'
        elif maker == TENAX:
            pass
    return products


def merge_dataset(fname, new_rows, add_makers=None, new_source=None):
    path = ROOT / 'data' / fname
    data = json.loads(path.read_text())
    existing_ids = {p['id'] for p in data['products']}
    dup = [p['id'] for p in new_rows if p['id'] in existing_ids]
    if dup:
        raise ValueError('Duplicate IDs in %s: %s' % (fname, dup))
    data['products'].extend(new_rows)
    data['updated'] = '2026-12-16'
    if new_source:
        data['source'] = new_source
    elif add_makers:
        src = data['source']
        suffix = ' public datasheets'
        base = src[:-len(suffix)] if src.endswith(suffix) else src
        names = [n.strip() for n in base.replace(' and ', ', ').split(',') if n.strip()]
        for maker in add_makers:
            if maker not in names:
                names.append(maker)
        data['source'] = ', '.join(names[:-1]) + ' and ' + names[-1] + suffix
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    print('%s: %d products (+%d)' % (fname, len(data['products']), len(new_rows)))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    src_repo = Path(sys.argv[1]).resolve()
    ext = Path(sys.argv[2] if len(sys.argv) > 2 else '/tmp/na_sources').resolve()

    plan_sources(src_repo, ext)
    copy_datasheets()

    us = usfabrics_products(src_repo)
    us_w = [p for p in us if p['category'] == 'woven']
    us_nw = [p for p in us if p['category'] == 'nonwoven']
    ty = typar_products()
    mac_w, mac_nw, mac_g = maccaferri_products()
    tenax_g, tenax_c = tenax_products()
    tc = tencate_products()
    ts_g = tensar_products()

    merge_dataset('woven.json', us_w + mac_w, add_makers=[USF, MACCA])
    merge_dataset('nonwoven.json', us_nw + ty + mac_nw + tc,
                  add_makers=[USF, TY, MACCA, TENCATE])
    grids_source = ('Public product datasheets from Titan Environmental Containment, Solmax, '
                    'Naue GmbH & Co. KG, Layfield Group Ltd., Tensar International Corporation, '
                    'Texel Technical Materials Inc., Strata, Terrafix Geosynthetics Inc., '
                    'HUESKER Synthetic GmbH, Maccaferri and Tenax.')
    merge_dataset('grids.json', mac_g + tenax_g + tenax_c + ts_g, new_source=grids_source)

    # Logos: copy PNG marks generated from the SVG files.
    for name in ('usfabrics', 'typar', 'tencate', 'tenax'):
        src = ext / 'logos' / (name + '.png')
        if not src.is_file():
            raise FileNotFoundError(str(src))
        shutil.copyfile(src, ROOT / 'logos' / (name + '.png'))
    print('Done.')


if __name__ == '__main__':
    main()
