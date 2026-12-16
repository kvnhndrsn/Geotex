#!/usr/bin/env python3
"""Import Propex and Nilex product datasheets from a local PDF library.

Usage:
  python3 tools/import_propex_nilex.py /path/to/geotextile-repo

The source folder must contain:
  pdfs/propex/*.pdf, pdfs/nilex/*.pdf, propex.svg, nilex.svg

The script copies the linked PDFs to datasheets/propex/ and datasheets/nilex/,
copies the logo marks to logos/, and rebuilds the Propex and Nilex rows in
data/woven.json and data/nonwoven.json. Values below are taken from the named
PDFs (metric values, MARV). Run it again to refresh the rows.
"""
import json
import re
import shutil
import sys
from pathlib import Path

from compress_pdfs import compress_pdf

ROOT = Path(__file__).resolve().parent.parent
PROPEX = 'Propex Operating Company, LLC'
NILEX = 'Nilex Inc.'


def product_name(name, maker):
    # Nilex product names do not keep the fabric-family prefix from the sheets.
    if maker == NILEX:
        for prefix in ('Nonwoven ', 'Woven '):
            if name.startswith(prefix):
                return name[len(prefix):]
    return name


def nonwoven(pid, name, maker, series, description, pdf, date, mass=None, thickness=None,
             grab=None, elong=None, cbr=None, tear=None, aos=None, flow=None, perm=None, uv=70):
    return {
        'id': pid,
        'name': product_name(name, maker),
        'manufacturer': maker,
        'category': 'nonwoven',
        'series': series,
        'polymer': 'Polypropylene',
        'description': description,
        'specs': {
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
            'uv_hours': 500 if uv is not None else None,
        },
        'viewer_url': 'datasheets/' + pdf,
        'source_date': date,
    }


def woven(pid, name, maker, series, description, pdf, date, grab_md=None, grab_cd=None,
          wide_md=None, wide_cd=None, cbr=None, tear=None, tear_md=None, tear_cd=None,
          aos=None, flow=None, perm=None, uv=70):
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
        'name': product_name(name, maker),
        'manufacturer': maker,
        'category': 'woven',
        'series': series,
        'polymer': 'Polypropylene',
        'description': description,
        'specs': specs,
        'viewer_url': 'datasheets/' + pdf,
        'source_date': date,
    }


PP_NW = 'Needle-punched non-woven polypropylene. Separation, filtration and protection.'
PP_W = 'Woven polypropylene. Separation and stabilization.'
NX_NW = 'Needle-punched non-woven polypropylene. Separation, filtration and protection.'

