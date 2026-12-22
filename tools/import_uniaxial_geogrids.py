#!/usr/bin/env python3
"""Add missing uniaxial geogrids from current and legacy datasheets.

Usage:
  python3 tools/import_uniaxial_geogrids.py /tmp/uniaxial

The source folder holds the downloaded PDFs listed in COPIES. The script
copies and compresses them into datasheets/geogrids/<maker>/, appends the
rows below to data/grids.json and updates the dataset source string.
Metric values come from the linked PDFs. Older rows for the same grade stay
unchanged; this script only adds new rows.
"""
import json
import sys
from pathlib import Path

from compress_pdfs import compress_pdf

ROOT = Path(__file__).resolve().parent.parent

GRID_SPEC_KEYS = [
    'tensile_md', 'tensile_cd', 'tensile_2_md', 'tensile_2_cd',
    'tensile_5_md', 'tensile_5_cd', 'stiffness_05', 'aperture_md', 'aperture_cd',
    'junction_efficiency', 'fabric_mass', 'fabric_grab', 'fabric_cbr',
    'fabric_flow', 'fabric_aos',
]


def grid(pid, name, maker, gtype, series, desc, pdf, date, polymer, **spec):
    bad = set(spec) - set(GRID_SPEC_KEYS)
    if bad:
        raise ValueError('Unknown spec keys: %s' % bad)
    specs = {k: None for k in GRID_SPEC_KEYS}
    specs.update(spec)
    return {
        'id': pid, 'name': name, 'manufacturer': maker, 'category': 'geogrid',
        'type': gtype, 'polymer': polymer, 'series': series,
        'description': desc, 'specs': specs,
        'viewer_url': 'datasheets/' + pdf, 'source_date': date,
    }


ROWS = []
COPIES = []  # (source file in /tmp/uniaxial, destination under datasheets/)


def add(src, dst, rows):
    COPIES.append((src, dst))
    ROWS.extend(rows)


# ------------------------------------------------------------ Tensar legacy UX
TENSAR = 'Tensar International Corporation'
UX_L = 'Integrally formed high-density polyethylene (HDPE) structural geogrid. Legacy uniaxial soil reinforcement range, superseded by the UX MSE and UX HS grades.'
add('tensar_ux_fly_2012.pdf', 'geogrids/tensar/ux-legacy-2012.pdf', [
    grid('tensar-ux%d' % n, 'UX%d' % n, TENSAR, 'Uniaxial', 'Tensar UX (legacy)',
         UX_L, 'geogrids/tensar/ux-legacy-2012.pdf', 'July 2012', 'HDPE',
         tensile_md=ult, tensile_5_md=five)
    for n, ult, five in [
        (1100, 58, 27), (1400, 70, 31), (1500, 114, 52),
        (1600, 144, 58), (1700, 175, 75), (1800, 210, 95),
    ]
])

# ------------------------------------------------------------ Maccaferri
MACCA = 'Maccaferri'
WG_D = 'Woven high-tenacity polyester (PET) geogrid with a polymeric coating for soil reinforcement and stabilization.'
add('macca_macgrid_wg_2015.pdf', 'geogrids/maccaferri/macgrid-wg-series-2015.pdf', [
    grid('maccaferri-macgrid-wg-%d' % n, 'MacGrid WG %d' % n, MACCA, 'Uniaxial',
         'MacGrid WG', WG_D, 'geogrids/maccaferri/macgrid-wg-series-2015.pdf',
         'Rev. 02, 04.06.2015', 'PET',
         tensile_md=ult, tensile_2_md=t2, tensile_5_md=t5,
         aperture_md=cd, aperture_cd=28)
    for n, ult, t2, t5, cd in [
        (3, 35, 9, 18, 25), (5, 55, 14, 28, 24), (6, 65, 16, 33, 24),
        (8, 80, 20, 40, 23), (20, 200, 50, 100, 19),
    ]
])
ROWS.append(grid(
    'maccaferri-paralink-200', 'ParaLink 200', MACCA, 'Uniaxial', 'ParaLink',
    'Strip-bonded uniaxial geogrid with high-tenacity polyester (PET) core tendons encased in a polyethylene sheath for soil reinforcement.',
    'geogrids/maccaferri/paralink-series.pdf', 'Rev. 10, 29.08.2016', 'PET',
    tensile_md=206,
))

