#!/usr/bin/env python3
"""Import Carthage, Terrafix and Mirafi datasheets from a local PDF library.

Usage:
  python3 tools/import_carthage_terrafix_mirafi.py /path/to/geotextile-repo

Source folders:
  pdfs/carthage/*.pdf  pdfs/terrafix/*.pdf  pdfs/solmax/*.pdf (Mirafi sheets)
  carthage.svg, terrafix.svg

PDFs are copied to datasheets/<maker>/ and compressed a little with
tools/compress_pdfs.py. The new rows replace any earlier rows for these three
makers in data/woven.json and data/nonwoven.json. Metric values come from the
named PDFs. Non-woven type is Environmental when the sheet lists both mass and
thickness, Civil when it does not.
"""
import json
import re
import shutil
import sys
from pathlib import Path

from compress_pdfs import compress_pdf

ROOT = Path(__file__).resolve().parent.parent
CARTHAGE = 'Carthage Mills'
TERRAFIX = 'Terrafix Geosynthetics Inc.'
MIRAFI = 'Mirafi'
PP = 'Polypropylene'


def nonwoven(pid, name, maker, series, description, pdf, date, nw_type,
             mass=None, thickness=None, grab=None, grab_cd=None, elong=None,
             cbr=None, tear=None, aos=None, flow=None, perm=None, uv=70, polymer=PP):
    return {
        'id': pid,
        'name': name,
        'manufacturer': maker,
        'category': 'nonwoven',
        'series': series,
        'polymer': polymer,
        'description': description,
        'specs': {
            'mass': mass,
            'thickness': thickness,
            'grab_tensile_md': grab,
            'grab_tensile_cd': grab_cd,
            'grab_elongation': elong,
            'cbr_puncture': cbr,
            'trapezoid_tear': tear,
            'aos': aos,
            'water_flow': flow,
            'permittivity': perm,
            'uv_percent': uv,
            'uv_hours': 500 if uv is not None else None,
        },
        'viewer_url': 'datasheets/' + pdf,
        'source_date': date,
        'type': nw_type,
    }


def woven(pid, name, maker, series, description, pdf, date, grab_md=None, grab_cd=None,
          wide_md=None, wide_cd=None, cbr=None, tear=None, tear_md=None, tear_cd=None,
          aos=None, flow=None, perm=None, uv=70, polymer=PP):
    specs = {
        'mass': None,
        'thickness': None,
        'grab_tensile_md': grab_md,
        'grab_tensile_cd': grab_cd,
        'grab_elongation': None,
        'wide_width_md': wide_md,
        'wide_width_cd': wide_cd,
        'cbr_puncture': cbr,
        'aos': aos,
        'water_flow': flow,
        'permittivity': perm,
        'uv_percent': uv,
        'uv_hours': 500 if uv is not None else None,
    }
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
        'viewer_url': 'datasheets/' + pdf,
        'source_date': date,
    }


# ---------------------------------------------------------------- Terrafix --

TX_R = 'Needle-punched non-woven polypropylene. Filtration and drainage.'
TX_E = 'Needle-punched non-woven polypropylene. Cushion and protection.'
TX_W = 'Woven polypropylene. Reinforcement and separation.'

TERRAFIX_NW = [
    nonwoven('terrafix-200r', '200R', TERRAFIX, 'Terrafix R-Series nonwoven', TX_R,
             'terrafix/terrafix-200r.pdf', 'Rev. April 2018', 'Civil',
             grab=401, elong=50, cbr=1180, tear=170, aos=0.300, flow=6095, perm=2.00),
    nonwoven('terrafix-270r', '270R', TERRAFIX, 'Terrafix R-Series nonwoven', TX_R,
             'terrafix/terrafix-270r.pdf', 'Rev. April 2018', 'Civil',
             grab=445, elong=50, cbr=1320, tear=200, aos=0.300, flow=6095, perm=2.00),
    nonwoven('terrafix-360r', '360R', TERRAFIX, 'Terrafix R-Series nonwoven', TX_R,
             'terrafix/terrafix-360r.pdf', 'Rev. January 2021', 'Civil',
             grab=712, elong=50, cbr=1820, tear=267, aos=0.212, flow=4480, perm=1.5),
    nonwoven('terrafix-420r', '420R', TERRAFIX, 'Terrafix R-Series nonwoven', TX_R,
             'terrafix/terrafix-420r.pdf', 'Rev. June 2023', 'Civil',
             mass=212, grab=911, elong=50, cbr=2380, tear=356, aos=0.212, flow=4000, perm=1.4),
    nonwoven('terrafix-800r', '800R', TERRAFIX, 'Terrafix R-Series nonwoven', TX_R,
             'terrafix/terrafix-800r.pdf', 'Rev. June 2023', 'Civil',
             mass=312, grab=1330, elong=50, cbr=3780, tear=511, aos=0.150, flow=3055, perm=1.0),
    nonwoven('terrafix-1200r', '1200R', TERRAFIX, 'Terrafix R-Series nonwoven', TX_R,
             'terrafix/terrafix-1200r.pdf', 'Rev. April 2018', 'Civil',
             grab=1690, elong=50, cbr=4820, tear=644, aos=0.150, flow=2035, perm=0.7),
    nonwoven('terrafix-800e', '800E', TERRAFIX, 'Terrafix E-Series nonwoven', TX_E,
             'terrafix/terrafix-800e.pdf', 'Rev. December 2023', 'Environmental',
             mass=340, thickness=2.7, grab=1200, elong=50, cbr=3220, tear=470,
             aos=0.150, flow=3463, perm=1.2),
    nonwoven('terrafix-1600e', '1600E', TERRAFIX, 'Terrafix E-Series nonwoven', TX_E,
             'terrafix/terrafix-1600e.pdf', 'Rev. December 2023', 'Environmental',
             mass=545, thickness=4.1, grab=1891, elong=50, cbr=5340, tear=690,
             aos=0.150, flow=2037, perm=0.7),
    nonwoven('terrafix-b609', 'B609', TERRAFIX, 'Terrafix B-Series nonwoven',
             'Multi-layer needle-punched non-woven polypropylene with a quartz sand fill. Filtration and scour protection.',
             'terrafix/terrafix-b609.pdf', 'Rev. 0, June 2009', 'Environmental',
             mass=5650, thickness=8.0, aos=0.10, flow=2250, uv=None),
]