# Propex non-woven (GEOTEX) sheets from pdfs/propex/Geotex_<grade>.pdf
PROPEX_NW = [
    nonwoven('propex-311', 'GEOTEX 311', PROPEX, 'GEOTEX nonwoven', PP_NW, 'propex/geotex-311.pdf', 'Effective December 2018',
             grab=356, elong=50, cbr=934, tear=133, aos=0.300, flow=6112, perm=2.2),
    nonwoven('propex-351', 'GEOTEX 351', PROPEX, 'GEOTEX nonwoven', PP_NW, 'propex/geotex-351.pdf', 'Effective April 2011',
             grab=400, elong=50, cbr=1157, tear=178, aos=0.300, flow=6112, perm=2.0),
    nonwoven('propex-401', 'GEOTEX 401', PROPEX, 'GEOTEX nonwoven', PP_NW, 'propex/geotex-401.pdf', 'Effective April 2011',
             grab=534, elong=50, cbr=1380, tear=222, aos=0.212, flow=5704, perm=1.7),
    nonwoven('propex-451', 'GEOTEX 451', PROPEX, 'GEOTEX nonwoven', PP_NW, 'propex/geotex-451.pdf', 'Effective December 2018',
             mass=136, grab=445, elong=50, cbr=1334, tear=222, aos=0.212, flow=5704, perm=2.0),
    nonwoven('propex-501', 'GEOTEX 501', PROPEX, 'GEOTEX medium nonwoven', PP_NW, 'propex/geotex-501.pdf', 'Effective December 2018',
             grab=601, elong=50, cbr=1713, tear=267, aos=0.212, flow=4686, perm=1.7),
    nonwoven('propex-601', 'GEOTEX 601', PROPEX, 'GEOTEX medium nonwoven', PP_NW, 'propex/geotex-601.pdf', 'Effective April 2011',
             grab=712, elong=50, cbr=1824, tear=267, aos=0.212, flow=4482, perm=1.3),
    nonwoven('propex-651', 'GEOTEX 651', PROPEX, 'GEOTEX medium nonwoven', PP_NW, 'propex/geotex-651.pdf', 'Effective December 2018',
             mass=203, thickness=2.0, grab=756, elong=50, cbr=1935, tear=311, aos=0.212, flow=4482, perm=1.5),
    nonwoven('propex-701', 'GEOTEX 701', PROPEX, 'GEOTEX medium nonwoven', PP_NW, 'propex/geotex-701.pdf', 'Effective December 2018',
             grab=801, elong=50, cbr=2113, tear=334, aos=0.212, flow=4278, perm=1.4),
    nonwoven('propex-801', 'GEOTEX 801', PROPEX, 'GEOTEX medium nonwoven', PP_NW, 'propex/geotex-801.pdf', 'Effective April 2011',
             grab=912, elong=50, cbr=2336, tear=356, aos=0.180, flow=4482, perm=1.5),
    nonwoven('propex-861', 'GEOTEX 861', PROPEX, 'GEOTEX medium nonwoven', PP_NW, 'propex/geotex-861.pdf', 'Effective July 2020',
             mass=271, thickness=2.3, grab=1023, elong=50, cbr=2669, tear=423, aos=0.180, flow=4482, perm=1.5),
    nonwoven('propex-1001', 'GEOTEX 1001', PROPEX, 'GEOTEX heavyweight nonwoven', PP_NW, 'propex/geotex-1001.pdf', 'Effective December 2018',
             grab=1112, elong=50, cbr=3114, tear=445, aos=0.150, flow=3260, perm=1.2),
    nonwoven('propex-1071', 'GEOTEX 1071', PROPEX, 'GEOTEX heavyweight nonwoven', PP_NW, 'propex/geotex-1071.pdf', 'Effective December 2018',
             mass=339, thickness=2.7, grab=1201, elong=50, cbr=3225, tear=467, aos=0.150, flow=3463, perm=1.2),
    nonwoven('propex-1201', 'GEOTEX 1201', PROPEX, 'GEOTEX heavyweight nonwoven', PP_NW, 'propex/geotex-1201.pdf', 'Effective December 2018',
             grab=1334, elong=50, cbr=3781, tear=512, aos=0.150, flow=3056, perm=1.0),
    nonwoven('propex-1291', 'GEOTEX 1291', PROPEX, 'GEOTEX heavyweight nonwoven', PP_NW, 'propex/geotex-1291.pdf', 'Effective September 2016',
             mass=407, thickness=2.9, grab=1423, elong=50, cbr=4115, tear=556, aos=0.150, flow=2648, perm=0.9),
    nonwoven('propex-1601', 'GEOTEX 1601', PROPEX, 'GEOTEX heavyweight nonwoven', PP_NW, 'propex/geotex-1601.pdf', 'Effective December 2018',
             grab=1690, elong=50, cbr=4804, tear=645, aos=0.150, flow=2037, perm=0.7),
    nonwoven('propex-1701', 'GEOTEX 1701', PROPEX, 'GEOTEX heavyweight nonwoven', PP_NW, 'propex/geotex-1701.pdf', 'Effective December 2018',
             mass=542, thickness=4.2, grab=1735, elong=50, cbr=5004, tear=689, aos=0.150, flow=2037, perm=0.7),
]