# ------------------------------------------------------------ Layfield PET
LAY = 'Layfield Group Ltd.'
PET_D = 'Polyester (PET) geogrid made from a woven matrix of high-tenacity polyester fibers with a protective polymer coating. Uniaxial soil reinforcement.'
add_layfield = [
    grid('layfield-pet-uniaxial-%dxt' % n, 'PET %dXT' % n, LAY, 'Uniaxial',
         'PET Geogrid', PET_D, 'geogrids/layfield/pet-uniaxial-geogrid.pdf',
         'July 2024', 'PET', tensile_md=ult)
    for n, ult in [
        (3, 53.3), (5, 68.6), (7, 91.9), (8, 110.9),
        (10, 148.8), (20, 233.4), (22, 306.4), (24, 408.5),
    ]
]

# ------------------------------------------------------------ Carthage SF
CAR = 'Carthage Mills'
SF_D = 'Woven high-tenacity polyester (PET) yarns with PVC coating. Uniaxial soil reinforcement for retaining walls and slopes.'
add('carthage_sf20.pdf', 'geogrids/carthage/sf20.pdf', [
    grid('carthage-sf20', 'SF20', CAR, 'Uniaxial', 'SF', SF_D,
         'geogrids/carthage/sf20.pdf', 'Effective January 2026', 'PET',
         tensile_md=39.4, aperture_md=19.0, aperture_cd=24.0)])
add('carthage_sf35.pdf', 'geogrids/carthage/sf35.pdf', [
    grid('carthage-sf35', 'SF35', CAR, 'Uniaxial', 'SF', SF_D,
         'geogrids/carthage/sf35.pdf', 'Effective January 2026', 'PET',
         tensile_md=52.5, aperture_md=20, aperture_cd=28)])
add('carthage_sf55.pdf', 'geogrids/carthage/sf55.pdf', [
    grid('carthage-sf55', 'SF55', CAR, 'Uniaxial', 'SF', SF_D,
         'geogrids/carthage/sf55.pdf', 'Effective January 2026', 'PET',
         tensile_md=74.4, aperture_md=21, aperture_cd=28)])
add('carthage_sf65.pdf', 'geogrids/carthage/sf65.pdf', [
    grid('carthage-sf65', 'SF65', CAR, 'Uniaxial', 'SF', SF_D,
         'geogrids/carthage/sf65.pdf', 'Effective January 2026', 'PET',
         tensile_md=90.5, aperture_md=20, aperture_cd=25.4)])

# ------------------------------------------------------------ Tenax TT
TENAX = 'Tenax'
TT_D = 'Mono-oriented high-density polyethylene (HDPE) geogrid for soil retaining walls and reinforced slopes.'
for n, ult, five in [(45, 50, 27), (60, 68, 35), (90, 98, 53),
                     (120, 128, 70), (150, 150, 80)]:
    add('tenax_tt%d.pdf' % n, 'geogrids/tenax/tt-%d.pdf' % n, [
        grid('tenax-tt-%d' % n, 'TT %d' % n, TENAX, 'Uniaxial', 'TENAX TT',
             TT_D, 'geogrids/tenax/tt-%d.pdf' % n, 'Rev. 25.1', 'HDPE',
             tensile_md=ult, tensile_5_md=five)])
add('tenax_tt_cedd_2025.pdf', 'geogrids/tenax/tt-160.pdf', [
    grid('tenax-tt-160', 'TT 160', TENAX, 'Uniaxial', 'TENAX TT', TT_D,
         'geogrids/tenax/tt-160.pdf', 'RF 1/2025', 'HDPE',
         tensile_md=160)])