TERRAFIX_W = [
    woven('terrafix-200w', '200W', TERRAFIX, 'Terrafix W-Series woven', TX_W,
          'terrafix/terrafix-200w.pdf', 'Rev. February 2019',
          grab_md=1100, cbr=3800, tear=400, aos=0.300, flow=600, perm=0.200),
    woven('terrafix-400w', '400W', TERRAFIX, 'Terrafix W-Series woven', TX_W,
          'terrafix/terrafix-400w.pdf', 'Rev. June 2024',
          grab_md=1417, cbr=4450, tear=533, aos=0.425, flow=163, perm=0.05),
    woven('terrafix-2415', '2415', TERRAFIX, 'Terrafix W-Series woven', TX_W,
          'terrafix/terrafix-2415.pdf', 'Rev. February 2019',
          grab_md=900, cbr=3300, tear=445, aos=0.400, flow=760, perm=0.250),
]

# ------------------------------------------------------------------ Mirafi --

MF_NW = 'Needle-punched non-woven polypropylene. Separation, filtration and drainage.'
MF_S = 'Needle-punched non-woven polypropylene for protection and cushioning. Landfill and pond capping, drainage and filtration.'
MF_HP = 'High-strength woven monofilament polypropylene. Reinforcement and stabilization.'
MF_RS = 'High-modulus woven polypropylene. Reinforcement and stabilization.'
MF_X = 'Woven polypropylene. Separation and stabilization.'