# Propex woven sheets from pdfs/propex/Geotex_<grade>.pdf
P_F = 'Woven monofilament polypropylene. Filtration beneath hard armor and drainage.'
P_ST = 'Woven slit-film polypropylene. Stabilization and separation.'
P_HF = 'High-strength woven polypropylene. Reinforcement and stabilization.'
PROPEX_W = [
    woven('propex-102f', 'GEOTEX 102F', PROPEX, 'GEOTEX filtration', P_F, 'propex/geotex-102f.pdf', 'Effective December 2018',
          grab_md=1779, grab_cd=1401, cbr=5115, tear_md=667, tear_cd=734, aos=0.425, flow=2852, perm=0.90, uv=90),
    woven('propex-104f', 'GEOTEX 104F', PROPEX, 'GEOTEX filtration', P_F, 'propex/geotex-104f.pdf', 'Effective April 2011',
          grab_md=1647, grab_cd=1113, cbr=4228, tear_md=445, tear_cd=267, aos=0.212, flow=733, perm=0.28, uv=90),
    woven('propex-111f', 'GEOTEX 111F', PROPEX, 'GEOTEX filtration', P_F, 'propex/geotex-111f.pdf', 'Effective December 2018',
          grab_md=1624, grab_cd=890, cbr=3003, tear_md=512, tear_cd=334, aos=0.425, flow=5908, perm=2.10, uv=90),
    woven('propex-117f', 'GEOTEX 117F', PROPEX, 'GEOTEX filtration', P_F, 'propex/geotex-117f.pdf', 'Effective December 2018',
          grab_md=1557, grab_cd=1246, cbr=3937, tear_md=489, tear_cd=423, aos=0.600, flow=8149, perm=1.50, uv=80),
    woven('propex-200st', 'GEOTEX 200ST', PROPEX, 'GEOTEX stabilization', P_ST, 'propex/geotex-200st.pdf', 'Effective April 2011',
          grab_md=890, cbr=3115, tear=333.8, aos=0.425, flow=163, perm=0.05),
    woven('propex-250st', 'GEOTEX 250ST', PROPEX, 'GEOTEX stabilization', P_ST, 'propex/geotex-250st.pdf', 'Effective April 2011',
          grab_md=1112.1, cbr=3336.2, tear=400.3, aos=0.425, flow=260, perm=0.1),
    woven('propex-315st', 'GEOTEX 315ST', PROPEX, 'GEOTEX stabilization', P_ST, 'propex/geotex-315st.pdf', 'Effective April 2011',
          grab_md=1401.2, cbr=4003.4, tear=502.7, aos=0.425, flow=163.2, perm=0.05),
    woven('propex-2x2hf', 'GEOTEX 2X2HF', PROPEX, 'GEOTEX reinforcement', P_HF, 'propex/geotex-2x2hf.pdf', 'Effective April 2013',
          wide_md=38.5, wide_cd=36.0, cbr=5783, tear=556, aos=0.600, flow=2037, perm=0.70, uv=80),
    woven('propex-3x3hf', 'GEOTEX 3X3HF', PROPEX, 'GEOTEX reinforcement', P_HF, 'propex/geotex-3x3hf.pdf', 'Effective December 2018',
          wide_md=52.5, wide_cd=52.5, cbr=7117, tear_md=801, tear_cd=623, aos=0.600, flow=1630, perm=0.52, uv=80),
    woven('propex-4x4hf', 'GEOTEX 4X4HF', PROPEX, 'GEOTEX reinforcement', P_HF, 'propex/geotex-4x4hf.pdf', 'Effective December 2018',
          wide_md=70.1, wide_cd=70.1, cbr=8896, tear_md=801, tear_cd=801, aos=0.600, flow=1222, perm=0.40, uv=80),
    woven('propex-3x3uf', 'GEOTEX 3X3UF', PROPEX, 'GEOTEX reinforcement',
          'High-strength woven polypropylene filaments. Reinforcement and stabilization. Wide-width tensile at 5% strain 26.3 × 32.9 kN/m.',
          'propex/geotex-3x3uf.pdf', 'Effective May 2020',
          aos=0.425, flow=3260, perm=1.09, uv=90),
]

