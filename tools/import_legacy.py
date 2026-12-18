#!/usr/bin/env python3
"""Import legacy geotextile datasheets from a local research folder.

Usage:
  python3 tools/import_legacy.py /tmp/legacy

Source PDFs are copied to datasheets/legacy/<maker>/ and rows are rebuilt for
the legacy makers in data/woven.json and data/nonwoven.json. Values come from
the linked PDFs. Imperial values are converted to metric.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from compress_pdfs import compress_pdf

ROOT = Path(__file__).resolve().parent.parent

AMOCO = 'Amoco Fabrics and Fibers Company'
HOECHST = 'Hoechst Celanese'
PHILLIPS = 'Phillips Fibers'
FIBERWEB = 'Fiberweb Geosynthetics'
NICOLON = 'Ten Cate Nicolon'
DUPONT = 'DuPont'
BELTON = 'Belton Industries'
LEGACY_MAKERS = {AMOCO, HOECHST, PHILLIPS, FIBERWEB, NICOLON, DUPONT, BELTON}


def oz_to_gsm(v):
    return round(v * 33.9057)


def mil_to_mm(v):
    return round(v * 0.0254, 3)


def lb_to_n(v):
    return round(v * 4.4482216)


def gpm_to_lpm(v):
    return round(v * 40.7458)


def lbft_to_knm(v):
    return round(v / 68.5218, 1)


def nonwoven(pid, name, maker, series, polymer, description, pdf, date,
             nw_type='Civil', mass=None, thickness=None, grab=None,
             elong=None, wide_md=None, wide_cd=None, cbr=None, tear=None,
             aos=None, flow=None, perm=None, uv=None, uv_hours=None):
    specs = {
        'mass': mass,
        'thickness': thickness,
        'grab_tensile_md': grab,
        'grab_tensile_cd': None,
        'grab_elongation': elong,
        'cbr_puncture': cbr,
        'trapezoid_tear': tear,
        'aos': aos,
        'water_flow': flow,
        'permittivity': perm,
        'uv_percent': uv,
        'uv_hours': uv_hours if uv is not None else None,
    }
    if wide_md is not None or wide_cd is not None:
        specs['wide_width_md'] = wide_md
        specs['wide_width_cd'] = wide_cd
    return {
        'id': pid,
        'name': name,
        'manufacturer': maker,
        'category': 'nonwoven',
        'series': series,
        'polymer': polymer,
        'description': description,
        'specs': specs,
        'viewer_url': pdf if pdf.startswith('datasheets/') else 'datasheets/' + pdf,
        'source_date': date,
        'type': nw_type,
    }


def woven(pid, name, maker, series, description, pdf, date, grab_md=None,
          grab_cd=None, elong=None, wide_md=None, wide_cd=None,
          wide2_md=None, wide2_cd=None, wide5_md=None, wide5_cd=None,
          cbr=None, tear=None, tear_md=None, tear_cd=None, aos=None,
          flow=None, perm=None, uv=None, uv_hours=500, mass=None,
          thickness=None, polymer='Polypropylene'):
    specs = {
        'mass': mass,
        'thickness': thickness,
        'grab_tensile_md': grab_md,
        'grab_tensile_cd': grab_cd,
        'grab_elongation': elong,
        'wide_width_md': wide_md,
        'wide_width_cd': wide_cd,
        'cbr_puncture': cbr,
        'aos': aos,
        'water_flow': flow,
        'permittivity': perm,
        'uv_percent': uv,
        'uv_hours': uv_hours if uv is not None else None,
    }
    if wide2_md is not None or wide2_cd is not None:
        specs['wide_width_2pct_md'] = wide2_md
        specs['wide_width_2pct_cd'] = wide2_cd
    if wide5_md is not None or wide5_cd is not None:
        specs['wide_width_5pct_md'] = wide5_md
        specs['wide_width_5pct_cd'] = wide5_cd
    if tear_md is not None or tear_cd is not None:
        specs['trapezoid_tear_md'] = tear_md
        specs['trapezoid_tear_cd'] = tear_cd
    else:
        specs['trapezoid_tear'] = tear
    return {
        'id': pid,
        'name': name,
        'manufacturer': maker,
        'category': 'woven',
        'series': series,
        'polymer': polymer,
        'description': description,
        'specs': specs,
        'viewer_url': pdf if pdf.startswith('datasheets/') else 'datasheets/' + pdf,
        'source_date': date,
    }


# Amoco Fabrics and Fibers Company, ProPex non-woven (01/01/04)
AMOCO_NW_PDF = 'datasheets/legacy/amoco/propex-nonwoven-2004.pdf'
AMOCO_NW_DATE = '01/01/04'
AMOCO_NW_NOTE = 'Needlepunched non-woven polypropylene. Separation, filtration, drainage and erosion control.'
_amoco_nw_data = [
    # name, mass oz/yd2, grab lb, cbr lb, tear lb, aos sieve, perm, flow gpm/ft2, type
    ('4535', None, 80, 45, 35, 70, 2.2, 160, 'Civil'),
    ('4545', None, 90, 55, 40, 70, 2.1, 155, 'Civil'),
    ('4546', None, 100, 65, 45, 70, 2.0, 145, 'Civil'),
    ('4547', None, 120, 70, 50, 70, 1.8, 130, 'Civil'),
    ('4550', None, 135, 80, 56, 70, 1.7, 120, 'Civil'),
    ('4551', None, 160, 90, 65, 70, 1.5, 110, 'Civil'),
    ('4552', None, 180, 105, 75, 70, 1.5, 110, 'Civil'),
    ('4553', None, 203, 120, 80, 100, 1.5, 110, 'Civil'),
    ('4506', 6, 160, 90, 65, 70, 1.5, 110, 'Civil'),
    ('4508', 8, 203, 120, 80, 100, 1.5, 110, 'Environmental'),
    ('4510', 10, 250, 155, 100, 100, 1.2, 85, 'Environmental'),
    ('4512', 12, 300, 190, 115, 100, 0.9, 65, 'Environmental'),
    ('4516', 16, 390, 240, 150, 100, 0.7, 50, 'Environmental'),
]
_AOS_SIEVE_MM = {30: 0.600, 40: 0.425, 70: 0.212, 100: 0.150}
AMOCO_NW = [
    nonwoven(
        'amoco-' + name, 'ProPex ' + name, AMOCO, 'ProPex nonwoven', 'Polypropylene',
        AMOCO_NW_NOTE if nw_type == 'Civil' else
        'Needlepunched non-woven polypropylene. Separation, filtration, drainage and environmental protection.',
        AMOCO_NW_PDF, AMOCO_NW_DATE, nw_type,
        mass=oz_to_gsm(mass) if mass is not None else None,
        grab=lb_to_n(grab), elong=50, cbr=lb_to_n(cbr), tear=lb_to_n(tear),
        aos=_AOS_SIEVE_MM[sieve], flow=gpm_to_lpm(flow), perm=perm,
        uv=70, uv_hours=500,
    )
    for name, mass, grab, cbr, tear, sieve, perm, flow, nw_type in _amoco_nw_data
]

# Amoco Fabrics and Fibers Company, ProPex woven (01/01/04)
AMOCO_W_PDF = 'datasheets/legacy/amoco/propex-woven-2004.pdf'
AMOCO_W_DATE = '01/01/04'
W_DESC = 'Woven polypropylene. Separation, stabilization and reinforcement.'
_amoco_w_data = [
    # name, grab lb (val or (md,cd)), elong, wide lb/ft, cbr lb, tear lb (val or pair), uv, aos sieve, perm, flow gpm/ft2
    ('1198', (300, 200), 15, None, 120, 65, 90, 40, 0.50, 35),
    ('1199', (370, 250), 16, None, 120, (100, 60), 90, 70, 0.28, 18),
    ('2000', 140, 15, None, 65, 55, 70, 30, 0.05, 4),
    ('2002', 200, 15, None, 95, 75, 70, 40, 0.05, 4),
    ('2004', 250, 15, None, 110, 90, 70, 40, 0.05, 4),
    ('2006', 315, 15, 2100, 145, 120, 70, 40, 0.05, 4),
    ('2016', 315, None, 2400, 140, 125, 80, 40, 0.70, 50),
    ('2019', (350, 250), None, None, 140, 100, 90, 70, 0.28, 18),
    ('2044', (600, 500), 15, 4800, 180, 250, 80, 30, 0.15, 10),
]


def amoco_woven_row(name, grab, elong, wide, cbr, tear, uv, sieve, perm, flow):
    grab_md, grab_cd = grab if isinstance(grab, tuple) else (grab, None)
    tear_md, tear_cd = tear if isinstance(tear, tuple) else (None, None)
    return woven(
        'amoco-' + name, 'ProPex ' + name, AMOCO, 'ProPex woven', W_DESC,
        AMOCO_W_PDF, AMOCO_W_DATE,
        grab_md=lb_to_n(grab_md), grab_cd=lb_to_n(grab_cd) if grab_cd else None,
        elong=elong, wide_md=lbft_to_knm(wide) if wide else None,
        cbr=lb_to_n(cbr), tear=lb_to_n(tear) if tear_md is None else None,
        tear_md=lb_to_n(tear_md) if tear_md is not None else None,
        tear_cd=lb_to_n(tear_cd) if tear_cd is not None else None,
        aos=_AOS_SIEVE_MM[sieve], flow=gpm_to_lpm(flow), perm=perm,
        uv=uv, uv_hours=500,
    )


AMOCO_W = [amoco_woven_row(*row) for row in _amoco_w_data]

AMOCO_2130 = woven(
    'amoco-2130', 'ProPex 2130', AMOCO, 'ProPex 2130',
    'Woven polypropylene silt-fence fabric. Sediment control.',
    'datasheets/legacy/amoco/propex-2130-2004.pdf', '01/02/04',
    grab_md=551, grab_cd=551, elong=15, cbr=289, tear=289,
    aos=0.600, flow=405, perm=0.05, uv=80, uv_hours=None,
)

# Hoechst Celanese, Trevira Spunbond Type 11 (Rev. 8/88, MARV values)
TREVIRA_PDF = 'datasheets/legacy/hoechst-celanese/trevira-spunbond-1988.pdf'
TREVIRA_DATE = 'Rev. 8/88'
TREVIRA_DESC = 'Needlepunched spunbond polyester non-woven. Separation, filtration, drainage and reinforcement.'
_trevira_data = [
    # grade, weight oz/yd2, thickness mil, grab lb, elong %, flow gpm/ft2, perm, aos mm
    ('1112', 3.4, 50, 80, 60, 170, 2.31, 0.210),
    ('1114', 4.0, 55, 100, 60, 170, 2.31, 0.210),
    ('1120', 5.7, 80, 155, 65, 140, 1.90, 0.210),
    ('1125', 7.1, 100, 200, 60, 100, 1.36, 0.210),
    ('1135', 10.0, 135, 290, 65, 80, 1.09, 0.210),
    ('1145', 13.0, 160, 375, 65, 60, 0.82, 0.149),
    ('1155', 16.0, 200, 500, 65, 40, 0.54, 0.149),
]
TREVIRA = [
    nonwoven(
        'hoechst-trevira-' + grade, 'Trevira ' + grade, HOECHST,
        'Trevira Spunbond Type 11', 'Polyester', TREVIRA_DESC,
        TREVIRA_PDF, TREVIRA_DATE, 'Civil',
        mass=oz_to_gsm(weight), thickness=mil_to_mm(thickness),
        grab=lb_to_n(grab), elong=elong, aos=aos,
        flow=gpm_to_lpm(flow), perm=perm,
    )
    for grade, weight, thickness, grab, elong, flow, perm, aos in _trevira_data
]

# Phillips Fibers, Supac products from the 1984 TTI report (Tables 2.1 and 2.2)
PHILLIPS_PDF = 'datasheets/legacy/phillips/supac-1984-excerpt.pdf'
PHILLIPS_DATE = '1984 (TTI Report 414-1F)'
SUPAC_NW_DESC = 'Non-woven polypropylene. Multi-purpose separation and stabilization.'
SUPAC_W_DESC = 'Woven polypropylene. Stabilization.'
PHILLIPS_NW = [
    nonwoven(
        'phillips-supac-4np', 'Supac 4 NP', PHILLIPS, 'Supac nonwoven',
        'Polypropylene', SUPAC_NW_DESC, PHILLIPS_PDF, PHILLIPS_DATE, 'Civil',
        mass=oz_to_gsm(4.1), thickness=mil_to_mm(40), grab=lb_to_n(115),
        elong=65, tear=lb_to_n(48),
    ),
    nonwoven(
        'phillips-supac-4-5np', 'Supac 4-1/2 NP', PHILLIPS, 'Supac nonwoven',
        'Polypropylene', SUPAC_NW_DESC, PHILLIPS_PDF, PHILLIPS_DATE, 'Civil',
        mass=oz_to_gsm(4.5),
    ),
    nonwoven(
        'phillips-supac-5np', 'Supac 5 NP', PHILLIPS, 'Supac nonwoven',
        'Polypropylene', SUPAC_NW_DESC, PHILLIPS_PDF, PHILLIPS_DATE, 'Civil',
        mass=oz_to_gsm(5.3), thickness=mil_to_mm(55), grab=lb_to_n(165),
        elong=70, tear=lb_to_n(63),
    ),
]
PHILLIPS_W = [
    woven(
        'phillips-supac-4ws', 'Supac 4WS', PHILLIPS, 'Supac woven',
        SUPAC_W_DESC, PHILLIPS_PDF, PHILLIPS_DATE,
        mass=oz_to_gsm(4.0),
    ),
    woven(
        'phillips-supac-5ws', 'Supac 5WS', PHILLIPS, 'Supac woven',
        SUPAC_W_DESC, PHILLIPS_PDF, PHILLIPS_DATE,
        grab_md=lb_to_n(295), elong=25, mass=oz_to_gsm(5.1),
    ),
    woven(
        'phillips-supac-6ws', 'Supac 6WS', PHILLIPS, 'Supac woven',
        SUPAC_W_DESC, PHILLIPS_PDF, PHILLIPS_DATE,
        grab_md=lb_to_n(320), elong=26, mass=oz_to_gsm(6.7),
    ),
]

# DuPont legacy T-series spunbond products from the 1984 TTI report (Table 2.1)
DUPONT_NW = [
    nonwoven(
        'dupont-t-063', 'T-063', DUPONT, 'Legacy T-series', 'Polypropylene',
        'Spunbonded polypropylene with an impervious EVA coating. Support under impervious layers.',
        PHILLIPS_PDF, PHILLIPS_DATE, 'Civil',
        mass=oz_to_gsm(7.5), thickness=mil_to_mm(15.5), grab=lb_to_n(180),
        elong=68, tear=lb_to_n(54),
    ),
    nonwoven(
        'dupont-3341', '3341', DUPONT, 'Legacy T-series', 'Polypropylene',
        'Spunbonded polypropylene. Drainage.', PHILLIPS_PDF, PHILLIPS_DATE,
        'Civil', mass=oz_to_gsm(3.4), thickness=mil_to_mm(13.0),
        grab=lb_to_n(125), elong=96, tear=lb_to_n(48),
    ),
    nonwoven(
        'dupont-3401', '3401', DUPONT, 'Legacy T-series', 'Polypropylene',
        'Spunbonded polypropylene. Multi-purpose separation.', PHILLIPS_PDF,
        PHILLIPS_DATE, 'Civil', mass=oz_to_gsm(4.0), thickness=mil_to_mm(15.0),
        grab=lb_to_n(135), elong=62, tear=lb_to_n(74),
    ),
    nonwoven(
        'dupont-3421', '3421', DUPONT, 'Legacy T-series', 'Polypropylene',
        'Spunbonded polypropylene. Multi-purpose separation.', PHILLIPS_PDF,
        PHILLIPS_DATE, 'Civil', mass=oz_to_gsm(4.2), thickness=mil_to_mm(15.5),
        grab=lb_to_n(142), elong=86, tear=lb_to_n(75),
    ),
    nonwoven(
        'dupont-3601', '3601', DUPONT, 'Legacy T-series', 'Polypropylene',
        'Spunbonded polypropylene. Road support.', PHILLIPS_PDF, PHILLIPS_DATE,
        'Civil', mass=oz_to_gsm(6.0), thickness=mil_to_mm(18.0),
        grab=lb_to_n(207), elong=63, tear=lb_to_n(103),
    ),
]

# Fiberweb Geosynthetics, Minipak (Issue 1, 14.11.12)
FIBERWEB_NW = [
    nonwoven(
        'fiberweb-minipak', 'Minipak', FIBERWEB, 'Minipak', 'Polypropylene',
        'Non-woven polypropylene. Separation and filtration.',
        'datasheets/legacy/fiberweb/minipak-2012.pdf', 'Issue 1, 14.11.12',
        'Civil', thickness=1.0, wide_md=7.5, cbr=1350,
        aos=0.090, flow=6300,
    ),
]

# Ten Cate Nicolon, Geolon HP-Series (2003, MARV values)
NICOLON_PDF = 'datasheets/legacy/ten-cate-nicolon/geolon-hp-2003.pdf'
NICOLON_DATE = 'LT.PDS.HP.0202'
_geolon_data = [
    # name, ultimate MD, CMD, 2% MD, 5% MD, AOS mm, permittivity
    ('HP370', 47.3, 39.4, 7.9, 19.8, 0.600, 0.52),
    ('HP470', 52.5, 52.5, 13.1, 26.3, 0.850, 0.20),
    ('HP565', 61.3, 70.0, 7.9, 22.8, 0.425, 0.001),
    ('HP570', 70.0, 70.0, 14.0, 35.0, 0.600, 0.40),
    ('HP665', 70.0, 96.3, None, 17.5, 0.425, 0.26),
    ('HP670', 91.1, 70.0, None, 39.4, 0.850, 0.50),
    ('HP770', 105.1, 70.1, None, 43.8, 0.600, 0.23),
    ('HP1250', 157.6, 70.0, None, 70.0, 0.850, 0.20),
    ('HP1500', 192.6, 70.0, None, 140.1, 0.600, 0.20),
]
NICOLON_W = [
    woven(
        'nicolon-geolon-' + name.lower(), 'Geolon ' + name, NICOLON,
        'Geolon HP-Series',
        'Woven high-tenacity polypropylene. Stabilization and soil reinforcement.',
        NICOLON_PDF, NICOLON_DATE, wide_md=umd, wide_cd=cmd,
        wide2_md=w2, wide5_md=w5, aos=aos, perm=perm,
    )
    for name, umd, cmd, w2, w5, aos, perm in _geolon_data
]

# Belton Industries, Beltech woven and Geocoir products
BELTON_W = [
    woven(
        'belton-beltech-4x2-5', 'Beltech 4 x 2.5', BELTON, 'Beltech woven',
        'Sand-colored woven polypropylene slit-film tape. Separation, stabilization and reinforcement.',
        'datasheets/legacy/belton/beltech-4x2.5-2014.pdf', 'July 2014', wide_md=67, wide_cd=59,
        tear_md=1179, tear_cd=1513, cbr=7600, aos=0.300, flow=367,
        perm=0.130, uv=70, uv_hours=1200,
    ),
    woven(
        'belton-beltech-4x4', 'Beltech 4 x 4', BELTON, 'Beltech woven',
        'Woven polypropylene slit-film tape. Separation, stabilization and reinforcement.',
        'datasheets/legacy/belton/beltech-4x4-2014.pdf', 'June 2014', wide_md=70, wide_cd=70,
        tear_md=1157, tear_cd=912, cbr=10000, aos=0.355, flow=672,
        perm=0.22, uv=70, uv_hours=1200,
    ),
    woven(
        'belton-beltech-2x2-hf', 'Beltech 2 x 2 HF', BELTON, 'Beltech woven',
        'High-strength woven polypropylene geotextile. Stabilization, separation and erosion control.',
        'datasheets/legacy/belton/beltech-2x2-hf-2017.pdf', 'October 2017',
        grab_md=1322, grab_cd=1099, wide_md=35, wide_cd=35,
        tear_md=574, tear_cd=503, cbr=5000, aos=0.71, flow=1426,
        perm=0.46, uv=70, uv_hours=1200,
    ),
    woven(
        'belton-beltech-4x4-hf', 'Beltech 4 x 4 HF', BELTON, 'Beltech woven',
        'High-strength tan woven polypropylene geotextile. Stabilization, reinforcement and erosion control.',
        'datasheets/legacy/belton/beltech-4x4-hf-2017.pdf', 'October 2017',
        wide_md=69, wide_cd=79, tear_md=1157, tear_cd=1291,
        cbr=11000, aos=0.85, flow=709, perm=0.23, uv=70, uv_hours=1200,
    ),
    woven(
        'belton-beltech-4x6', 'Beltech 4 x 6', BELTON, 'Beltech woven',
        'Sand-colored woven polypropylene geotextile. Filtration and dewatering.',
        'datasheets/legacy/belton/beltech-4x6-2159-2018.pdf', 'December 2018',
        wide_md=70, wide_cd=105, tear_md=1113, tear_cd=1335,
        cbr=12000, aos=0.425, flow=966, perm=0.33, uv=70, uv_hours=1400,
    ),
    woven(
        'belton-beltech-180', 'Beltech 180', BELTON, 'Beltech woven',
        'Woven polypropylene geotextile. Separation and stabilization.',
        'datasheets/legacy/belton/beltech-180-2013.pdf', 'July 2013',
        grab_md=801, grab_cd=801, tear_md=334, tear_cd=334,
        aos=0.6, flow=163, perm=0.05, uv=80, uv_hours=500,
    ),
    woven(
        'belton-beltech-250', 'Beltech 250', BELTON, 'Beltech woven',
        'Woven polypropylene geotextile. Separation and stabilization.',
        'datasheets/legacy/belton/beltech-250-2014.pdf', 'June 2014',
        grab_md=1113, grab_cd=1113, tear_md=401, tear_cd=401,
        cbr=4450, aos=0.6, flow=163, perm=0.05, uv=80, uv_hours=500,
    ),
    woven(
        'belton-style-779', 'Style 779', BELTON, 'Beltech woven',
        'Woven polypropylene filtration fabric.',
        'datasheets/legacy/belton/style-779-2011.pdf', 'December 2011',
        mass=115, grab_md=890, grab_cd=623, aos=0.355,
    ),
    woven(
        'belton-style-876', 'Style 876', BELTON, 'Beltech woven',
        'High-UV woven polypropylene geotextile. Separation, reinforcement and containment.',
        'datasheets/legacy/belton/style-876-2014.pdf', 'June 2014',
        mass=200, grab_md=1202, grab_cd=1268, tear_md=490, tear_cd=467,
        cbr=4450, aos=0.355, flow=163, perm=0.04, uv=70, uv_hours=3500,
    ),
    woven(
        'belton-beltech-884', 'Beltech 884', BELTON, 'Beltech woven',
        'Woven polypropylene fabric for alternative daily landfill cover and stabilization.',
        'datasheets/legacy/belton/style-884-2016.pdf', 'August 2016',
        grab_md=2492, grab_cd=2492, wide_md=55, wide_cd=61,
        tear_md=912, tear_cd=1024, cbr=7743, thickness=0.79,
        aos=0.425, perm=0.15, uv=70, uv_hours=1200,
    ),
    woven(
        'belton-beltech-940', 'Beltech 940', BELTON, 'Beltech woven',
        'Woven polypropylene silt fence for sediment control.',
        'datasheets/legacy/belton/beltech-940-2014.pdf', 'June 2014',
        grab_md=556, grab_cd=449, tear_md=245, tear_cd=245,
        aos=0.6, flow=163, perm=0.05, uv=80, uv_hours=500,
    ),
    woven(
        'belton-beltech-941', 'Beltech 941', BELTON, 'Beltech woven',
        'Woven polypropylene silt fence for sediment control.',
        'datasheets/legacy/belton/beltech-941-2011.pdf', 'December 2011',
        grab_md=556, grab_cd=449, tear_md=245, tear_cd=245,
        aos=0.85, flow=163, perm=0.05, uv=80, uv_hours=500,
    ),
    woven(
        'belton-style-1104', 'Style 1104', BELTON, 'Beltech woven',
        'Woven polypropylene fabric for alternative daily landfill cover.',
        'datasheets/legacy/belton/style-1104-2012.pdf', 'April 2012',
        mass=254, grab_md=2114, grab_cd=2136, tear_md=712, tear_cd=579,
        uv=70, uv_hours=1200,
    ),
    woven(
        'belton-style-1696', 'Style 1696', BELTON, 'Beltech woven',
        'High-visibility orange woven polypropylene demarcation fabric. Warning barrier.',
        'datasheets/legacy/belton/style-1696-2019.pdf', 'October 2019',
        grab_md=779, grab_cd=401, wide_md=18, wide_cd=11,
        cbr=1780, aos=0.50, flow=1015, uv=70, uv_hours=200,
    ),
    woven(
        'belton-beltech-1935', 'Beltech 1935', BELTON, 'Beltech woven',
        'Woven polypropylene silt fence for sediment control.',
        'datasheets/legacy/belton/beltech-1935-2014.pdf', 'June 2014',
        grab_md=623, grab_cd=579, tear_md=312, tear_cd=312,
        cbr=2737, aos=0.6, flow=407, perm=0.12, uv=70, uv_hours=500,
    ),
    woven(
        'belton-style-3884', 'Style 3884', BELTON, 'Beltech woven',
        'Woven polypropylene fabric for alternative daily landfill cover and stabilization.',
        'datasheets/legacy/belton/style-3884-2016.pdf', 'August 2016',
        grab_md=2425, grab_cd=1958, wide_md=54, wide_cd=53,
        tear_md=957, tear_cd=935, cbr=7254, aos=0.425, perm=0.14,
        uv=70, uv_hours=1200,
    ),
    # ASTM D-6818 tensile strength is not wide-width tensile (ASTM D-4595), so leave wide-width blank.
    woven(
        'belton-geocoir-900', 'Geocoir 900', BELTON, 'Geocoir',
        'Woven coir fabric for erosion control and ground cover.',
        'datasheets/legacy/belton/geocoir-900-2011.pdf', 'November 2011',
        mass=785, thickness=11.3, polymer='Coir',
    ),
]

PDF_SOURCES = [
    ('belton/Beltech-4x2.5.pdf',
     'datasheets/legacy/belton/beltech-4x2.5-2014.pdf'),
    ('belton/Beltech-4x4.pdf',
     'datasheets/legacy/belton/beltech-4x4-2014.pdf'),
    ('belton/Beltech-2x2.pdf',
     'datasheets/legacy/belton/beltech-2x2-hf-2017.pdf'),
    ('belton/Beltech-4x4-HF.pdf',
     'datasheets/legacy/belton/beltech-4x4-hf-2017.pdf'),
    ('belton/2159.pdf',
     'datasheets/legacy/belton/beltech-4x6-2159-2018.pdf'),
    ('belton/884-for-ADC.pdf',
     'datasheets/legacy/belton/style-884-2016.pdf'),
    ('belton/1104.pdf',
     'datasheets/legacy/belton/style-1104-2012.pdf'),
    ('belton/900.pdf',
     'datasheets/legacy/belton/geocoir-900-2011.pdf'),
    ('belton/Beltech-180.pdf',
     'datasheets/legacy/belton/beltech-180-2013.pdf'),
    ('belton/Beltech-250.pdf',
     'datasheets/legacy/belton/beltech-250-2014.pdf'),
    ('belton/779.pdf',
     'datasheets/legacy/belton/style-779-2011.pdf'),
    ('belton/876.pdf',
     'datasheets/legacy/belton/style-876-2014.pdf'),
    ('belton/940.pdf',
     'datasheets/legacy/belton/beltech-940-2014.pdf'),
    ('belton/941.pdf',
     'datasheets/legacy/belton/beltech-941-2011.pdf'),
    ('belton/1696.pdf',
     'datasheets/legacy/belton/style-1696-2019.pdf'),
    ('belton/1935.pdf',
     'datasheets/legacy/belton/beltech-1935-2014.pdf'),
    ('belton/3884-for-ADC.pdf',
     'datasheets/legacy/belton/style-3884-2016.pdf'),
    ('amoco/amoco_nonwoven_brochure_2004.pdf',
     'datasheets/legacy/amoco/propex-nonwoven-2004.pdf'),
    ('amoco/amoco_woven_brochure_2004.pdf',
     'datasheets/legacy/amoco/propex-woven-2004.pdf'),
    ('amoco/amoco_2130_2004.pdf',
     'datasheets/legacy/amoco/propex-2130-2004.pdf'),
    ('europe/trevira-spunbond-1988.pdf',
     'datasheets/legacy/hoechst-celanese/trevira-spunbond-1988.pdf'),
    ('other/fiberweb-minipak-2012.pdf',
     'datasheets/legacy/fiberweb/minipak-2012.pdf'),
    ('other/nicolon-geolon-hp-2003.pdf',
     'datasheets/legacy/ten-cate-nicolon/geolon-hp-2003.pdf'),
]


def make_phillips_excerpt(src, dst):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        subprocess.run(['pdfseparate', '-f', '1', '-l', '2', str(src),
                        str(tmp / 'p-%02d.pdf')], check=True)
        subprocess.run(['pdfseparate', '-f', '21', '-l', '22', str(src),
                        str(tmp / 'p-%02d.pdf')], check=True)
        merged = tmp / 'excerpt.pdf'
        subprocess.run(['pdfunite', str(tmp / 'p-01.pdf'), str(tmp / 'p-02.pdf'),
                        str(tmp / 'p-21.pdf'), str(tmp / 'p-22.pdf'),
                        str(merged)], check=True)
        dst.parent.mkdir(parents=True, exist_ok=True)
        compress_pdf(merged, dst)


def copy_assets(src_root):
    for rel_src, rel_dst in PDF_SOURCES:
        src = src_root / rel_src
        if not src.is_file():
            raise SystemExit('Missing source PDF: ' + str(src))
        print('pdf', rel_dst, compress_pdf(src, ROOT / rel_dst))
    excerpt_src = src_root / 'phillips/geofabrics_pavements_84957.pdf'
    if not excerpt_src.is_file():
        raise SystemExit('Missing source PDF: ' + str(excerpt_src))
    excerpt_dst = ROOT / 'datasheets/legacy/phillips/supac-1984-excerpt.pdf'
    make_phillips_excerpt(excerpt_src, excerpt_dst)
    print('pdf', excerpt_dst.relative_to(ROOT), excerpt_dst.stat().st_size)


def merge(path, new_rows, source_suffix):
    data = json.loads(path.read_text())
    kept = [p for p in data['products'] if p.get('manufacturer') not in LEGACY_MAKERS]
    data['products'] = kept + new_rows
    src = data.get('source', '').rstrip()
    if source_suffix not in src:
        if not src.endswith('.'):
            src += '.'
        src += ' ' + source_suffix
    data['source'] = src
    data['updated'] = '2026-12-18'
    ids = [p['id'] for p in data['products']]
    if len(ids) != len(set(ids)):
        raise SystemExit('Duplicate IDs in ' + str(path))
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    print(path.name, len(kept), '+', len(new_rows), '=', len(data['products']))


def main():
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python3 tools/import_legacy.py /tmp/legacy')
    src_root = Path(sys.argv[1]).expanduser().resolve()
    copy_assets(src_root)
    merge(ROOT / 'data/woven.json', AMOCO_W + [AMOCO_2130] + PHILLIPS_W + NICOLON_W + BELTON_W,
          'Legacy datasheets from Amoco Fabrics and Fibers Company, Belton Industries, Phillips Fibers and Ten Cate Nicolon.')
    merge(ROOT / 'data/nonwoven.json',
          AMOCO_NW + TREVIRA + PHILLIPS_NW + DUPONT_NW + FIBERWEB_NW,
          'Legacy datasheets from Amoco Fabrics and Fibers Company, Hoechst Celanese, Phillips Fibers, DuPont and Fiberweb Geosynthetics.')


if __name__ == '__main__':
    main()