# ------------------------------------------------------------ Strata
STRATA = 'Strata'
SGU_D = 'Knitted high-tenacity polyester (PET) geogrid with a polymeric coating. Uniaxial soil reinforcement for retaining walls and slopes.'
add('strata_sgu_global.pdf', 'geogrids/strata/stratagrid-sgu-series.pdf', [
    grid('strata-sgu-%d' % n, 'SGU %d' % n, STRATA, 'Uniaxial',
         'StrataGrid SGU', SGU_D, 'geogrids/strata/stratagrid-sgu-series.pdf',
         'StrataGrid global line commercial product data', 'PET',
         tensile_md=ult, tensile_5_md=five)
    for n, ult, five in [
        (40, 40, 18), (60, 60, 27), (80, 80, 36), (100, 100, 45),
        (120, 120, 54), (150, 150, 67.5), (180, 180, 75.6),
        (200, 200, 80), (300, 300, 120), (400, 400, 160),
    ]
])
SG_D = 'Knitted high-tenacity polyester (PET) geogrid with a polymeric coating. Legacy uniaxial range, superseded by the SGU series.'
add('strata_legacy_productdata.pdf', 'geogrids/strata/stratagrid-legacy-line.pdf', [
    grid('strata-sg-%d' % n, 'SG%d' % n, STRATA, 'Uniaxial',
         'StrataGrid SG (legacy)', SG_D,
         'geogrids/strata/stratagrid-legacy-line.pdf', 'Revised 06/2020', 'PET',
         tensile_md=ult)
    for n, ult in [
        (200, 52.5), (350, 73.0), (500, 93.4), (550, 118.9), (650, 145.9),
        (700, 172.2), (1200, 200.0), (1300, 300.0), (1400, 400.0),
    ]
])

# ------------------------------------------------------------ US Fabrics
USF = 'US Fabrics'
ROWS.append(grid(
    'usfabrics-sgu120', 'SGU120', USF, 'Uniaxial', 'StrataGrid SGU',
    'Knitted polyester (PET) geogrid. Uniaxial soil reinforcement. Formerly StrataGrid SG550.',
    'geogrids/us-fabrics/sgu120.pdf', 'SGU120 data sheet', 'PET',
    tensile_md=120,
))
COPIES.append(('usfabrics_sgu120.pdf', 'geogrids/us-fabrics/sgu120.pdf'))

# ------------------------------------------------------------ Terrafix TGU
TFX = 'Terrafix Geosynthetics Inc.'
TGU_D = 'Knitted high-tenacity polyester (PET) geogrid with a durable polymeric coating. Uniaxial soil reinforcement.'
tgu_rows = []
for n in [40, 60, 80, 100, 120, 150, 180, 200, 300, 400]:
    add('terrafix_tgu%d.pdf' % n, 'geogrids/terrafix/tgu-%d.pdf' % n, [])
    tgu_rows.append(grid(
        'terrafix-tgu-%d' % n, 'TGU %d' % n, TFX, 'Uniaxial', 'Terrafix TGU',
        TGU_D, 'geogrids/terrafix/tgu-%d.pdf' % n, 'TGU datasheet', 'PET',
        tensile_md=n))
ROWS.extend(tgu_rows)

# ------------------------------------------------------------ Titan Pyramid
TIT = 'Titan Environmental Containment'
PYR_D = 'Woven high-tenacity polyester (PET) geogrid with PVC coating. Uniaxial soil reinforcement for retaining walls and slopes.'
for n, ult, five, date in [
    (50, 50, 22, 'Rev. August 2023'), (60, 60, 25.5, 'Rev. March 2024'),
    (80, 80, 33.2, 'Rev. March 2024'), (100, 100, 42, 'Rev. March 2024'),
    (120, 120, 48, 'Rev. August 2023'), (150, 150, 51, 'Rev. August 2023'),
    (200, 200, 70, 'Rev. August 2023'), (250, 250, 85, 'Rev. August 2023'),
    (400, 400, 113.2, 'Rev. August 2023'),
]:
    add('titan_pyramid%d.pdf' % n, 'geogrids/titan/pyramid-grid-%d.pdf' % n, [
        grid('titan-pyramid-grid-%d' % n, 'Pyramid Grid %d' % n, TIT,
             'Uniaxial', 'Titan Pyramid Grid', PYR_D,
             'geogrids/titan/pyramid-grid-%d.pdf' % n, date, 'PET',
             tensile_md=ult, tensile_5_md=five)])