MIRAFI_NW = [
    nonwoven('mirafi-140n', '140N', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-140n.pdf', 'Rev. ETQR98', 'Civil',
             mass=136, grab=534, grab_cd=534, elong=50, cbr=1380, tear=223,
             aos=0.212, flow=5500, perm=1.7),
    nonwoven('mirafi-140nc', '140NC', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-140nc.pdf', 'Rev. ETQR74', 'Civil',
             grab=445, grab_cd=445, elong=50, cbr=1113, tear=200,
             aos=0.212, flow=5704, perm=2.0),
    nonwoven('mirafi-140nl', '140NL', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-140nl.pdf', 'Rev. ETQR86', 'Civil',
             grab=401, grab_cd=401, elong=50, cbr=1113, tear=178,
             aos=0.300, flow=5907, perm=2.0),
    nonwoven('mirafi-140nlo', '140NLO', MIRAFI, 'Mirafi N-Series nonwoven',
             'Orange needle-punched non-woven polypropylene. Separation, filtration and drainage.',
             'mirafi/mirafi-140nlo.pdf', 'Rev. ETQR13', 'Civil',
             grab=467, grab_cd=445, elong=70, cbr=1201, tear=200,
             flow=7660, perm=2.55),
    nonwoven('mirafi-160n', '160N', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-160n.pdf', 'Rev. ETQR102', 'Civil',
             grab=712, grab_cd=712, elong=50, cbr=1825, tear=267,
             aos=0.212, flow=4481, perm=1.5),
    nonwoven('mirafi-170n', '170N', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-170n.pdf', 'Rev. ETQR63', 'Civil',
             grab=801, grab_cd=801, elong=50, cbr=2003, tear=334,
             aos=0.212, flow=4278, perm=1.4),
    nonwoven('mirafi-180n', '180N', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-180n.pdf', 'Rev. ETQR87', 'Civil',
             grab=912, grab_cd=912, elong=50, cbr=2224, tear=356,
             aos=0.180, flow=3870, perm=1.4),
    nonwoven('mirafi-180nc', '180NC', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-180nc.pdf', 'Rev. ETQR08', 'Civil',
             mass=254, grab=912, grab_cd=912, elong=50, cbr=2447, tear=356,
             aos=0.212, flow=2852, perm=1.0),
    nonwoven('mirafi-1100n', '1100N', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-1100n.pdf', 'Rev. ETQR54', 'Civil',
             grab=1113, grab_cd=1113, elong=50, cbr=3115, tear=445,
             aos=0.150, flow=3056, perm=0.8),
    nonwoven('mirafi-1100nc', '1100NC', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-1100nc.pdf', 'Rev. ETQR08', 'Civil',
             mass=322, grab=1113, grab_cd=1113, elong=50, cbr=2670, tear=401,
             aos=0.212, flow=2648, perm=0.7),
    nonwoven('mirafi-1100npa', '1100NPA', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-1100npa.pdf', 'Rev. ETQR37', 'Civil',
             grab=1202, grab_cd=1202, elong=50, cbr=3115, tear=445,
             aos=0.150, flow=3056, perm=0.8),
    nonwoven('mirafi-1120n', '1120N', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-1120n.pdf', 'Rev. ETQR43', 'Civil',
             grab=1357, grab_cd=1357, elong=50, cbr=3560, tear=512,
             aos=0.150, flow=2648, perm=0.8),
    nonwoven('mirafi-1160n', '1160N', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-1160n.pdf', 'Rev. ETQR49', 'Civil',
             grab=1691, grab_cd=1691, elong=50, cbr=4561, tear=623,
             aos=0.150, flow=2037, perm=0.7),
    nonwoven('mirafi-1200npa', '1200NPA', MIRAFI, 'Mirafi N-Series nonwoven', MF_NW,
             'mirafi/mirafi-1200npa.pdf', 'Rev. ETQR02', 'Civil',
             mass=407, grab=1424, grab_cd=1424, elong=50, cbr=4005, tear=556,
             aos=0.150, perm=0.7, uv=80),
    # Mirafi S-Series protection non-woven (minimum weight and thickness).
    nonwoven('mirafi-s600', 'S600', MIRAFI, 'Mirafi S-Series nonwoven', MF_S,
             'mirafi/mirafi-s-series.pdf', 'S-Series datasheet', 'Environmental',
             mass=203, thickness=2.0, grab=757, grab_cd=757, elong=50, cbr=2003, tear=312,
             aos=0.180, flow=4481, perm=1.5, uv=80),
    nonwoven('mirafi-s800', 'S800', MIRAFI, 'Mirafi S-Series nonwoven', MF_S,
             'mirafi/mirafi-s-series.pdf', 'S-Series datasheet', 'Environmental',
             mass=271, thickness=2.3, grab=1024, grab_cd=1024, elong=50, cbr=2670, tear=423,
             aos=0.150, flow=4481, perm=1.4, uv=80),
    nonwoven('mirafi-s1000', 'S1000', MIRAFI, 'Mirafi S-Series nonwoven', MF_S,
             'mirafi/mirafi-s-series.pdf', 'S-Series datasheet', 'Environmental',
             mass=339, thickness=2.8, grab=1202, grab_cd=1202, elong=50, cbr=3226, tear=467,
             aos=0.150, flow=3463, perm=1.2, uv=80),
    nonwoven('mirafi-s1200', 'S1200', MIRAFI, 'Mirafi S-Series nonwoven', MF_S,
             'mirafi/mirafi-s-series.pdf', 'S-Series datasheet', 'Environmental',
             mass=407, thickness=3.1, grab=1424, grab_cd=1424, elong=50, cbr=4005, tear=556,
             aos=0.150, flow=2648, perm=0.9, uv=80),
    nonwoven('mirafi-s1600', 'S1600', MIRAFI, 'Mirafi S-Series nonwoven', MF_S,
             'mirafi/mirafi-s-series.pdf', 'S-Series datasheet', 'Environmental',
             mass=542, thickness=4.4, grab=1891, grab_cd=1891, elong=50, cbr=5340, tear=690,
             aos=0.150, flow=2037, perm=0.7, uv=80),
    nonwoven('mirafi-s2400', 'S2400', MIRAFI, 'Mirafi S-Series nonwoven', MF_S,
             'mirafi/mirafi-s-series.pdf', 'S-Series datasheet', 'Environmental',
             mass=814, thickness=5.1, grab=2225, grab_cd=2225, elong=50, cbr=8010, tear=890,
             aos=0.150, perm=None, uv=70),
    nonwoven('mirafi-s3200', 'S3200', MIRAFI, 'Mirafi S-Series nonwoven', MF_S,
             'mirafi/mirafi-s-series.pdf', 'S-Series datasheet', 'Environmental',
             mass=1085, thickness=7.4, grab=3695, grab_cd=3695, elong=50, cbr=9790, tear=1335,
             aos=0.150, perm=None, uv=80),
]