# Nilex non-woven sheets from pdfs/nilex/<grade>.pdf
NILEX_NW = [
    nonwoven('nilex-4504', 'Nonwoven 4504', NILEX, 'Nilex nonwoven', NX_NW + ' White fabric.', 'nilex/nilex-4504.pdf', 'Rev. November 2018',
             grab=445, elong=50, tear=222, aos=0.212, flow=5689, perm=2.0),
    nonwoven('nilex-4506e', 'Nonwoven 4506E', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4506e.pdf', 'Rev. October 2018',
             mass=203, thickness=2.0, grab=756, elong=50, cbr=1935, tear=311, aos=0.212, flow=4482, perm=1.5),
    nonwoven('nilex-4508e', 'Nonwoven 4508E', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4508e.pdf', 'Rev. May 2010',
             mass=271, thickness=2.3, grab=979, elong=50, cbr=2558, tear=423, aos=0.180, flow=4480, perm=1.5),
    nonwoven('nilex-4510', 'Nonwoven 4510', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4510.pdf', 'Rev. October 2018',
             grab=1112, elong=50, cbr=3114, tear=445, aos=0.150, flow=3260, perm=1.2),
    nonwoven('nilex-4510e', 'Nonwoven 4510E', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4510e.pdf', 'Rev. October 2018',
             mass=339, thickness=2.7, grab=1201, elong=50, cbr=3225, tear=467, aos=0.150, flow=3463, perm=1.2),
    nonwoven('nilex-4512', 'Nonwoven 4512', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4512.pdf', 'Rev. October 2018',
             grab=1334, elong=50, cbr=3781, tear=512, aos=0.150, flow=3056, perm=1.0),
    nonwoven('nilex-4512e', 'Nonwoven 4512E', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4512e.pdf', 'Rev. May 2010',
             mass=407, thickness=2.9, grab=1424, elong=50, cbr=4115, tear=556, aos=0.150, flow=2445, perm=0.80),
    nonwoven('nilex-4516', 'Nonwoven 4516', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4516.pdf', 'Rev. October 2018',
             grab=1690, elong=50, cbr=4804, tear=645, aos=0.150, flow=2037, perm=0.7),
    nonwoven('nilex-4516e', 'Nonwoven 4516E', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4516e.pdf', 'Rev. October 2018',
             mass=542, thickness=4.2, grab=1735, elong=50, cbr=5004, tear=689, aos=0.150, flow=2037, perm=0.7),
    nonwoven('nilex-4535', 'Nonwoven 4535', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4535.pdf', 'Rev. October 2018',
             grab=356, elong=50, cbr=934, tear=133, aos=0.300, flow=6112, perm=2.2),
    nonwoven('nilex-4545', 'Nonwoven 4545', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4545.pdf', 'Rev. October 2018',
             grab=400, elong=50, cbr=1157, tear=178, aos=0.250, flow=6112, perm=2.0),
    nonwoven('nilex-4546', 'Nonwoven 4546', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4546.pdf', 'Rev. October 2018',
             grab=534, elong=50, cbr=1379, tear=222, aos=0.212, flow=5704, perm=1.7),
    nonwoven('nilex-4547', 'Nonwoven 4547', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4547.pdf', 'Rev. October 2018',
             grab=445, elong=50, cbr=1334, tear=222, aos=0.212, flow=5704, perm=2.0),
    nonwoven('nilex-4551', 'Nonwoven 4551', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4551.pdf', 'Rev. October 2018',
             grab=712, elong=50, cbr=1824, tear=267, aos=0.212, flow=4482, perm=1.5),
    nonwoven('nilex-4552', 'Nonwoven 4552', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4552.pdf', 'Rev. October 2018',
             grab=801, elong=50, cbr=2113, tear=334, aos=0.212, flow=4278, perm=1.4),
    nonwoven('nilex-4553', 'Nonwoven 4553', NILEX, 'Nilex nonwoven', NX_NW, 'nilex/nilex-4553.pdf', 'Rev. October 2018',
             grab=912, elong=50, cbr=2335, tear=356, aos=0.180, flow=4482, perm=1.5),
    # Nilex NW series (civil grades; the sheets do not give thickness).
    nonwoven('nilex-nw30', 'Nonwoven NW30', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw30.pdf', 'Nilex NW datasheet',
             grab=355, elong=50, tear=110, aos=0.300, flow=6095, perm=2.2),
    nonwoven('nilex-nw31', 'Nonwoven NW31', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw31.pdf', 'Nilex NW datasheet',
             grab=355, elong=50, tear=111, aos=0.300, flow=6095, perm=2.2),
    nonwoven('nilex-nw35', 'Nonwoven NW35', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw35.pdf', 'Nilex NW datasheet',
             grab=401, elong=50, tear=178, aos=0.300, flow=6095, perm=2.2),
    nonwoven('nilex-nw40', 'Nonwoven NW40', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw40.pdf', 'Nilex NW datasheet',
             grab=445, elong=50, tear=222, aos=0.212, flow=5689, perm=2.0),
    nonwoven('nilex-nw45', 'Nonwoven NW45', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw45.pdf', 'Nilex NW datasheet',
             grab=533, elong=50, tear=222, aos=0.212, flow=4885, perm=1.8),
    nonwoven('nilex-nw60', 'Nonwoven NW60', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw60.pdf', 'Nilex NW datasheet',
             grab=711, elong=50, tear=289, aos=0.212, flow=4480, perm=1.6),
    nonwoven('nilex-nw70', 'Nonwoven NW70', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw70.pdf', 'Nilex NW datasheet',
             grab=800, elong=50, tear=333, aos=0.212, flow=4074, perm=1.5),
    nonwoven('nilex-nw80', 'Nonwoven NW80', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw80.pdf', 'Nilex NW datasheet',
             grab=911, elong=50, tear=380, aos=0.180, flow=3657, perm=1.4),
    nonwoven('nilex-nw100', 'Nonwoven NW100', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw100.pdf', 'Nilex NW datasheet',
             grab=1110, elong=50, tear=444, aos=0.150, flow=3251, perm=1.2),
    nonwoven('nilex-nw120', 'Nonwoven NW120', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw120.pdf', 'Nilex NW datasheet',
             grab=1330, elong=50, tear=511, aos=0.150, flow=3055, perm=1.0),
    nonwoven('nilex-nw160', 'Nonwoven NW160', NILEX, 'Nilex NW nonwoven', NX_NW, 'nilex/nilex-nw160.pdf', 'Nilex NW datasheet',
             grab=1690, elong=50, tear=644, aos=0.150, flow=2035, perm=0.7),
    nonwoven('nilex-landscape-fabric', 'Landscape Fabric', NILEX, 'Nilex landscape fabric',
             'Needle-punched non-woven polypropylene. Economy landscape fabric for separation and weed control.',
             'nilex/nilex-landscape-fabric.pdf', 'Updated 2004',
             grab=311, elong=45, tear=133, aos=0.250, flow=6105, perm=None, uv=None),
]