# ------------------------------------------------------------ Hanes TerraGrid
HAN = 'Hanes Geo Components'
TG_D = 'High-tenacity polyester (PET) yarns with a polymer coating. Uniaxial geogrid for soil reinforcement.'
for key, name, md, cd in [
    ('sr18', 'SR18', 24.8, 20.4), ('20b', '20B', 30.6, 30.6),
    ('35', '35', 52.5, None), ('55', '55', 74.4, None),
    ('65', '65', 90.5, None), ('80', '80', 110.2, None),
    ('90', '90', 131.3, None), ('110', '110', 150.3, None),
    ('180', '180', 211.6, None), ('190', '190', 300, None),
    ('350', '350', 402.8, None),
]:
    add('hanes_%s.pdf' % key, 'geogrids/hanes/terragrid-%s.pdf' % key, [
        grid('hanes-terragrid-%s' % key, 'TerraGrid ' + name, HAN, 'Uniaxial',
             'TerraGrid Uniaxial', TG_D, 'geogrids/hanes/terragrid-%s.pdf' % key,
             '3/10/2026', 'PET', tensile_md=md, tensile_cd=cd)])

# ------------------------------------------------------------ WINFAB Wingrid UX
WIN = 'WINFAB Industrial Fabrics'
WUX_D = 'Woven high-tenacity polyester (PET) geogrid with PVC coating. Uniaxial soil reinforcement.'
for n, md, cd, apm, apc in [
    (200, 30.6, 30.6, 19.0, 24.0), (300, 55.8, None, 20, 28),
    (500, 72.95, None, 21, 28), (600, 90.46, None, 20, 25.4),
    (800, 116.7, None, 21, 29), (900, 150.3, None, 20, 28),
    (1800, 244.4, None, 13, 25.4), (2000, 321.0, None, 13, 25.4),
    (3500, 437.8, None, 10, 25.4),
]:
    add('winfab_UX%d.pdf' % n, 'geogrids/winfab/wingrid-ux%d.pdf' % n, [
        grid('winfab-wingrid-ux%d' % n, 'Wingrid UX%d' % n, WIN, 'Uniaxial',
             'Wingrid Uniaxial', WUX_D, 'geogrids/winfab/wingrid-ux%d.pdf' % n,
             'April 2025', 'PET', tensile_md=md, tensile_cd=cd,
             aperture_md=apm, aperture_cd=apc)])

# ------------------------------------------------------------ ACE Geosynthetics
ACE = 'ACE Geosynthetics'
ACE_D = 'Woven high-tenacity polyester (PET) geogrid with a protective polymer coating. Uniaxial soil reinforcement.'
add('ace_gg.pdf', 'geogrids/ace/acegrid-gg.pdf', [
    grid('ace-acegrid-gg-%d' % n, 'ACEGrid GG%d' % n, ACE, 'Uniaxial',
         'ACEGrid GG', ACE_D, 'geogrids/ace/acegrid-gg.pdf', 'February 2025',
         'PET', tensile_md=ult)
    for n, ult in [
        (40, 42), (60, 65), (80, 84), (100, 106), (120, 121), (150, 157),
        (200, 206), (300, 300), (400, 400), (600, 600), (800, 800), (900, 900),
    ]
])

# ------------------------------------------------------------ Permathene
PER = 'Permathene'
PER_D = 'Extruded high-density polyethylene (HDPE) uniaxial geogrid. Soil reinforcement for retaining walls and slopes.'
add('permathene_uni.pdf', 'geogrids/permathene/permathene-uniaxial.pdf', [
    grid('permathene-permagrid-%d' % n, 'Permagrid Uniaxial %d' % n, PER,
         'Uniaxial', 'Permagrid Uniaxial', PER_D,
         'geogrids/permathene/permathene-uniaxial.pdf', 'Sept 1, 2012', 'HDPE',
         tensile_md=ult, tensile_2_md=t2, tensile_5_md=t5,
         junction_efficiency=93)
    for n, ult, t2, t5 in [(80, 80, 23, 44), (120, 120, 35, 65)]
])