MIRAFI_W = [
    woven('mirafi-hp270', 'HP270', MIRAFI, 'Mirafi HP-Series woven', MF_HP,
          'mirafi/mirafi-hp270.pdf', 'Rev. ETQR50',
          grab_md=1313, grab_cd=1157, wide_md=38.5, wide_cd=35.9,
          cbr=4450, tear_md=490, tear_cd=579, aos=0.600, flow=1630, perm=0.6, uv=80),
    woven('mirafi-hp370', 'HP370', MIRAFI, 'Mirafi HP-Series woven', MF_HP,
          'mirafi/mirafi-hp370.pdf', 'Rev. ETQR48',
          grab_md=1780, grab_cd=1335, wide_md=52.5, wide_cd=47.3,
          cbr=6453, tear_md=601, tear_cd=556, aos=0.600, flow=2444, perm=0.9, uv=80),
    woven('mirafi-hp570', 'HP570', MIRAFI, 'Mirafi HP-Series woven', MF_HP,
          'mirafi/mirafi-hp570.pdf', 'Rev. ETQR54',
          grab_md=2225, grab_cd=2225, wide_md=70.0, wide_cd=70.0,
          cbr=8900, tear_md=801, tear_cd=801, aos=0.600, flow=1426, perm=0.5, uv=80),
    woven('mirafi-hp665', 'HP665', MIRAFI, 'Mirafi HP-Series woven', MF_HP,
          'mirafi/mirafi-hp665.pdf', 'Rev. ETQR37',
          grab_md=2670, grab_cd=3115, wide_md=78.8, wide_cd=109.4,
          cbr=8900, tear_md=801, tear_cd=1202, aos=0.425, flow=815, perm=0.26, uv=80),
    woven('mirafi-hp770', 'HP770', MIRAFI, 'Mirafi HP-Series woven', MF_HP,
          'mirafi/mirafi-hp770.pdf', 'Rev. ETQR08',
          grab_md=2670, grab_cd=2225, wide_md=105.1, wide_cd=84.0,
          cbr=8455, tear_md=1113, tear_cd=890, aos=0.85, flow=2648, perm=0.9, uv=80),
    woven('mirafi-hp770pet', 'HP770PET', MIRAFI, 'Mirafi HP-Series woven', MF_HP,
          'mirafi/mirafi-hp770pet.pdf', 'Rev. ETQR19',
          grab_md=2670, grab_cd=3115, wide_md=105.1, wide_cd=140.1,
          cbr=8455, tear_md=1291, tear_cd=1669, aos=0.600, flow=2241, perm=0.7, uv=70),
    woven('mirafi-rs380i', 'RS380i', MIRAFI, 'Mirafi RS-Series woven',
          'High-modulus woven polypropylene with wicking yarns. Tensile at 5% strain 26.3 × 32.9 kN/m.',
          'mirafi/mirafi-rs380i.pdf', 'Rev. ETQR22',
          cbr=7877, aos=0.425, flow=3056, perm=0.9, uv=90),
    woven('mirafi-rs580i', 'RS580i', MIRAFI, 'Mirafi RS-Series woven',
          'High-modulus woven polypropylene with wicking yarns. Tensile at 5% strain 21.0 × 63.9 kN/m.',
          'mirafi/mirafi-rs580i.pdf', 'Rev. ETQR26',
          cbr=8674, aos=0.425, flow=3056, perm=0.9, uv=90),
    woven('mirafi-500x', '500X', MIRAFI, 'Mirafi X-Series woven', MF_X,
          'mirafi/mirafi-500x.pdf', 'Rev. FGS000520',
          grab_md=890, grab_cd=890, cbr=3115, tear_md=334, tear_cd=334,
          aos=0.425, flow=163, perm=0.05, uv=70),
    woven('mirafi-600x', '600X', MIRAFI, 'Mirafi X-Series woven', MF_X,
          'mirafi/mirafi-600x.pdf', 'Rev. ETQR39',
          grab_md=1402, grab_cd=1402, cbr=4005, tear_md=534, tear_cd=534,
          aos=0.425, flow=163, perm=0.05, uv=70),
]

# ---------------------------------------------------------------- Carthage --

CA_HS = 'Multipurpose needle-punched non-woven polypropylene. Separation, filtration and drainage.'
CA_HSO = 'Orange needle-punched non-woven polypropylene. Separation, filtration and drainage.'
CA_HSE = 'Needle-punched non-woven polypropylene for environmental use. Containment, drainage and filtration.'
CA_MONO = 'Woven monofilament polypropylene. Filtration.'
CA_HD = 'Heavy-duty woven monofilament polypropylene. Filtration.'
CA_MF = 'High-performance woven multifilament polypropylene. Reinforcement and stabilization.'
CA_PET = 'High-strength woven polyester (PET). Reinforcement.'
CA_SF = 'Woven slit-film polypropylene. Separation and stabilization.'


def ca(pdf_stem):
    return 'carthage/fx-' + pdf_stem + '.pdf'


def ca_date(eff='Effective January 2026'):
    return eff