# Civil or Environmental type for each non-woven grade.
# Propex and Nilex grades are grouped the same way as Nilex's own comparison sheets:
# the Nilex E-series (and the Propex sheets with the same values) are Environmental.
NW_TYPES = {
    'propex-311': 'Civil', 'propex-351': 'Civil', 'propex-401': 'Civil', 'propex-451': 'Civil',
    'propex-501': 'Civil', 'propex-601': 'Civil', 'propex-701': 'Civil', 'propex-801': 'Civil',
    'propex-1001': 'Civil', 'propex-1201': 'Civil', 'propex-1601': 'Civil',
    'propex-651': 'Environmental', 'propex-861': 'Environmental', 'propex-1071': 'Environmental',
    'propex-1291': 'Environmental', 'propex-1701': 'Environmental',
    'nilex-4504': 'Civil', 'nilex-4510': 'Civil', 'nilex-4512': 'Civil', 'nilex-4516': 'Civil',
    'nilex-4535': 'Civil', 'nilex-4545': 'Civil', 'nilex-4546': 'Civil', 'nilex-4547': 'Civil',
    'nilex-4551': 'Civil', 'nilex-4552': 'Civil', 'nilex-4553': 'Civil',
    'nilex-4506e': 'Environmental', 'nilex-4508e': 'Environmental', 'nilex-4510e': 'Environmental',
    'nilex-4512e': 'Environmental', 'nilex-4516e': 'Environmental',
    'nilex-nw30': 'Civil', 'nilex-nw31': 'Civil', 'nilex-nw35': 'Civil', 'nilex-nw40': 'Civil',
    'nilex-nw45': 'Civil', 'nilex-nw60': 'Civil', 'nilex-nw70': 'Civil', 'nilex-nw80': 'Civil',
    'nilex-nw100': 'Civil', 'nilex-nw120': 'Civil', 'nilex-nw160': 'Civil',
    'nilex-landscape-fabric': 'Civil',
}