# ------------------------------------------------------------ BOSTD E'GRID
BOS = 'BOSTD Geosynthetics'
EG_D = "Extruded high-density polyethylene (HDPE) uniaxial geogrid. Soil reinforcement for walls, abutments and embankments."
add('bostd_egrid_uni.pdf', 'geogrids/bostd/egrid-premium-uni-axial.pdf', [
    grid('bostd-egrid-%dr' % n, "E'GRID %dR" % n, BOS, 'Uniaxial',
         "E'GRID Premium Uni-Axial", EG_D,
         'geogrids/bostd/egrid-premium-uni-axial.pdf', '2025', 'HDPE',
         tensile_md=ult, tensile_2_md=t2, tensile_5_md=t5)
    for n, ult, t2, t5 in [
        (50, 50, 12.0, 23.0), (60, 60, 14.5, 28.0), (70, 70, 17.0, 33.0),
        (95, 95, 25.5, 49.0), (125, 125, 34.0, 66.5), (145, 145, 41.0, 81.0),
        (170, 170, 52.5, 103.0), (180, 180, 53.0, 104.0),
    ]
])

# ------------------------------------------------------------ GeoPool UX
GEO = 'GeoPool'
GEO_D = 'Extruded high-density polyethylene (HDPE) uniaxial geogrid. Soil reinforcement for retaining walls and reinforced earth.'
for n, ult, five in [(1150, 60, 28), (1450, 80, 40), (1550, 120, 65),
                     (1650, 160, 93)]:
    add('geopool_ux%d.pdf' % n, 'geogrids/geopool/ux%d.pdf' % n, [
        grid('geopool-ux%d' % n, 'UX%d' % n, GEO, 'Uniaxial', 'GeoPool UX',
             GEO_D, 'geogrids/geopool/ux%d.pdf' % n, 'Technical sheet', 'HDPE',
             tensile_md=ult, tensile_5_md=five, junction_efficiency=93)])

ROWS.extend(add_layfield)

SOURCE_SUFFIX = (
    'Additional uniaxial geogrid datasheets from Tensar (legacy UX, 2012), '
    'Maccaferri (MacGrid WG series 2015 and ParaLink 200), Layfield PET '
    'Uniaxial Geogrid (3XT-24XT), Carthage Mills SF series, Tenax TT, Strata '
    'StrataGrid SGU and legacy SG, US Fabrics SGU120, Terrafix TGU, Titan '
    'Pyramid Grid, Hanes TerraGrid uniaxial, WINFAB Wingrid UX, ACE '
    'Geosynthetics ACEGrid GG, Permathene Permagrid, BOSTD E\u2019GRID and '
    'GeoPool UX.'
)


def main():
    src_root = Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/uniaxial').resolve()
    path = ROOT / 'data' / 'grids.json'
    data = json.loads(path.read_text())
    existing = {p['id'] for p in data['products']}
    ids = [p['id'] for p in ROWS]
    if len(ids) != len(set(ids)):
        raise SystemExit('Duplicate new IDs')
    dup = sorted(set(ids) & existing)
    if dup:
        raise SystemExit('IDs already in dataset: %s' % ', '.join(dup))

    done = set()
    for src_name, dst_rel in COPIES:
        if dst_rel in done:
            continue
        src = src_root / src_name
        if not src.is_file():
            raise SystemExit('Missing source PDF: ' + str(src))
        dst = ROOT / 'datasheets' / dst_rel
        before, after, used = compress_pdf(src, dst)
        print('pdf %-52s %8d -> %8d%s' % (dst_rel, before, after,
              '' if used else ' (copied)'))
        done.add(dst_rel)

    data['products'].extend(ROWS)
    src = data.get('source', '').rstrip()
    if SOURCE_SUFFIX not in src:
        sep = ' ' if src.endswith('.') else '. '
        data['source'] = src + sep + SOURCE_SUFFIX
    data['updated'] = '2026-12-20'
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    print('grids.json: %d products (+%d)' % (len(data['products']), len(ROWS)))
    print('Uniaxial products: %d' % sum(1 for p in data['products']
                                         if p.get('type') == 'Uniaxial'))


if __name__ == '__main__':
    main()