CARTHAGE_NW = [
    # HS Series - Civil
    nonwoven('carthage-fx-30hs', 'FX-30HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('30hs'), ca_date(), 'Civil',
             mass=101.7, grab=360, elong=50, cbr=760, tear=133, aos=0.300, flow=6111, perm=2.1),
    nonwoven('carthage-fx-35hs', 'FX-35HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('35hs'), ca_date(), 'Civil',
             mass=118.65, grab=400, elong=50, cbr=1110, tear=180, aos=0.300, flow=5908, perm=2.0),
    nonwoven('carthage-fx-35hs-orange', 'FX-35HS Orange', CARTHAGE, 'FX-HS Series nonwoven', CA_HSO,
             ca('35hs-orange'), ca_date(), 'Civil',
             mass=118.65, grab=445, elong=70, cbr=1200, tear=200, aos=None, flow=7660, perm=2.55),
    nonwoven('carthage-fx-40hs', 'FX-40HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('40hs'), ca_date(), 'Civil',
             mass=135.6, grab=445, elong=50, cbr=1113, tear=200, aos=0.212, flow=5700, perm=2.0),
    nonwoven('carthage-fx-40hs-c', 'FX-40HS-C', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('40hs-c'), ca_date(), 'Civil',
             grab=445, elong=50, cbr=1110, tear=200, aos=0.212, flow=5700, perm=2.0),
    nonwoven('carthage-fx-45hs', 'FX-45HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('45hs'), ca_date(), 'Civil',
             mass=152.55, grab=530, elong=50, cbr=1380, tear=220, aos=0.212, flow=5500, perm=1.7),
    nonwoven('carthage-fx-60hs', 'FX-60HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('60hs'), ca_date(), 'Civil',
             mass=203.4, grab=710, elong=50, cbr=1820, tear=270, aos=0.212, flow=4278, perm=1.5),
    nonwoven('carthage-fx-60hs-orange', 'FX-60HS Orange', CARTHAGE, 'FX-HS Series nonwoven', CA_HSO,
             ca('60hs-orange'), ca_date(), 'Civil',
             mass=203.4, grab=800, elong=70, cbr=2136, tear=311, aos=0.150, flow=5093, perm=1.7, uv=80),
    nonwoven('carthage-fx-70hs', 'FX-70HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('70hs'), ca_date(), 'Civil',
             mass=237.3, grab=800, elong=50, cbr=2000, tear=330, aos=0.212, flow=4278, perm=1.4),
    nonwoven('carthage-fx-80hs', 'FX-80HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('80hs'), ca_date(), 'Civil',
             mass=271.2, grab=910, elong=50, cbr=2230, tear=360, aos=0.180, flow=3870, perm=1.4),
    nonwoven('carthage-fx-80hs-c', 'FX-80HS-C', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('80hs-c'), ca_date('Effective January 2025'), 'Civil',
             mass=254, grab=910, elong=50, cbr=2450, tear=360, aos=0.212, flow=2852, perm=1.0),
    nonwoven('carthage-fx-80hs-orange', 'FX-80HS Orange', CARTHAGE, 'FX-HS Series nonwoven', CA_HSO,
             ca('80hs-orange'), ca_date(), 'Civil',
             mass=271.2, grab=1060, elong=70, cbr=2800, tear=400, aos=None, flow=3870, perm=1.5, uv=80),
    nonwoven('carthage-fx-100hs', 'FX-100HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('100hs'), ca_date(), 'Civil',
             mass=339.0, grab=1110, elong=50, cbr=3113, tear=450, aos=0.150, flow=3048, perm=0.8),
    nonwoven('carthage-fx-100hs-c', 'FX-100HS-C', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('100hs-c'), ca_date(), 'Civil',
             mass=322, grab=1110, elong=50, cbr=2670, tear=400, aos=0.212, flow=2648, perm=0.7),
    nonwoven('carthage-fx-105hs', 'FX-105HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('105hs'), ca_date(), 'Civil',
             mass=355.95, grab=1200, elong=50, cbr=3120, tear=450, aos=0.150, flow=3055, perm=0.8),
    nonwoven('carthage-fx-120hs', 'FX-120HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('120hs'), ca_date(), 'Civil',
             mass=406.8, grab=1340, elong=50, cbr=3560, tear=510, aos=0.150, flow=2648, perm=0.8),
    nonwoven('carthage-fx-160hs', 'FX-160HS', CARTHAGE, 'FX-HS Series nonwoven', CA_HS,
             ca('160hs'), ca_date(), 'Civil',
             mass=542.4, grab=1690, elong=50, cbr=4560, tear=620, aos=0.150, flow=2037, perm=0.7),
    # HSE Series - Environmental
    nonwoven('carthage-fx-40hse', 'FX-40HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('40hse'), ca_date(), 'Environmental',
             mass=135.6, thickness=1.77, grab=470, elong=50, cbr=1360, tear=200,
             aos=0.212, flow=6518, perm=2.0),
    nonwoven('carthage-fx-60hse', 'FX-60HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('60hse'), ca_date(), 'Environmental',
             mass=203, thickness=2.16, grab=710, elong=50, cbr=2000, tear=290,
             aos=0.212, flow=5080, perm=1.63),
    nonwoven('carthage-fx-80hse', 'FX-80HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('80hse'), ca_date(), 'Environmental',
             mass=271, thickness=2.5, grab=1000, elong=50, cbr=2670, tear=400,
             aos=0.180, flow=4074, perm=1.26),
    nonwoven('carthage-fx-100hse', 'FX-100HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('100hse'), ca_date(), 'Environmental',
             mass=339, thickness=2.79, grab=1200, elong=50, cbr=3230, tear=450,
             aos=0.150, flow=3055, perm=0.94),
    nonwoven('carthage-fx-120hse', 'FX-120HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('120hse'), ca_date(), 'Environmental',
             mass=407, thickness=3.05, grab=1356, elong=50, cbr=3690, tear=489,
             aos=0.150, flow=2037, perm=0.7),
    nonwoven('carthage-fx-160hse', 'FX-160HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('160hse'), ca_date(), 'Environmental',
             mass=542, thickness=3.56, grab=1890, elong=50, cbr=5340, tear=670,
             aos=0.150, flow=1833, perm=0.57),
    nonwoven('carthage-fx-600hse', 'FX-600HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('600hse'), ca_date(), 'Environmental',
             mass=203, thickness=2.0, grab=750, elong=50, cbr=2000, tear=310,
             aos=0.180, flow=4482, perm=1.5, uv=80),
    nonwoven('carthage-fx-800hse', 'FX-800HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('800hse'), ca_date(), 'Environmental',
             mass=271, thickness=2.3, grab=1020, elong=50, cbr=2669, tear=423,
             aos=0.180, flow=4481, perm=1.4, uv=80),
    nonwoven('carthage-fx-1000hse', 'FX-1000HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('1000hse'), ca_date(), 'Environmental',
             mass=339, thickness=2.9, grab=1200, elong=50, cbr=3220, tear=467,
             aos=0.150, flow=3463, perm=1.2, uv=80),
    nonwoven('carthage-fx-1200hse', 'FX-1200HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('1200hse'), ca_date(), 'Environmental',
             mass=407, thickness=3.3, grab=1420, elong=50, cbr=4010, tear=556,
             aos=0.150, flow=2648, perm=0.9, uv=80),
    nonwoven('carthage-fx-1600hse', 'FX-1600HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('1600hse'), ca_date(), 'Environmental',
             mass=542, thickness=4.4, grab=1890, elong=50, cbr=5340, tear=690,
             aos=0.150, flow=2037, perm=0.7, uv=80),
    nonwoven('carthage-fx-2000hse', 'FX-2000HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('2000hse'), ca_date(), 'Environmental',
             mass=678, thickness=4.6, grab=2003, elong=50, cbr=5830, tear=779,
             aos=0.150, uv=80),
    nonwoven('carthage-fx-2400hse', 'FX-2400HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('2400hse'), ca_date(), 'Environmental',
             mass=814, thickness=5.1, grab=2225, elong=50, cbr=8010, tear=890,
             aos=0.150, uv=70),
    nonwoven('carthage-fx-2800hse', 'FX-2800HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('2800hse'), ca_date(), 'Environmental',
             mass=949, thickness=7.0, grab=3226, elong=50, cbr=9345, tear=1113,
             aos=0.150, uv=70),
    nonwoven('carthage-fx-3200hse', 'FX-3200HSE', CARTHAGE, 'FX-HSE Series nonwoven', CA_HSE,
             ca('3200hse'), ca_date(), 'Environmental',
             mass=1084.8, thickness=7.4, grab=3694, elong=50, cbr=10170, tear=1335,
             aos=0.150, uv=80),
]