# Titan and Layfield non-woven rows already in data/nonwoven.json.
EXISTING_NW_TYPES = {
    'te-e8': 'Environmental', 'te-e10': 'Environmental', 'te-e12': 'Environmental',
    'te-e14': 'Environmental', 'te-e16': 'Environmental',
    'te-e6': 'Environmental', 'te-e7': 'Environmental', 'te-6': 'Civil',
    'te-3-1': 'Civil', 'te-4-5': 'Civil', 'te-12': 'Civil', 'te-16': 'Civil',
    'layfield-lp6es': 'Environmental', 'layfield-lp8es': 'Environmental',
    'layfield-lp10es': 'Environmental', 'layfield-lp12es': 'Environmental',
    'layfield-lp16es': 'Environmental',
    'layfield-lp6em': 'Environmental', 'layfield-lp8em': 'Environmental',
    'layfield-lp10em': 'Environmental', 'layfield-lp12em': 'Environmental',
    'layfield-lp16em': 'Environmental',
    'layfield-lp3-5': 'Civil', 'layfield-lp4-5': 'Civil', 'layfield-lp6': 'Civil',
    'layfield-lp7': 'Civil', 'layfield-lp10': 'Civil', 'layfield-lp12': 'Civil',
    'layfield-lp4': 'Civil', 'layfield-lp8': 'Civil', 'layfield-lp16': 'Civil',
}

for _item in PROPEX_NW + NILEX_NW:
    _item['type'] = NW_TYPES[_item['id']]

# Nilex woven sheets from pdfs/nilex/<grade>.pdf
N_MONO = 'Monofilament woven polypropylene. Filtration and separation.'
N_ST = 'Woven polypropylene. Stabilization and separation.'
N_HF = 'High-strength woven polypropylene. Reinforcement and stabilization.'
NILEX_W = [
    woven('nilex-1198', 'Monofilament 1198', NILEX, 'Nilex monofilament', N_MONO, 'nilex/nilex-1198.pdf', 'Rev. October 2018',
          grab_md=1624, grab_cd=890, cbr=3003, tear_md=512, tear_cd=334, aos=0.425, flow=5908, perm=2.10, uv=90),
    woven('nilex-1199', 'Monofilament 1199', NILEX, 'Nilex monofilament', N_MONO, 'nilex/nilex-1199.pdf', 'Rev. October 2018',
          grab_md=1646, grab_cd=1112, cbr=4226, tear_md=445, tear_cd=267, aos=0.212, flow=733, perm=0.28, uv=90),
    woven('nilex-2002', 'Woven 2002', NILEX, 'Nilex stabilization', N_ST, 'nilex/nilex-2002.pdf', 'Rev. October 2018',
          grab_md=890, cbr=3114, tear=334, aos=0.425, flow=163, perm=0.05),
    woven('nilex-2004', 'Woven 2004', NILEX, 'Nilex stabilization', N_ST, 'nilex/nilex-2004.pdf', 'Rev. October 2018',
          grab_md=1112, cbr=3336, tear=400, aos=0.425, flow=163, perm=0.05),
    woven('nilex-2006', 'Woven 2006', NILEX, 'Nilex stabilization', N_ST, 'nilex/nilex-2006.pdf', 'Rev. October 2018',
          grab_md=1401, cbr=4003, tear=503, aos=0.425, flow=163, perm=0.05),
    woven('nilex-2016', 'Woven 2016', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-2016.pdf', 'Rev. October 2018',
          grab_md=1424, grab_cd=1424, wide_md=39.4, wide_cd=40.9, cbr=6230,
          tear_md=556, tear_cd=556, aos=0.425, flow=2037, perm=0.70, uv=90),
    woven('nilex-2019', 'Woven 2019', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-2019.pdf', 'Rev. October 2018',
          grab_md=2003, grab_cd=1558, wide_md=52.5, wide_cd=52.5, cbr=7120,
          tear_md=801, tear_cd=623, aos=0.600, flow=1630, perm=0.52, uv=80),
    woven('nilex-2044hf', 'Woven 2044HF', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-2044hf.pdf', 'Rev. October 2018',
          grab_md=2114, grab_cd=1958, wide_md=73.0, wide_cd=75.9, cbr=9790,
          tear_md=890, tear_cd=890, aos=0.600, flow=1222, perm=0.40, uv=80),
    woven('nilex-270hp', 'Woven 270HP', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-270hp.pdf', 'Rev. October 2018',
          grab_md=1334, grab_cd=1112, wide_md=41.6, wide_cd=36.5, cbr=5115,
          tear_md=578, tear_cd=445, aos=0.600, flow=2037, perm=0.70, uv=80),
    woven('nilex-300htm', 'Woven 300HTM', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-300htm.pdf', 'Rev. October 2018',
          aos=0.425, flow=3260, perm=1.09, uv=90),
    woven('nilex-370hp', 'Woven 370HP', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-370hp.pdf', 'Rev. October 2018',
          wide_md=52.5, wide_cd=48.2, aos=0.600, flow=1630, perm=0.52, uv=80),
    woven('nilex-400htm', 'Woven 400HTM', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-400htm.pdf', 'Rev. October 2018',
          aos=0.425, flow=3260, perm=1.09, uv=90),
    woven('nilex-600htm', 'Woven 600HTM', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-600htm.pdf', 'Rev. October 2018',
          aos=0.425, flow=4074, perm=1.4, uv=90),
    woven('nilex-770hp', 'Woven 770HP', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-770hp.pdf', 'Rev. October 2018',
          wide_md=138.6, wide_cd=84.6, aos=0.60, flow=611, perm=0.23, uv=80),
    woven('nilex-770htm', 'Woven 770HTM', NILEX, 'Nilex reinforcement', N_HF, 'nilex/nilex-770htm.pdf', 'Rev. June 2019',
          wide_md=138.6, wide_cd=87.5, aos=0.60, flow=611, perm=0.23, uv=80),
    # Nilex W series woven grades (puncture test is ASTM D4833, not CBR).
    woven('nilex-w200', 'Woven W200', NILEX, 'Nilex stabilization', N_ST, 'nilex/nilex-w200.pdf', 'Nilex W datasheet',
          grab_md=889, tear=333, aos=0.300, flow=203, perm=0.05),
    woven('nilex-w300', 'Woven W300', NILEX, 'Nilex stabilization', N_ST, 'nilex/nilex-w300.pdf', 'Nilex W datasheet',
          grab_md=1330, tear=444, aos=0.425, flow=163, perm=0.05),
]