CARTHAGE_W = [
    # Monofilament, % open area series
    woven('carthage-fx-6', 'FX-6', CARTHAGE, 'FX Monofilament woven', CA_MONO,
          ca('6'), ca_date(), grab_md=1650, grab_cd=1110, cbr=4230,
          tear_md=450, tear_cd=270, aos=0.212, flow=733, perm=0.28, uv=90),
    woven('carthage-fx-15', 'FX-15', CARTHAGE, 'FX Monofilament woven', CA_MONO,
          ca('15'), ca_date(), grab_md=1620, grab_cd=890, cbr=3000,
          tear_md=510, tear_cd=330, aos=0.425, flow=5907, perm=2.10, uv=90),
    woven('carthage-fx-30', 'FX-30', CARTHAGE, 'FX Monofilament woven', CA_MONO,
          ca('30'), ca_date(), grab_md=1560, grab_cd=1250, cbr=3860,
          tear_md=440, tear_cd=430, aos=0.600, flow=12223, perm=4.0, uv=90),
    # Heavy-duty monofilament
    woven('carthage-fx-4hd', 'FX-4HD', CARTHAGE, 'FX Heavy Duty woven', CA_HD,
          ca('4hd'), ca_date(), grab_md=1780, grab_cd=1402, cbr=5120,
          tear_md=670, tear_cd=730, aos=0.425, flow=2851, perm=0.9, uv=90),
    woven('carthage-fx-10hd', 'FX-10HD', CARTHAGE, 'FX Heavy Duty woven', CA_HD,
          ca('10hd'), ca_date(), grab_md=1890, grab_cd=1560, cbr=5960,
          tear_md=650, tear_cd=560, aos=0.425, flow=2852, perm=0.96, uv=90),
    woven('carthage-fx-12hd', 'FX-12HD', CARTHAGE, 'FX Heavy Duty woven', CA_HD,
          ca('12hd'), ca_date(), grab_md=1780, grab_cd=1490, cbr=5560,
          tear_md=650, tear_cd=560, aos=0.600, flow=4686, perm=1.5, uv=90),
    # Multifilament, high-performance
    woven('carthage-fx-3mf', 'FX-3MF', CARTHAGE, 'FX High-Performance woven', CA_MF,
          ca('3mf'), ca_date(), grab_md=1670, grab_cd=1670, cbr=5340,
          tear_md=530, tear_cd=530, aos=0.300, flow=611, perm=0.20, uv=70),
    woven('carthage-fx-220mf', 'FX-220MF', CARTHAGE, 'FX High-Performance woven', CA_MF,
          ca('220mf'), ca_date(), grab_md=1312, grab_cd=1157, wide_md=39.0, wide_cd=36.0,
          cbr=4450, tear_md=490, tear_cd=579, aos=0.600, flow=1630, perm=0.6, uv=80),
    woven('carthage-fx-270mf', 'FX-270MF', CARTHAGE, 'FX High-Performance woven', CA_MF,
          ca('270mf'), ca_date(), grab_md=1313, grab_cd=1157, wide_md=38.5, wide_cd=35.9,
          cbr=4450, tear_md=490, tear_cd=579, aos=0.600, flow=1630, perm=0.6, uv=80),
    woven('carthage-fx-300mf', 'FX-300MF', CARTHAGE, 'FX High-Performance woven', CA_MF,
          ca('300mf'), ca_date(), grab_md=1780, grab_cd=1335, wide_md=52.5, wide_cd=47.3,
          cbr=6453, tear_md=601, tear_cd=556, aos=0.600, flow=2444, perm=0.9, uv=80),
    woven('carthage-fx-370mf', 'FX-370MF', CARTHAGE, 'FX High-Performance woven', CA_MF,
          ca('370mf'), ca_date(), grab_md=1780, grab_cd=1335, wide_md=52.5, wide_cd=47.3,
          cbr=6440, tear_md=601, tear_cd=556, aos=0.600, flow=2444, perm=0.9, uv=80),
    woven('carthage-fx-375mf', 'FX-375MF', CARTHAGE, 'FX High-Performance woven', CA_MF,
          ca('375mf'), ca_date(), grab_md=2000, grab_cd=1430, wide_md=52.5, wide_cd=48.2,
          cbr=5770, tear_md=670, tear_cd=710, aos=0.600, flow=2361, perm=0.8, uv=80),
    woven('carthage-fx-570mf', 'FX-570MF', CARTHAGE, 'FX High-Performance woven', CA_MF,
          ca('570mf'), ca_date(), grab_md=2225, grab_cd=2225, wide_md=70.1, wide_cd=70.1,
          cbr=8900, tear=801, aos=0.600, flow=1426, perm=0.5, uv=80),
    woven('carthage-fx-665mf', 'FX-665MF', CARTHAGE, 'FX High-Performance woven', CA_MF,
          ca('665mf'), ca_date(), grab_md=2670, grab_cd=3115, wide_md=78.8, wide_cd=109.4,
          cbr=8900, tear=None, aos=0.425, flow=815, perm=0.26, uv=80),
    woven('carthage-fx-770mf', 'FX-770MF', CARTHAGE, 'FX High-Performance woven', CA_MF,
          ca('770mf'), ca_date(), grab_md=2670, grab_cd=2225, wide_md=105.1, wide_cd=84.0,
          cbr=8455, tear_md=1113, tear_cd=890, aos=0.850, flow=2648, perm=0.9, uv=80),
    # Woven polyester (PET)
    woven('carthage-fx-100pet', 'FX-100PET', CARTHAGE, 'FX PET High-Strength woven', CA_PET,
          ca('100pet'), ca_date('Effective January 2018'), wide_md=100.0, uv=None, polymer='Polyester'),
    woven('carthage-fx-150pet', 'FX-150PET', CARTHAGE, 'FX PET High-Strength woven', CA_PET,
          ca('150pet'), ca_date('Effective January 2018'), wide_md=150.0, uv=None, polymer='Polyester'),
    woven('carthage-fx-200pet', 'FX-200PET', CARTHAGE, 'FX PET High-Strength woven', CA_PET,
          ca('200pet'), ca_date('Effective January 2018'), wide_md=200.0, uv=None, polymer='Polyester'),
    woven('carthage-fx-300pet', 'FX-300PET', CARTHAGE, 'FX PET High-Strength woven', CA_PET,
          ca('300pet'), ca_date('Effective January 2018'), wide_md=300.0, uv=None, polymer='Polyester'),
    # Slit-film
    woven('carthage-fx-22', 'FX-22', CARTHAGE, 'FX Slit-Film woven', CA_SF,
          ca('22'), ca_date(), grab_md=680, grab_cd=660, cbr=2440,
          tear=270, aos=0.250, flow=285.22, perm=0.09, uv=90),
    woven('carthage-fx-55', 'FX-55', CARTHAGE, 'FX Slit-Film woven', CA_SF,
          ca('55'), ca_date('Effective February 2026'), grab_md=890, cbr=3110,
          tear=330, aos=0.425, flow=163, perm=0.05, uv=70),
    woven('carthage-fx-60', 'FX-60', CARTHAGE, 'FX Slit-Film woven', CA_SF,
          ca('60'), ca_date('Effective February 2026'), grab_md=1110, cbr=3336,
          tear=400, aos=0.425, flow=163, perm=0.05, uv=70),
    woven('carthage-fx-66', 'FX-66', CARTHAGE, 'FX Slit-Film woven', CA_SF,
          ca('66'), ca_date('Effective February 2026'), grab_md=1400, cbr=4440,
          tear=533, aos=0.425, flow=163, perm=0.05, uv=70),
]

# PDF name on the site -> PDF name in the source library.
SOURCE_PDF = {
    'carthage': {
        'fx-30hs.pdf': '30HS.pdf', 'fx-35hs.pdf': '35HS.pdf',
        'fx-35hs-orange.pdf': '35HS-Orange-Demarcation.pdf',
        'fx-40hs.pdf': '40HS.pdf', 'fx-40hs-c.pdf': '40HS-C.pdf',
        'fx-45hs.pdf': '45HS.pdf', 'fx-60hs.pdf': '60HS.pdf',
        'fx-60hs-orange.pdf': '60HS-Orange-Demarcation.pdf',
        'fx-70hs.pdf': '70HS.pdf', 'fx-80hs.pdf': '80HS.pdf',
        'fx-80hs-c.pdf': '80HS-C.pdf',
        'fx-80hs-orange.pdf': '80HS-Orange-Demarcation.pdf',
        'fx-100hs.pdf': '100HS.pdf', 'fx-100hs-c.pdf': '100HS-C.pdf',
        'fx-105hs.pdf': '105HS.pdf', 'fx-120hs.pdf': '120HS.pdf',
        'fx-160hs.pdf': '160HS.pdf',
        'fx-40hse.pdf': '40HSE.pdf', 'fx-60hse.pdf': '60HSE.pdf',
        'fx-80hse.pdf': '80HSE.pdf', 'fx-100hse.pdf': '100HSE.pdf',
        'fx-120hse.pdf': '120HSE.pdf', 'fx-160hse.pdf': '160HSE.pdf',
        'fx-600hse.pdf': '600HSE.pdf', 'fx-800hse.pdf': '800HSE.pdf',
        'fx-1000hse.pdf': '1000HSE.pdf', 'fx-1200hse.pdf': '1200HSE.pdf',
        'fx-1600hse.pdf': '1600HSE.pdf', 'fx-2000hse.pdf': '2000HSE.pdf',
        'fx-2400hse.pdf': '2400HSE.pdf', 'fx-2800hse.pdf': '2800HSE.pdf',
        'fx-3200hse.pdf': '3200HSE.pdf',
        'fx-6.pdf': '6.pdf', 'fx-15.pdf': '15.pdf', 'fx-30.pdf': '30.pdf',
        'fx-4hd.pdf': '4HD.pdf', 'fx-10hd.pdf': '10HD.pdf', 'fx-12hd.pdf': '12HD.pdf',
        'fx-3mf.pdf': '3MF.pdf', 'fx-220mf.pdf': '220MF.pdf',
        'fx-270mf.pdf': '270MF.pdf', 'fx-300mf.pdf': '300MF.pdf',
        'fx-370mf.pdf': '370MF.pdf', 'fx-375mf.pdf': '375MF.pdf',
        'fx-570mf.pdf': '570MF.pdf', 'fx-665mf.pdf': '665MF.pdf',
        'fx-770mf.pdf': '770MF.pdf',
        'fx-100pet.pdf': '100PET.pdf', 'fx-150pet.pdf': '150PET.pdf',
        'fx-200pet.pdf': '200PET.pdf', 'fx-300pet.pdf': '300PET.pdf',
        'fx-22.pdf': '22.pdf', 'fx-55.pdf': '55.pdf',
        'fx-60.pdf': '60.pdf', 'fx-66.pdf': '66.pdf',
    },
    'terrafix': {
        'terrafix-200r.pdf': '200R.pdf', 'terrafix-270r.pdf': '270R.pdf',
        'terrafix-360r.pdf': '360R.pdf', 'terrafix-420r.pdf': '420R.pdf',
        'terrafix-800r.pdf': '800R.pdf', 'terrafix-1200r.pdf': '1200R.pdf',
        'terrafix-800e.pdf': '800E.pdf', 'terrafix-1600e.pdf': '1600E.pdf',
        'terrafix-b609.pdf': 'B609.pdf',
        'terrafix-200w.pdf': '200W.pdf', 'terrafix-400w.pdf': '400W.pdf',
        'terrafix-2415.pdf': 'Terrafix.pdf',
    },
    'mirafi': {
        'mirafi-140n.pdf': '140N.pdf', 'mirafi-140nc.pdf': '140NC.pdf',
        'mirafi-140nl.pdf': '140NL.pdf', 'mirafi-140nlo.pdf': '140NLO.pdf',
        'mirafi-160n.pdf': '160N.pdf', 'mirafi-170n.pdf': '170N.pdf',
        'mirafi-180n.pdf': '180N.pdf', 'mirafi-180nc.pdf': '180NC.pdf',
        'mirafi-1100n.pdf': '1100N.pdf', 'mirafi-1100nc.pdf': '1100NC.pdf',
        'mirafi-1100npa.pdf': '1100NPA.pdf', 'mirafi-1120n.pdf': '1120N.pdf',
        'mirafi-1160n.pdf': '1160N.pdf', 'mirafi-1200npa.pdf': '1200NPA.pdf',
        'mirafi-hp270.pdf': 'HP270.pdf', 'mirafi-hp370.pdf': 'HP370.pdf',
        'mirafi-hp570.pdf': 'HP570.pdf', 'mirafi-hp665.pdf': 'HP665.pdf',
        'mirafi-hp770.pdf': 'HP770.pdf', 'mirafi-hp770pet.pdf': 'HP770PET.pdf',
        'mirafi-rs380i.pdf': 'RS380i.pdf', 'mirafi-rs580i.pdf': 'RS580i.pdf',
        'mirafi-500x.pdf': '500X.pdf', 'mirafi-600x.pdf': '600X.pdf',
        'mirafi-s-series.pdf': 'S_Series.pdf',
    },
}