SOURCE_PDF = {
    'propex': {
        'geotex-311.pdf': 'Geotex_311.pdf',
        'geotex-351.pdf': 'Geotex_351.pdf',
        'geotex-401.pdf': 'Geotex_401.pdf',
        'geotex-451.pdf': 'Geotex_451.pdf',
        'geotex-501.pdf': 'Geotex_501.pdf',
        'geotex-601.pdf': 'Geotex_601.pdf',
        'geotex-651.pdf': 'Geotex_651.pdf',
        'geotex-701.pdf': 'Geotex_701.pdf',
        'geotex-801.pdf': 'Geotex_801.pdf',
        'geotex-861.pdf': 'Geotex_861.pdf',
        'geotex-1001.pdf': 'Geotex_1001.pdf',
        'geotex-1071.pdf': 'Geotex_1071.pdf',
        'geotex-1201.pdf': 'Geotex_1201.pdf',
        'geotex-1291.pdf': 'Geotex_1291.pdf',
        'geotex-1601.pdf': 'Geotex_1601.pdf',
        'geotex-1701.pdf': 'Geotex_1701.pdf',
        'geotex-102f.pdf': 'Geotex_102F.pdf',
        'geotex-104f.pdf': 'Geotex_104F.pdf',
        'geotex-111f.pdf': 'Geotex_111F.pdf',
        'geotex-117f.pdf': 'Geotex_117F.pdf',
        'geotex-200st.pdf': 'Geotex_200ST.pdf',
        'geotex-250st.pdf': 'Geotex_250ST.pdf',
        'geotex-315st.pdf': 'Geotex_315ST.pdf',
        'geotex-2x2hf.pdf': 'Geotex_2X2HF.pdf',
        'geotex-3x3hf.pdf': 'Geotex_3X3HF.pdf',
        'geotex-4x4hf.pdf': 'Geotex_4X4HF.pdf',
        'geotex-3x3uf.pdf': 'Geotex_3x3UF.pdf',
    },
    'nilex': {
        'nilex-4504.pdf': '4504.pdf',
        'nilex-4506e.pdf': '4506E.pdf',
        'nilex-4508e.pdf': '4508E.pdf',
        'nilex-4510.pdf': '4510.pdf',
        'nilex-4510e.pdf': '4510E.pdf',
        'nilex-4512.pdf': '4512.pdf',
        'nilex-4512e.pdf': '4512E.pdf',
        'nilex-4516.pdf': '4516.pdf',
        'nilex-4516e.pdf': '4516E.pdf',
        'nilex-4535.pdf': '4535.pdf',
        'nilex-4545.pdf': '4545.pdf',
        'nilex-4546.pdf': '4546.pdf',
        'nilex-4547.pdf': '4547.pdf',
        'nilex-4551.pdf': '4551.pdf',
        'nilex-4552.pdf': '4552.pdf',
        'nilex-4553.pdf': '4553.pdf',
        'nilex-1198.pdf': '1198.pdf',
        'nilex-1199.pdf': '1199.pdf',
        'nilex-2002.pdf': '2002.pdf',
        'nilex-2004.pdf': '2004.pdf',
        'nilex-2006.pdf': '2006.pdf',
        'nilex-2016.pdf': '2016.pdf',
        'nilex-2019.pdf': '2019.pdf',
        'nilex-2044hf.pdf': '2044HF.pdf',
        'nilex-270hp.pdf': '270HP.pdf',
        'nilex-300htm.pdf': '300HTM.pdf',
        'nilex-370hp.pdf': '370HP.pdf',
        'nilex-400htm.pdf': '400HTM.pdf',
        'nilex-600htm.pdf': '600HTM.pdf',
        'nilex-770hp.pdf': '770HP.pdf',
        'nilex-770htm.pdf': '770HTM.pdf',
        'nilex-nw30.pdf': 'terrafix/NW30Specifications.pdf',
        'nilex-nw31.pdf': 'terrafix/NW31Specifications.pdf',
        'nilex-nw35.pdf': 'terrafix/NW35Specifications.pdf',
        'nilex-nw40.pdf': 'terrafix/NW40Specifications.pdf',
        'nilex-nw45.pdf': 'terrafix/NW45Specifications.pdf',
        'nilex-nw60.pdf': 'terrafix/NW60Specifications.pdf',
        'nilex-nw70.pdf': 'terrafix/NW70Specifications.pdf',
        'nilex-nw80.pdf': 'terrafix/NW80Specifications.pdf',
        'nilex-nw100.pdf': 'terrafix/NW100Specifications.pdf',
        'nilex-nw120.pdf': 'terrafix/NW120Specifications.pdf',
        'nilex-nw160.pdf': 'terrafix/NW160Specifications.pdf',
        'nilex-landscape-fabric.pdf': 'terrafix/LandscapeFabricUpdated2004.pdf',
        'nilex-w200.pdf': 'terrafix/W200Specifications.pdf',
        'nilex-w300.pdf': 'terrafix/W300Specifications.pdf',
    },
}