def copy_assets(repo):
    for maker, mapping in SOURCE_PDF.items():
        src_dir = repo / 'pdfs' / ('solmax' if maker == 'mirafi' else maker)
        dest = ROOT / 'datasheets' / maker
        dest.mkdir(parents=True, exist_ok=True)
        for new_name, old_name in mapping.items():
            src = src_dir / old_name
            if not src.is_file():
                raise SystemExit('Missing PDF: ' + str(src))
            compress_pdf(src, dest / new_name)

    for name in ('carthage.svg', 'terrafix.svg', 'solmax.svg'):
        src = repo / name
        if not src.is_file():
            raise SystemExit('Missing logo: ' + str(src))
        svg = src.read_text()
        if name == 'solmax.svg':
            # Drop the pale background path so the mark sits on the row colour.
            paths = re.findall(r'<path[^>]*/?>(?:</path>)?', svg)
            bg = [p for p in paths if 'fill="#fbfbfb"' in p]
            if bg:
                svg = svg.replace(bg[0], '')
        (ROOT / 'logos' / name).write_text(svg)


def merge(path, made, new_rows):
    data = json.loads(path.read_text())
    kept = [p for p in data['products'] if p.get('manufacturer') not in made]
    if path.name == 'nonwoven.json':
        for p in kept + new_rows:
            if p.get('type') not in ('Civil', 'Environmental'):
                raise SystemExit('Missing type for ' + p['id'])
            # Civil non-wovens are not tested for mass or thickness.
            if p['type'] == 'Civil':
                p['specs']['mass'] = None
                p['specs']['thickness'] = None
    data['products'] = kept + new_rows
    data['source'] = ('Titan Environmental Containment, Layfield, Propex, Nilex, '
                      'Carthage Mills, Terrafix, Mirafi, SKAPS Industries, Hanes Geo '
                      'Components, Thrace-LINQ and WINFAB Industrial Fabrics public datasheets')
    data['updated'] = '2026-12-16'
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    return len(kept), len(new_rows), len(data['products'])


def main():
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python3 tools/import_carthage_terrafix_mirafi.py /path/to/geotextile-repo')
    repo = Path(sys.argv[1]).expanduser().resolve()
    if not (repo / 'pdfs' / 'carthage').is_dir():
        raise SystemExit('No pdfs/carthage folder in ' + str(repo))

    copy_assets(repo)

    made = {CARTHAGE, TERRAFIX, MIRAFI}
    w_path = ROOT / 'data' / 'woven.json'
    n_path = ROOT / 'data' / 'nonwoven.json'
    print('woven:', merge(w_path, made, CARTHAGE_W + TERRAFIX_W + MIRAFI_W))
    print('nonwoven:', merge(n_path, made, CARTHAGE_NW + TERRAFIX_NW + MIRAFI_NW))


if __name__ == '__main__':
    main()