def copy_assets(repo):
    for maker, mapping in SOURCE_PDF.items():
        dest = ROOT / 'datasheets' / maker
        dest.mkdir(parents=True, exist_ok=True)
        for new_name, old_name in mapping.items():
            src = repo / 'pdfs' / old_name if '/' in old_name else repo / 'pdfs' / maker / old_name
            if not src.is_file():
                raise SystemExit('Missing PDF: ' + str(src))
            compress_pdf(src, dest / new_name)

    # Propex mark: drop the #fbfbfb background path so it sits on the page colour.
    src = (repo / 'propex.svg').read_text()
    paths = re.findall(r'<path[^>]*/?>(?:</path>)?', src)
    bg = [p for p in paths if 'fill="#fbfbfb"' in p]
    if bg:
        src = src.replace(bg[0], '')
    (ROOT / 'logos' / 'propex.svg').write_text(src)
    shutil.copyfile(repo / 'nilex.svg', ROOT / 'logos' / 'nilex.svg')


def merge(path, made, new_rows):
    data = json.loads(path.read_text())
    kept = [p for p in data['products'] if p.get('manufacturer') not in made]
    if path.name == 'nonwoven.json':
        for p in kept:
            if p['id'] in EXISTING_NW_TYPES:
                p['type'] = EXISTING_NW_TYPES[p['id']]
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
        raise SystemExit('Usage: python3 tools/import_propex_nilex.py /path/to/geotextile-repo')
    repo = Path(sys.argv[1]).expanduser().resolve()
    if not (repo / 'pdfs' / 'propex').is_dir():
        raise SystemExit('No pdfs/propex folder in ' + str(repo))

    copy_assets(repo)

    w_path = ROOT / 'data' / 'woven.json'
    n_path = ROOT / 'data' / 'nonwoven.json'
    print('woven:', merge(w_path, {PROPEX, NILEX}, PROPEX_W + NILEX_W))
    print('nonwoven:', merge(n_path, {PROPEX, NILEX}, PROPEX_NW + NILEX_NW))


if __name__ == '__main__':
    main()
