/* GeoMatch finder logic. One file for all families.
   The family comes from <main id="main" data-category="woven|nonwoven|grids|ecb">. */
(function () {
  'use strict';

  var main = document.getElementById('main');
  if (!main) return;
  var category = main.dataset.category || '';
  var hasTable = !!(category && document.getElementById('rows') && document.getElementById('head-row'));
  var mobileQuery = window.matchMedia ? window.matchMedia('(max-width: 720px)') : null;

  // Units: data is kept in metric. 'us' mode changes only how values show.
  // us = multiply the metric value by this number.
  var unitSystem = 'metric';
  try {
    var unitParam = new URLSearchParams(window.location.search).get('units');
    if (unitParam === 'imperial' || unitParam === 'metric') unitSystem = unitParam;
    else if (window.localStorage && localStorage.getItem('geomatch-units') === 'imperial') unitSystem = 'imperial';
  } catch (err) { /* keep metric */ }

  var fmtCache = {};
  function fmtNumber(n, col) {
    var digits = unitSystem === 'imperial' && typeof col.usDigits === 'number' ? col.usDigits : 3;
    if (!fmtCache[digits]) fmtCache[digits] = new Intl.NumberFormat('en-US', { maximumFractionDigits: digits });
    return fmtCache[digits].format(n);
  }

  function convertValue(v, col) {
    if (typeof v !== 'number') return null;
    if (unitSystem === 'imperial' && typeof col.us === 'number') return v * col.us;
    return v;
  }

  function currentUnit(col) {
    return unitSystem === 'imperial' && col.usUnit ? col.usUnit : col.unit;
  }

  // Every numeric column in the table.
  // A column is shown if one product has a value for it.
  // Mass shows on non-woven, but only 101 of 250 products list a value; the rest show a dash.
  // Woven sheets do not list mass, so that table leaves the column out.
  var COLUMN_DEFS = [
    { key: 'mass',           info: 'mass',           label: 'Mass per unit area', unit: 'g/m²',     usUnit: 'oz/yd²',       us: 1 / 33.9057, usDigits: 2, param: 'mass',      dir: 'min', always: true, hideOn: ['woven'],
      hint: 'Weight per square metre.' },
    { key: 'thickness',      info: 'thickness',      label: 'Thickness',          unit: 'mm',       usUnit: 'mil',          us: 1 / 0.0254,  usDigits: 1, param: 'thickness', dir: 'min',
      hint: 'How thick the fabric is.' },
    { key: 'grab_tensile',   info: 'grab-tensile',   label: 'Grab tensile',       unit: 'N',        usUnit: 'lb',           us: 1 / 4.4482216, usDigits: 1, param: 'tensile',   dir: 'min', kind: 'grab',
      hint: 'Pull before a small piece tears.' },
    { key: 'wide_width',     info: 'wide-width',     label: 'Wide-width tensile', unit: 'kN/m',     usUnit: 'lb/in',        us: 5.710147,    usDigits: 1, param: 'wide',      dir: 'min', kind: 'wide',
      hint: 'Pull before a wide strip tears.' },
    { key: 'cbr_puncture',   info: 'cbr-puncture',   label: 'CBR puncture',       unit: 'N',        usUnit: 'lb',           us: 1 / 4.4482216, usDigits: 1, param: 'cbr',       dir: 'min',
      hint: 'Force to push a rod through.' },
    { key: 'trapezoid_tear', info: 'trapezoid-tear', label: 'Trapezoid tear',     unit: 'N',        usUnit: 'lb',           us: 1 / 4.4482216, usDigits: 1, param: 'tear',      dir: 'min', kind: 'tear',
      hint: 'Force to start a tear.' },
    { key: 'aos',            info: 'aos',            label: 'Pore size (AOS)',    unit: 'mm',       usUnit: 'in',           us: 1 / 25.4,    usDigits: 4, param: 'aos',       dir: 'max',
      hint: 'Size of the holes in the fabric.' },
    { key: 'water_flow',     info: 'water-flow',     label: 'Water flow',         unit: 'L/min/m²', usUnit: 'gal/min/ft²',  us: 0.264172 / 10.7639, usDigits: 2, param: 'flow',      dir: 'min',
      hint: 'Water through the fabric in a minute.' },
    { key: 'permittivity',   info: 'permittivity',   label: 'Permittivity',       unit: '1/s',      param: 'perm',      dir: 'min',
      hint: 'How easily water passes through the fabric.' }
  ];

  var els = {
    tbody: document.getElementById('rows'),
    headRow: document.getElementById('head-row'),
    filterRow: document.getElementById('filter-row'),
    shown: document.getElementById('shown'),
    total: document.getElementById('total'),
    missing: document.getElementById('missing'),
    clear: document.getElementById('clear'),
    empty: document.getElementById('empty'),
    tip: document.getElementById('tip'),
    viewer: document.getElementById('viewer'),
    viewerBody: document.getElementById('viewer-body'),
    viewerPages: document.getElementById('viewer-pages'),
    viewerFrame: document.getElementById('viewer-frame'),
    viewerClose: document.getElementById('viewer-close'),
    viewerTools: document.getElementById('viewer-tools'),
    viewerSheets: document.getElementById('viewer-sheets'),
    zoomIn: document.getElementById('zoom-in'),
    zoomOut: document.getElementById('zoom-out'),
    zoomFit: document.getElementById('zoom-fit'),
    zoomLevel: document.getElementById('zoom-level'),
    viewerExt: document.getElementById('viewer-ext'),
    viewerCount: document.getElementById('viewer-count'),
    search: document.getElementById('search-input'),
    searchNote: document.getElementById('search-note'),
    sparseNote: document.getElementById('sparse-note'),
    makerFilter: null,
    makerFilterLabel: null,
    makerFilterCount: null,
    makerDialog: null,
    makerList: null,
    makerAllBtn: null,
    makerDialogCount: null,
    productFilter: null,
    typeFilter: null,
    gridFilters: {},
    mobileFilterToggle: null,
    mobileSortKey: null,
    mobileSortDir: null
  };

  var openerLink = null;
  var viewerSheets = [];
  var viewerSheetIndex = 0;
  var viewerToken = 0;
  var drawId = 0;
  var pdfDoc = null;
  var pdfjsLib = null;
  var pdfRenderTasks = [];
  var ZOOM_STEPS = [1, 1.25, 1.5, 2, 2.5, 3];
  var viewerZoom = 1;
  var pdfBaseW = 0;
  var wheelAccum = 0;
  var wheelLockUntil = 0;
  var panDrag = null;
  var pinch = null;

  var products = [];
  var cols = [];   // column defs with an .input reference, in display order
  var others = []; // products from the other table pages, for search links
  var sortKey = '';  // column key, or 'manufacturer' / 'product'
  var sortDir = 'asc';
  var makerOptions = [];      // sorted makers for this table, with product counts
  var selectedMakers = null;  // null means every maker is selected

  var rowCache = {};
  var rowCacheUnits = '';
  var activeAnims = [];
  var hasRenderedRows = false;
  var suppressRowAnimations = false;
  var lastShownCount = null;
  var countAnims = [];
  var motionQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;

  // Every result gets a placeholder first. This keeps the page height and
  // scrollbar stable. Real rows fill in near the viewport.
  var ROW_PLACEHOLDER_H = 32.5;
  var shownRows = [];
  var rowObserver = null;
  var pendingRowSlots = [];
  var rowFillFrame = 0;
  var pendingAnimate = false;
  var pendingOldVisible = null;
  var renderTimer = 0;
  var scrollFrame = 0;
  var othersPromise = null;

  function isMobileView() {
    return mobileQuery ? mobileQuery.matches : window.innerWidth <= 720;
  }
  var lastMobileView = isMobileView();

  function prefersReducedMotion() {
    return !!(motionQuery && motionQuery.matches);
  }

  var FAMILY = {
    woven: { label: 'Woven geotextiles', url: 'woven.html', data: 'data/woven.json' },
    nonwoven: { label: 'Non-woven geotextiles', url: 'nonwoven.html', data: 'data/nonwoven.json' },
    grids: { label: 'Geogrids / Composites', url: 'geogrids.html', data: 'data/grids.json' },
    ecb: { label: 'Erosion control blankets', url: 'ecb.html', data: 'data/ecb.json' }
  };

  // Bump this one number when a data file changes.
  var DATA_VERSION = '76';

  var GRID_TEXT_DEFS = [
    { key: 'type', info: 'grid-type', label: 'Type', param: 'type', hint: 'Grid type. Woven means a woven sheet with no grid.' },
    { key: 'polymer', info: 'polymer', label: 'Polymer', param: 'polymer', hint: 'The main plastic it is made from.' }
  ];

  var GRID_COLUMN_DEFS = [
    { key: 'tensile',        info: 'tensile',        label: 'Ultimate tensile',       unit: 'kN/m', usUnit: 'lb/ft', us: 68.5218, usDigits: 0, param: 'tensile',  dir: 'min', kind: 'tensile',
      hint: 'Most pull before the grid breaks.' },
    { key: 'tensile_2',      info: 'tensile-2',      label: 'Tensile @ 2% strain',  unit: 'kN/m', usUnit: 'lb/ft', us: 68.5218, usDigits: 0, param: 't2',       dir: 'min', kind: 'tensile2',
      hint: 'Pull at 2% stretch.' },
    { key: 'tensile_5',      info: 'tensile-5',      label: 'Tensile @ 5% strain',  unit: 'kN/m', usUnit: 'lb/ft', us: 68.5218, usDigits: 0, param: 't5',       dir: 'min', kind: 'tensile5',
      hint: 'Pull at 5% stretch.' },
    { key: 'stiffness_05',   info: 'stiffness',   label: 'Radial stiffness, 0.5%', unit: 'kN/m', usUnit: 'lb/ft', us: 68.5218, usDigits: 0, param: 'stiff',  dir: 'min',
      hint: 'Load at 0.5% stretch.' },
    { key: 'aperture',       info: 'aperture',       label: 'Aperture size',         unit: 'mm',   usUnit: 'in',    us: 1 / 25.4, usDigits: 2, param: 'aperture', dir: 'min', kind: 'aperture',
      hint: 'Size of the holes in the grid.' },
    { key: 'junction_efficiency', info: 'junction-efficiency', label: 'Junction efficiency', unit: '%', param: 'junction', dir: 'min',
      hint: 'Strength kept where ribs join.' },
    { key: 'fabric_mass',    info: 'fabric-mass',    label: 'Fabric mass',           unit: 'g/m²', usUnit: 'oz/yd²', us: 1 / 33.9057, usDigits: 2, param: 'mass', dir: 'min',
      hint: 'Weight of the attached fabric.' },
    { key: 'fabric_flow',    info: 'fabric-flow',    label: 'Water flow',            unit: 'L/min/m²', usUnit: 'gal/min/ft²', us: 0.264172 / 10.7639, usDigits: 2, param: 'flow', dir: 'min',
      hint: 'Water through the attached fabric in a minute.' },
    { key: 'fabric_aos',     info: 'fabric-aos',     label: 'Fabric AOS',            unit: 'mm',   usUnit: 'in',    us: 1 / 25.4, usDigits: 3, param: 'aos', dir: 'max',
      hint: 'Size of the holes in the attached fabric.' }
  ];

  var ECB_TEXT_DEFS = [
    { key: 'type', info: 'ecb-type', label: 'Type', param: 'type', hint: 'ECB is a temporary blanket. TRM is a permanent turf reinforcement mat.' },
    { key: 'fiber', info: 'ecb-fiber', label: 'Fiber', param: 'fiber', hint: 'Main fiber or matrix in the product.' }
  ];

  var ECB_COLUMN_DEFS = [
    { key: 'mass',              info: 'ecb-mass',             label: 'Mass per unit area',   unit: 'g/m²',   usUnit: 'oz/yd²',  us: 1 / 33.9057, usDigits: 2, param: 'mass',      dir: 'min',
      hint: 'Weight per square metre.' },
    { key: 'thickness',         info: 'ecb-thickness',        label: 'Thickness',            unit: 'mm',     usUnit: 'mil',     us: 1 / 0.0254,  usDigits: 1, param: 'thickness', dir: 'min',
      hint: 'Thickness of the blanket or mat.' },
    { key: 'tensile',           info: 'ecb-tensile',          label: 'Tensile strength',     unit: 'kN/m',   usUnit: 'lb/ft',   us: 68.5218,     usDigits: 0, param: 'tensile',   dir: 'min', kind: 'tensile',
      hint: 'Pull before the blanket or mat tears. With two values, the lower one is used.' },
    { key: 'light_penetration', info: 'light-penetration',   label: 'Light penetration',    unit: '%',      param: 'light',     dir: 'max',
      hint: 'Share of light that passes through. Lower means more cover.' },
    { key: 'longevity',         info: 'longevity',           label: 'Functional life',      unit: 'months', param: 'life',      dir: 'min',
      hint: 'Longest functional life stated for a temporary blanket. Permanent mats leave it blank.' },
    { key: 'velocity_unveg',    info: 'velocity-unvegetated', label: 'Unvegetated velocity', unit: 'm/s',    usUnit: 'ft/s',    us: 3.28084,     usDigits: 1, param: 'velocity',  dir: 'min',
      hint: 'Rated flow speed before vegetation grows.' },
    { key: 'shear_unveg',       info: 'shear-unvegetated',    label: 'Unvegetated shear',    unit: 'Pa',     usUnit: 'lb/ft²',  us: 0.0208854,   usDigits: 2, param: 'shear',     dir: 'min',
      hint: 'Rated water shear stress before vegetation grows.' },
    { key: 'velocity_veg',      info: 'velocity-vegetated',   label: 'Vegetated velocity',   unit: 'm/s',    usUnit: 'ft/s',    us: 3.28084,     usDigits: 1, param: 'vvel',      dir: 'min',
      hint: 'Rated flow speed after vegetation is established.' },
    { key: 'shear_veg',         info: 'shear-vegetated',      label: 'Vegetated shear',      unit: 'Pa',     usUnit: 'lb/ft²',  us: 0.0208854,   usDigits: 2, param: 'vshear',    dir: 'min',
      hint: 'Rated shear stress after vegetation is established.' }
  ];

  var TEXT_DEFS = category === 'grids' ? GRID_TEXT_DEFS : (category === 'ecb' ? ECB_TEXT_DEFS : null);

  // Logo mark only (no wordmark). The full company name shows beside it as text.
  var MAKER_LOGOS = {
    'Titan Environmental Containment': 'logos/titan.png?v=1',
    'Advanced Drainage Systems, Inc.': 'logos/ads.png?v=2',
    'Armtec': 'logos/armtec.png?v=2',
    'Layfield Group Ltd.': 'logos/layfield.svg?v=1',
    'Propex Operating Company, LLC': 'logos/propex.png?v=1',
    'Nilex Inc.': 'logos/nilex.png?v=1',
    'Carthage Mills': 'logos/carthage.png?v=1',
    'Terrafix Geosynthetics Inc.': 'logos/terrafix.png?v=1',
    'Mirafi': 'logos/solmax.png?v=1',
    'SKAPS Industries': 'logos/skaps.png?v=1',
    'Hanes Geo Components': 'logos/hanes.png?v=1',
    'Thrace-LINQ': 'logos/thrace.png?v=1',
    'WINFAB Industrial Fabrics': 'logos/winfab.svg?v=1',
    'Solmax': 'logos/solmax.png?v=1',
    'Naue GmbH & Co. KG': 'logos/naue.png?v=1',
    'Tensar International Corporation': 'logos/tensar.png?v=1',
    'HUESKER Synthetic GmbH': 'logos/huesker.png?v=1',
    'Maccaferri': 'logos/maccaferri.png?v=1',
    'Texel Technical Materials Inc.': 'logos/texel.svg?v=5',
    'Strata': 'logos/strata.svg?v=1',
    'US Fabrics': 'logos/usfabrics.png?v=1',
    'Typar': 'logos/typar.png?v=1',
    'Tenax': 'logos/tenax.png?v=4',
    'TenCate Geosynthetics': 'logos/tencate.png?v=1',
    'BW Geotextiles': 'logos/bw.png?v=4',
    'Amanco Wavin': 'logos/amanco-wavin.png?v=4',
    'Soleno Textile': 'logos/soleno.svg?v=4',
    'Amoco Fabrics and Fibers Company': 'logos/amoco.png?v=2',
    'Hoechst Celanese': 'logos/hoechst-celanese.png?v=2',
    'Phillips Fibers': 'logos/phillips-fibers.png?v=2',
    'Fiberweb Geosynthetics': 'logos/fiberweb.png?v=2',
    'Ten Cate Nicolon': 'logos/ten-cate-nicolon.png?v=2',
    'DuPont': 'logos/dupont.png?v=2',
    'Belton Industries': 'logos/belton.png?v=2',
    'Polyfelt': 'logos/polyfelt.png?v=2',
    'Don & Low': 'logos/donlow.png?v=2',
    'Fibertex Nonwovens': 'logos/fibertex.png?v=2',
    'Terram': 'logos/terram.png?v=2',
    'Syntec': 'logos/syntec.png?v=3',
    'SRW Products': 'logos/srw.png?v=3',
    'Dalco Nonwovens, LLC': 'logos/dalco.png?v=3',
    'GSE Environmental': 'logos/gse.png?v=3',
    'Industrial Fabrics, Inc.': 'logos/indfab.png?v=3',
    'ACF Environmental': 'logos/acf.png?v=2',
    'AGRU America, Inc.': 'logos/agru.png?v=2',
    'BontexGeo': 'logos/bontexgeo.png?v=2',
    'DeWitt': 'logos/dewitt.png?v=2',
    'Edilfloor': 'logos/edilfloor.png?v=2',
    'Freudenberg Politex': 'logos/freudenberg.png?v=2',
    'Geotexan S.A.': 'logos/geotexan.png?v=2',
    'ACE Geosynthetics': 'logos/ace.png?v=2',
    'Permathene': 'logos/permathene.png?v=2',
    'BOSTD Geosynthetics': 'logos/bostd.png?v=2',
    'GeoPool': 'logos/geopool.png?v=2',
    'American Excelsior Company': 'logos/american-excelsior.png?v=2',
    'MKB Company': 'logos/mkb.png?v=2',
    'Salix River & Wetland Services Ltd.': 'logos/salix.png?v=2',
    'Profile Products LLC': 'logos/profile-products.png?v=2',
    'Enviroscape ECM': 'logos/enviroscape.png?v=2',
    'Erosion Tech': 'logos/erosion-tech.png?v=3',
    'Nedia Enterprises': 'logos/nedia.png?v=2',
    'BMP Supplies': 'logos/bmp-supplies.png?v=2',
    'ECBVerdyol': 'logos/ecbverdyol.png?v=3',
    'Kansas Erosion Products': 'logos/kansas-erosion.png?v=2',
    'US Erosion Control Products': 'logos/us-erosion.png?v=3',
    'Winter Excelsior Company': 'logos/winter-excelsior.png?v=2'
  };

  // Short labels for the focused maker column on phones.
  var MAKER_NICKS = {
    'ACE Geosynthetics': 'ACE',
    'ACF Environmental': 'ACF',
    'Advanced Drainage Systems, Inc.': 'ADS',
    'AGRU America, Inc.': 'AGRU',
    'Amanco Wavin': 'Amanco',
    'American Excelsior Company': 'AmExcelsior',
    'Amoco Fabrics and Fibers Company': 'Amoco',
    'Armtec': 'Armtec',
    'Belton Industries': 'Belton',
    'BMP Supplies': 'BMP',
    'BontexGeo': 'BontexGeo',
    'BOSTD Geosynthetics': 'BOSTD',
    'BW Geotextiles': 'BW Geo',
    'Carthage Mills': 'C.Mills',
    'Dalco Nonwovens, LLC': 'Dalco',
    'DeWitt': 'DeWitt',
    'Don & Low': 'Don & Low',
    'DuPont': 'DuPont',
    'ECBVerdyol': 'ECBVerdyol',
    'Edilfloor': 'Edilfloor',
    'Enviroscape ECM': 'Enviroscape',
    'Erosion Tech': 'ErosionTech',
    'Fibertex Nonwovens': 'Fibertex',
    'Fiberweb Geosynthetics': 'Fiberweb',
    'Freudenberg Politex': 'Freudenberg',
    'GeoPool': 'GeoPool',
    'Geotexan S.A.': 'Geotexan',
    'GSE Environmental': 'GSE',
    'Hanes Geo Components': 'Hanes Geo',
    'Hoechst Celanese': 'Hoechst',
    'HUESKER Synthetic GmbH': 'Huesker',
    'Industrial Fabrics, Inc.': 'Ind.Fabrics',
    'Kansas Erosion Products': 'Kansas ECP',
    'Layfield Group Ltd.': 'Layfield',
    'Maccaferri': 'Maccaferri',
    'Mirafi': 'Mirafi',
    'MKB Company': 'MKB',
    'Naue GmbH & Co. KG': 'Naue',
    'Nedia Enterprises': 'Nedia',
    'Nilex Inc.': 'Nilex',
    'Permathene': 'Permathene',
    'Phillips Fibers': 'Phillips',
    'Polyfelt': 'Polyfelt',
    'Profile Products LLC': 'Profile',
    'Propex Operating Company, LLC': 'Propex',
    'Salix River & Wetland Services Ltd.': 'Salix',
    'SKAPS Industries': 'Skaps',
    'Soleno Textile': 'Soleno',
    'Solmax': 'Solmax',
    'SRW Products': 'SRW',
    'Strata': 'Strata',
    'Syntec': 'Syntec',
    'Ten Cate Nicolon': 'Nicolon',
    'Tenax': 'Tenax',
    'TenCate Geosynthetics': 'TenCate',
    'Tensar International Corporation': 'Tensar',
    'Terrafix Geosynthetics Inc.': 'Terrafix',
    'Terram': 'Terram',
    'Texel Technical Materials Inc.': 'Texel',
    'Thrace-LINQ': 'Thrace-LINQ',
    'Titan Environmental Containment': 'Titan',
    'Typar': 'Typar',
    'US Erosion Control Products': 'US Erosion',
    'US Fabrics': 'US Fabrics',
    'WINFAB Industrial Fabrics': 'Winfab',
    'Winter Excelsior Company': 'Winter Exc.'
  };

  function esc(text) {
    return String(text == null ? '' : text)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function lowerOf(a, b) {
    var vals = [];
    if (typeof a === 'number') vals.push(a);
    if (typeof b === 'number') vals.push(b);
    return vals.length ? Math.min.apply(null, vals) : null;
  }

  // Number used to test a limit. Two-way specs use the lower direction.
  function filterValue(product, col) {
    var s = product.specs || {};
    if (col.kind === 'grab') return lowerOf(s.grab_tensile_md, s.grab_tensile_cd);
    if (col.kind === 'wide') return lowerOf(s.wide_width_md, s.wide_width_cd);
    if (col.kind === 'tensile') return lowerOf(s.tensile_md, s.tensile_cd);
    if (col.kind === 'tensile2') return lowerOf(s.tensile_2_md, s.tensile_2_cd);
    if (col.kind === 'tensile5') return lowerOf(s.tensile_5_md, s.tensile_5_cd);
    if (col.kind === 'aperture') return lowerOf(s.aperture_md, s.aperture_cd);
    if (col.kind === 'tear') {
      var t = lowerOf(s.trapezoid_tear_md, s.trapezoid_tear_cd);
      return t != null ? t : (typeof s.trapezoid_tear === 'number' ? s.trapezoid_tear : null);
    }
    return typeof s[col.key] === 'number' ? s[col.key] : null;
  }

  function formatPair(a, b, col) {
    var A = convertValue(a, col);
    var B = convertValue(b, col);
    var hasA = typeof A === 'number';
    var hasB = typeof B === 'number';
    if (!hasA && !hasB) return null;
    if (!hasB || (hasA && A === B)) return fmtNumber(hasA ? A : B, col);
    return fmtNumber(A, col) + ' × ' + fmtNumber(B, col);
  }

  // Text for a cell. Null when the datasheet has no value.
  function cellText(product, col) {
    var s = product.specs || {};
    if (col.kind === 'grab') return formatPair(s.grab_tensile_md, s.grab_tensile_cd, col);
    if (col.kind === 'wide') return formatPair(s.wide_width_md, s.wide_width_cd, col);
    if (col.kind === 'tensile') return formatPair(s.tensile_md, s.tensile_cd, col);
    if (col.kind === 'tensile2') return formatPair(s.tensile_2_md, s.tensile_2_cd, col);
    if (col.kind === 'tensile5') return formatPair(s.tensile_5_md, s.tensile_5_cd, col);
    if (col.kind === 'aperture') return formatPair(s.aperture_md, s.aperture_cd, col);
    if (col.kind === 'tear') {
      var pair = formatPair(s.trapezoid_tear_md, s.trapezoid_tear_cd, col);
      if (pair != null) return pair;
    }
    var v = convertValue(s[col.key], col);
    return typeof v === 'number' ? fmtNumber(v, col) : null;
  }

  function buildColumns() {
    var defs = category === 'grids' ? GRID_COLUMN_DEFS : (category === 'ecb' ? ECB_COLUMN_DEFS : COLUMN_DEFS);
    cols = defs.filter(function (def) {
      if (def.hideOn && def.hideOn.indexOf(category) !== -1) return false;
      return def.always || products.some(function (p) { return filterValue(p, def) != null; });
    }).map(function (def) {
      var col = {};
      Object.keys(def).forEach(function (k) { col[k] = def[k]; });
      col.count = products.filter(function (p) { return filterValue(p, col) != null; }).length;
      col.sparse = products.length > 0 && col.count < products.length / 2;
      return col;
    });
    buildMakerOptions();
  }

  function buildMakerOptions() {
    var counts = Object.create(null);
    products.forEach(function (p) {
      var name = p.manufacturer || '';
      if (!name) return;
      counts[name] = (counts[name] || 0) + 1;
    });
    makerOptions = Object.keys(counts).sort(function (a, b) {
      return a.localeCompare(b, undefined, { sensitivity: 'base' });
    }).map(function (name) {
      return { name: name, count: counts[name], logo: MAKER_LOGOS[name] || '' };
    });
  }

  function selectedMakerCount() {
    if (selectedMakers === null) return makerOptions.length;
    return Object.keys(selectedMakers).length;
  }

  function makerFilterActive() {
    return selectedMakers !== null && selectedMakerCount() < makerOptions.length;
  }

  function isMakerSelected(name) {
    return selectedMakers === null || selectedMakers[name] === true;
  }

  function ensureMakerDialog() {
    if (els.makerDialog) return;
    var dialog = document.createElement('dialog');
    dialog.className = 'maker-dialog';
    dialog.id = 'maker-dialog';
    dialog.setAttribute('aria-labelledby', 'maker-dialog-title');
    dialog.innerHTML =
      '<div class="maker-dialog-head">' +
        '<h2 class="maker-dialog-title" id="maker-dialog-title">Manufacturers</h2>' +
        '<button type="button" class="maker-dialog-close" id="maker-dialog-close" aria-label="Close manufacturer list">×</button>' +
      '</div>' +
      '<div class="maker-dialog-tools">' +
        '<button type="button" class="maker-all-btn" id="maker-all-btn">Deselect all</button>' +
        '<span class="maker-dialog-count" id="maker-dialog-count" role="status" aria-live="polite"></span>' +
      '</div>' +
      '<div class="maker-list" id="maker-list" role="group" aria-label="Choose manufacturers"></div>';
    document.body.appendChild(dialog);
    els.makerDialog = dialog;
    els.makerList = document.getElementById('maker-list');
    els.makerAllBtn = document.getElementById('maker-all-btn');
    els.makerDialogCount = document.getElementById('maker-dialog-count');
    document.getElementById('maker-dialog-close').addEventListener('click', closeMakerDialog);
    els.makerAllBtn.addEventListener('click', function () {
      selectedMakers = selectedMakers === null ? Object.create(null) : null;
      syncMakerControls();
      scheduleRender();
    });
    els.makerList.addEventListener('change', function (e) {
      var input = e.target;
      if (!input || input.type !== 'checkbox' || !input.dataset.maker) return;
      setMakerSelected(input.dataset.maker, input.checked);
    });
    dialog.addEventListener('click', function (e) {
      if (e.target === dialog) closeMakerDialog();
    });
    dialog.addEventListener('close', function () {
      document.body.classList.remove('maker-open');
      if (els.makerFilter) els.makerFilter.setAttribute('aria-expanded', 'false');
    });
  }

  function buildMakerList() {
    if (!els.makerList) return;
    els.makerList.innerHTML = makerOptions.map(function (opt) {
      var logo = opt.logo
        ? '<img class="maker-logo maker-option-logo" src="' + esc(opt.logo) + '" alt="" loading="lazy" decoding="async">'
        : '';
      return '<label class="maker-option">' +
        '<input type="checkbox" data-maker="' + esc(opt.name) + '">' +
        logo +
        '<span class="maker-option-name">' + esc(opt.name) + '</span>' +
        '<span class="maker-option-count" aria-label="' + opt.count + ' products">' + opt.count + '</span>' +
        '</label>';
    }).join('');
  }

  function setMakerSelected(name, on) {
    if (on) {
      if (selectedMakers === null) return;
      selectedMakers[name] = true;
      if (Object.keys(selectedMakers).length === makerOptions.length) selectedMakers = null;
    } else {
      if (selectedMakers === null) {
        selectedMakers = Object.create(null);
        makerOptions.forEach(function (opt) { selectedMakers[opt.name] = true; });
      }
      delete selectedMakers[name];
    }
    syncMakerControls();
    scheduleRender();
  }

  function syncMakerControls() {
    var total = makerOptions.length;
    var count = selectedMakerCount();
    var allSelected = selectedMakers === null || (total > 0 && count === total);
    if (els.makerList) {
      var boxes = els.makerList.querySelectorAll('input[data-maker]');
      for (var i = 0; i < boxes.length; i++) {
        boxes[i].checked = isMakerSelected(boxes[i].dataset.maker);
      }
    }
    if (els.makerAllBtn) {
      els.makerAllBtn.textContent = allSelected ? 'Deselect all' : 'Select all';
    }
    if (els.makerDialogCount) {
      els.makerDialogCount.textContent = count + ' of ' + total + ' selected';
    }
    if (els.makerFilterLabel) {
      var label;
      if (allSelected) label = 'All makers';
      else if (count === 0) label = 'No makers selected';
      else if (count === 1) label = Object.keys(selectedMakers)[0];
      else label = count + ' makers';
      els.makerFilterLabel.textContent = label;
      if (els.makerFilter) els.makerFilter.title = allSelected ? 'Filter by manufacturer' : label;
    }
    if (els.makerFilterCount) {
      els.makerFilterCount.textContent = allSelected ? String(total) : count + '/' + total;
    }
    if (els.makerFilter) {
      els.makerFilter.classList.toggle('has-selection', !allSelected);
    }
  }

  function openMakerDialog() {
    if (!els.makerDialog) return;
    syncMakerControls();
    if (typeof els.makerDialog.showModal === 'function') {
      if (!els.makerDialog.open) els.makerDialog.showModal();
    } else {
      els.makerDialog.setAttribute('open', '');
    }
    document.body.classList.add('maker-open');
    if (els.makerFilter) els.makerFilter.setAttribute('aria-expanded', 'true');
  }

  function closeMakerDialog() {
    if (!els.makerDialog) return;
    if (typeof els.makerDialog.close === 'function') els.makerDialog.close();
    else els.makerDialog.removeAttribute('open');
    document.body.classList.remove('maker-open');
    if (els.makerFilter) els.makerFilter.setAttribute('aria-expanded', 'false');
  }

  function renderHead() {
    var countNoun = category === 'grids' ? 'geogrids shown' : (category === 'ecb' ? 'blankets & mats shown' : 'fabrics shown');
    var head = '<th scope="col" tabindex="0" data-sort="manufacturer">' +
               '<span class="th-count" aria-hidden="true"><strong id="shown-inline">–</strong>' +
               '<span> / <span id="total-inline">–</span></span> ' +
               '<span class="count-label">' + countNoun + '</span></span>' +
               'Manufacturer<span class="sort-mark" aria-hidden="true"></span></th>' +
               '<th scope="col" tabindex="0" data-sort="product">Product<span class="sort-mark" aria-hidden="true"></span></th>';
    var filters = '<th data-label="Manufacturer"><button type="button" class="maker-picker" id="maker-filter" aria-haspopup="dialog" aria-expanded="false" aria-label="Filter by manufacturer">' +
                  '<span class="maker-picker-label" id="maker-picker-label">All makers</span>' +
                  '<span class="maker-picker-count" id="maker-picker-count"></span></button></th>' +
                  '<th data-label="Product"><input class="col-filter col-text" id="product-filter" type="search" placeholder="filter product"' +
                  ' aria-label="Filter by product name" autocomplete="off"></th>';

    if (category === 'nonwoven') {
      head += '<th scope="col" class="col-type" tabindex="0" data-sort="type" data-tip="Enviro grades list weight and thickness.">Type<a class="th-info" href="properties.html#nonwoven-type" aria-label="About type">i</a><span class="sort-mark" aria-hidden="true"></span></th>';
      filters += '<th class="col-type" data-label="Type"><select class="col-filter col-select" id="type-filter" aria-label="Filter by type">' +
                 '<option value="">All</option><option value="civil">Civil</option>' +
                 '<option value="environmental">Enviro</option></select></th>';
    }

    var textDefs = TEXT_DEFS;
    if (textDefs) {
      textDefs.forEach(function (def) {
        var opts = [];
        products.forEach(function (p) {
          var v = p[def.key];
          if (v && opts.indexOf(v) === -1) opts.push(v);
        });
        opts.sort();
        head += '<th scope="col" class="col-type" tabindex="0" data-sort="' + esc(def.key) + '" data-tip="' + esc(def.hint) + '">' +
                esc(def.label) + '<a class="th-info" href="properties.html#' + esc(def.info) + '" aria-label="About ' + esc(def.label) + '">i</a>' +
                '<span class="sort-mark" aria-hidden="true"></span></th>';
        filters += '<th class="col-type" data-label="' + esc(def.label) + '"><select class="col-filter col-select" data-key="' + esc(def.key) +
                   '" aria-label="Filter by ' + esc(def.label) + '">' +
                   '<option value="">All</option>' +
                   opts.map(function (o) { return '<option value="' + esc(o) + '">' + esc(o) + '</option>'; }).join('') +
                   '</select></th>';
      });
    }

    cols.forEach(function (col) {
      var tip = col.hint;
      head += '<th scope="col" tabindex="0" data-sort="' + esc(col.key) + '" data-tip="' + esc(tip) + '">' +
              '<span class="th-label">' + esc(col.label) + '</span>' +
              (col.sparse ? '<span class="th-sparse-mark" aria-hidden="true">*</span>' : '') +
              '<a class="th-info" href="properties.html#' + esc(col.info) + '" aria-label="About ' + esc(col.label) + '">i</a>' +
              '<span class="sort-mark" aria-hidden="true"></span>' +
              '<span class="th-unit">' + esc(currentUnit(col)) + '</span>' +
              '<span class="visually-hidden">. ' + esc(tip) + '</span></th>';
      filters += '<th data-label="' + esc(col.label) + '"><input class="col-filter" type="number" inputmode="decimal" min="0" step="any"' +
                 ' placeholder="' + (col.dir === 'max' ? 'max' : 'min') + '"' +
                 ' aria-label="' + esc(col.label + ', ' + (col.dir === 'max' ? 'at most' : 'at least') + ', ' + currentUnit(col)) + '"></th>';
    });

    els.headRow.innerHTML = head;
    els.filterRow.innerHTML = filters;
    els.shownInline = document.getElementById('shown-inline');
    els.totalInline = document.getElementById('total-inline');

    if (els.sparseNote) {
      els.sparseNote.hidden = !cols.some(function (col) { return col.sparse; });
    }

    els.makerFilter = document.getElementById('maker-filter');
    els.makerFilterLabel = document.getElementById('maker-picker-label');
    els.makerFilterCount = document.getElementById('maker-picker-count');
    if (els.makerFilter) els.makerFilter.addEventListener('click', openMakerDialog);
    ensureMakerDialog();
    buildMakerList();
    els.productFilter = document.getElementById('product-filter');
    els.typeFilter = document.getElementById('type-filter');
    els.gridFilters = {};
    if (textDefs) {
      var selects = els.filterRow.querySelectorAll('select.col-select[data-key]');
      for (var gi = 0; gi < selects.length; gi++) {
        els.gridFilters[selects[gi].dataset.key] = selects[gi];
      }
    }

    // The numeric boxes are built in column order, so the index gives the match.
    var inputs = els.filterRow.querySelectorAll('input.col-filter:not(.col-text)');
    var units = els.headRow.querySelectorAll('.th-unit');
    cols.forEach(function (col, i) {
      col.input = inputs[i];
      col.unitEl = units[i];
    });

    populateMobileSort();
    updateSortMarks();
    syncMakerControls();
    updateSticky();
  }

  function isSortable(key) {
    if (key === 'manufacturer' || key === 'product') return true;
    if (key === 'type' && category === 'nonwoven') return true;
    if (TEXT_DEFS) {
      for (var ti = 0; ti < TEXT_DEFS.length; ti++) {
        if (TEXT_DEFS[ti].key === key) return true;
      }
    }
    return cols.some(function (c) { return c.key === key; });
  }

  function populateMobileSort() {
    if (!els.mobileSortKey) return;
    var items = [
      { key: '', label: 'Default order' },
      { key: 'manufacturer', label: 'Manufacturer' },
      { key: 'product', label: 'Product' }
    ];
    if (category === 'nonwoven') items.push({ key: 'type', label: 'Type' });
    if (TEXT_DEFS) {
      TEXT_DEFS.forEach(function (def) { items.push({ key: def.key, label: def.label }); });
    }
    cols.forEach(function (col) { items.push({ key: col.key, label: col.label }); });
    els.mobileSortKey.innerHTML = items.map(function (item) {
      return '<option value="' + esc(item.key) + '">' + esc(item.label) + '</option>';
    }).join('');
  }

  function syncMobileSort() {
    if (!els.mobileSortKey || !els.mobileSortDir) return;
    els.mobileSortKey.value = sortKey || '';
    var desc = sortDir === 'desc';
    els.mobileSortDir.textContent = desc ? '↓' : '↑';
    els.mobileSortDir.disabled = !sortKey;
    els.mobileSortDir.setAttribute('aria-label', desc ? 'Sort descending. Click for ascending.' : 'Sort ascending. Click for descending.');
    els.mobileSortDir.title = desc ? 'Descending' : 'Ascending';
  }

  function updateSortMarks() {
    var ths = els.headRow.querySelectorAll('th[data-sort]');
    for (var i = 0; i < ths.length; i++) {
      var th = ths[i];
      var active = th.dataset.sort === sortKey;
      var mark = th.querySelector('.sort-mark');
      th.classList.toggle('sorted', active);
      if (active) {
        th.setAttribute('aria-sort', sortDir === 'desc' ? 'descending' : 'ascending');
        if (mark) {
          mark.textContent = sortDir === 'desc' ? '↓' : '↑';
          mark.classList.remove('off');
        }
      } else {
        th.removeAttribute('aria-sort');
        if (mark) {
          mark.textContent = '↕';
          mark.classList.add('off');
        }
      }
    }
    syncMobileSort();
  }

  function sortValue(product, key) {
    if (key === 'manufacturer') return (product.manufacturer || '').toLowerCase();
    if (key === 'product') return (product.name || '').toLowerCase();
    if (key === 'type') return (product.type || '').toLowerCase();
    if (TEXT_DEFS) {
      for (var ti = 0; ti < TEXT_DEFS.length; ti++) {
        if (TEXT_DEFS[ti].key === key) return String(product[key] || '').toLowerCase();
      }
    }
    for (var i = 0; i < cols.length; i++) {
      if (cols[i].key === key) return filterValue(product, cols[i]);
    }
    return null;
  }

  function sortShown(list) {
    if (!sortKey) return list;
    var key = sortKey;
    var pairs = list.map(function (p) {
      return { p: p, v: sortValue(p, key), name: p.name || '' };
    });
    pairs.sort(function (a, b) {
      var av = a.v, bv = b.v;
      var aMiss = av == null || av === '';
      var bMiss = bv == null || bv === '';
      if (aMiss && bMiss) return 0;
      if (aMiss) return 1;   // empty cells stay at the bottom
      if (bMiss) return -1;
      var cmp = typeof av === 'string' ? av.localeCompare(bv) : av - bv;
      if (cmp === 0) cmp = a.name.localeCompare(b.name);
      return sortDir === 'desc' ? -cmp : cmp;
    });
    return pairs.map(function (x) { return x.p; });
  }

  function toggleSort(key) {
    if (!isSortable(key)) return;
    if (sortKey !== key) {
      sortKey = key;
      sortDir = 'asc';
    } else if (sortDir === 'asc') {
      sortDir = 'desc';
    } else {
      sortKey = '';
      sortDir = 'asc';
    }
    updateSortMarks();
    render();
  }

  function wireSort() {
    els.headRow.addEventListener('click', function (e) {
      if (e.target.closest('a')) return;
      var th = e.target.closest('th[data-sort]');
      if (th) toggleSort(th.dataset.sort);
    });
    els.headRow.addEventListener('keydown', function (e) {
      if (e.target.closest('a')) return;
      if (e.key !== 'Enter' && e.key !== ' ') return;
      var th = e.target.closest('th[data-sort]');
      if (!th) return;
      e.preventDefault();
      toggleSort(th.dataset.sort);
    });
  }

  var finderTop = document.querySelector('.finder-top');
  var siteHead = document.querySelector('.site-head');
  var titleOffset = 0;

  // Shrink the title to one line when it reaches the top bar, without moving the table.
  function updateTitleStuck() {
    if (!finderTop) return;
    var active = window.innerWidth > 720;
    var headerH = siteHead ? siteHead.getBoundingClientRect().height : 0;
    var stuck = active && window.scrollY >= titleOffset - headerH - 0.5;
    if (stuck === finderTop.classList.contains('is-stuck')) return;
    if (stuck) {
      var fullH = finderTop.getBoundingClientRect().height;
      var baseMargin = parseFloat(getComputedStyle(finderTop).marginBottom) || 0;
      finderTop.classList.add('is-stuck');
      var compactH = finderTop.getBoundingClientRect().height;
      finderTop.style.marginBottom = Math.max(0, fullH - compactH + baseMargin) + 'px';
    } else {
      finderTop.classList.remove('is-stuck');
      finderTop.style.marginBottom = '';
    }
    updateSticky();
  }

  var stackSizes = { headerH: 0, titleH: 0, barH: 0, noteH: 0, toolsH: 0 };

  // Record the heights of the sticky top stack so each row sits flush below the last.
  function updateStackVars() {
    stackSizes.headerH = siteHead ? siteHead.getBoundingClientRect().height : 0;
    stackSizes.titleH = finderTop ? finderTop.getBoundingClientRect().height : 0;
    stackSizes.barH = 0;
    stackSizes.noteH = 0;
    stackSizes.toolsH = 0;
    var bar = document.querySelector('.matrix-bar');
    if (bar) stackSizes.barH = bar.getBoundingClientRect().height;
    if (els.searchNote && !els.searchNote.hidden) {
      stackSizes.noteH = els.searchNote.getBoundingClientRect().height;
    }
    var tools = document.querySelector('.mobile-tools');
    if (tools && isMobileView()) stackSizes.toolsH = tools.getBoundingClientRect().height;
    var rootStyle = document.documentElement.style;
    rootStyle.setProperty('--header-h', stackSizes.headerH + 'px');
    rootStyle.setProperty('--title-h', stackSizes.titleH + 'px');
    rootStyle.setProperty('--bar-h', stackSizes.barH + 'px');
    rootStyle.setProperty('--note-h', stackSizes.noteH + 'px');
    rootStyle.setProperty('--tools-h', stackSizes.toolsH + 'px');
    return stackSizes;
  }

  // Keep the top bar, title, count bar, search note, column names and filter row stacked when the page scrolls.
  function updateSticky() {
    updateStackVars();
    var h = els.headRow.getBoundingClientRect().height;
    if (h > 0) document.documentElement.style.setProperty('--filter-top', h + 'px');
    var main = document.querySelector('main.finder');
    if (main) {
      titleOffset = main.getBoundingClientRect().top + window.scrollY +
        (parseFloat(getComputedStyle(main).paddingTop) || 0);
    }
    updateTableFit();
    updateHeadShadow();
  }

  // Add a soft shadow under the sticky column names once the table scrolls under them.
  function updateHeadShadow() {
    var wrap = document.querySelector('.matrix-wrap');
    if (!wrap || !els.filterRow) return;
    var cell = els.filterRow.querySelector('th');
    if (!cell || cell.getBoundingClientRect().width === 0) {
      if (wrap.classList.contains('is-head-stuck')) wrap.classList.remove('is-head-stuck');
      return;
    }
    var headH = els.headRow ? els.headRow.getBoundingClientRect().height : 0;
    var lineTop = stackSizes.headerH + stackSizes.titleH + stackSizes.barH + stackSizes.noteH + headH;
    var cellRect = cell.getBoundingClientRect();
    var wrapRect = wrap.getBoundingClientRect();
    var stuck = cellRect.top <= lineTop + 1 && wrapRect.bottom > lineTop + cellRect.height + 1;
    if (stuck !== wrap.classList.contains('is-head-stuck')) {
      wrap.classList.toggle('is-head-stuck', stuck);
    }
  }

  // On phones the sideways-scrolling table wrapper stops CSS sticky headers
  // from sticking to the page. Shift the header row with a transform instead.
  // Measure the table once when layout changes, then read only scrollY while scrolling.
  var mobileHeadGeom = null;

  function measureMobileHead() {
    var wrap = document.querySelector('.matrix-wrap');
    mobileHeadGeom = null;
    if (!wrap || !els.headRow || !isMobileView() || wrap.classList.contains('show-filters')) return;
    var scrollY = window.pageYOffset || document.documentElement.scrollTop || 0;
    var wrapRect = wrap.getBoundingClientRect();
    mobileHeadGeom = {
      stickTop: stackSizes.headerH + stackSizes.titleH + stackSizes.barH + stackSizes.noteH + stackSizes.toolsH,
      wrapTop: wrapRect.top + scrollY,
      wrapHeight: wrapRect.height,
      headH: els.headRow.getBoundingClientRect().height
    };
  }

  function updateMobileHead() {
    var wrap = document.querySelector('.matrix-wrap');
    if (!wrap || !els.headRow) return;
    if (!isMobileView() || wrap.classList.contains('show-filters') || !mobileHeadGeom) {
      els.headRow.style.removeProperty('--mobile-head-top');
      return;
    }
    var scrollY = window.pageYOffset || document.documentElement.scrollTop || 0;
    var wrapTop = mobileHeadGeom.wrapTop - scrollY;
    var stickTop = mobileHeadGeom.stickTop;
    if (wrapTop < stickTop && wrapTop + mobileHeadGeom.wrapHeight > stickTop + mobileHeadGeom.headH) {
      els.headRow.style.setProperty('--mobile-head-top', (stickTop - wrapTop) + 'px');
    } else {
      els.headRow.style.removeProperty('--mobile-head-top');
    }
  }

  // Turn on sideways scrolling only when the table is wider than its box,
  // and record the maker column width so both sticky columns line up.
  function updateTableFit() {
    var wrap = document.querySelector('.matrix-wrap');
    if (!wrap) return;
    updateStackVars();
    var table = wrap.querySelector('.matrix');
    var first = table ? table.querySelector('thead tr:first-child th:nth-child(1)') : null;
    if (first && first.getBoundingClientRect().width > 0) {
      table.style.setProperty('--maker-col-w', first.getBoundingClientRect().width + 'px');
      wrap.classList.toggle('is-scroll', table.getBoundingClientRect().width > wrap.clientWidth + 1);
    }
    var canScroll = wrap.classList.contains('is-scroll');
    if (els.scrollHint) {
      els.scrollHint.hidden = !(canScroll && isMobileView() && !wrap.classList.contains('show-filters'));
      if (els.scrollHint.hidden) els.scrollHint.classList.remove('is-hidden');
    }
    measureMobileHead();
    updateMobileHead();
  }

  function raf(fn) {
    return window.requestAnimationFrame ? window.requestAnimationFrame(fn) : setTimeout(fn, 16);
  }

  // Scroll events can fire many times per frame. Measure the sticky header once per frame.
  function onScroll() {
    if (scrollFrame) return;
    scrollFrame = raf(function () {
      scrollFrame = 0;
      if (isMobileView()) {
        updateMobileHead();
        fillVisibleRowSlots();
        return;
      }
      updateTitleStuck();
      updateHeadShadow();
      fillVisibleRowSlots();
    });
  }

  // All boxes with a number in them.
  function activeFilters() {
    var active = [];
    cols.forEach(function (col) {
      var raw = col.input.value.trim();
      if (raw === '') return;
      var n = Number(raw);
      if (!Number.isFinite(n)) return;
      // A limit typed in US units is turned into metric for the test.
      var metric = unitSystem === 'imperial' && typeof col.us === 'number' ? n / col.us : n;
      active.push({ col: col, value: metric });
    });
    return active;
  }

  // 'ok'      = meets every limit
  // 'fail'    = breaks at least one limit
  // 'missing' = no value for a limit, so it cannot be checked
  function check(product, active) {
    var missing = false;
    for (var i = 0; i < active.length; i++) {
      var col = active[i].col;
      var v = filterValue(product, col);
      if (v == null) { missing = true; continue; }
      var limit = active[i].value;
      if (col.dir === 'min' ? v < limit : v > limit) return 'fail';
    }
    return missing ? 'missing' : 'ok';
  }

  function productLinkHtml(product) {
    if (product.viewer_url) {
      var href = product.viewer_url;
      var isPdf = /\.pdf(\?.*)?$/i.test(href);
      var kind = isPdf ? 'Datasheet' : 'Spec page';
      var makerText = product.manufacturer ? ' by ' + product.manufacturer : '';
      var title = product.manufacturer + ' · ' + (product.source_date || '') + ' · ' + kind;
      var altAttr = product.legacy_url
        ? ' data-alt-url="' + esc(product.legacy_url) + '"'
        : '';
      return '<a class="prod-link" href="' + esc(href) + '" target="_blank" rel="noopener"' +
             ' data-name="' + esc(product.name + makerText) + '"' +
             ' data-maker="' + esc(product.manufacturer || '') + '"' +
             ' data-kind="' + kind + '"' + altAttr + ' aria-haspopup="dialog"' +
             ' aria-label="' + esc(product.name + makerText + ' (' + kind + ')') + '"' +
             ' title="' + esc(title) + '">' + esc(product.name) + '</a>';
    }
    return '<span class="prod-name">' + esc(product.name) + '</span>';
  }

  function productCell(product) {
    return '<td class="prod">' + productLinkHtml(product) + '</td>';
  }

  function rowHtml(product) {
    var cells = cols.map(function (col) {
      var text = cellText(product, col);
      return text == null
        ? '<td class="na" aria-label="Not listed">—</td>'
        : '<td>' + esc(text) + '</td>';
    }).join('');
    var maker;
    if (product.manufacturer) {
      var logo = MAKER_LOGOS[product.manufacturer];
      var mark = logo
        ? '<img class="maker-logo" src="' + esc(logo) + '" alt="" loading="lazy" decoding="async">'
        : '';
      var nick = MAKER_NICKS[product.manufacturer] || product.manufacturer;
      maker = '<td class="maker"><span class="maker-inner">' + mark +
              '<span class="maker-full">' + esc(product.manufacturer) + '</span>' +
              '<span class="maker-nick">' + esc(nick) + '</span></span></td>';
    } else {
      maker = '<td class="maker na">—</td>';
    }
    var typeCell = '';
    if (category === 'nonwoven') {
      typeCell = '<td class="type">' + esc(product.type === 'Environmental' ? 'Enviro' : (product.type || '—')) + '</td>';
    } else if (TEXT_DEFS) {
      typeCell = TEXT_DEFS.map(function (def) {
        return '<td class="type">' + esc(product[def.key] || '—') + '</td>';
      }).join('');
    }
    return '<tr data-id="' + esc(rowKey(product)) + '">' + maker + productCell(product) + typeCell + cells + '</tr>';
  }

  function rowKey(product) {
    return String(product.id != null ? product.id : (product.manufacturer || '') + '|' + (product.name || ''));
  }

  function clearRowEffects() {
    var list = activeAnims;
    activeAnims = [];
    list.forEach(function (anim) {
      try { anim.cancel(); } catch (err) {}
    });
    var ghosts = document.querySelectorAll('.row-ghost');
    for (var i = 0; i < ghosts.length; i++) ghosts[i].remove();
  }

  function trackAnim(anim, ghost) {
    activeAnims.push(anim);
    function done() {
      var i = activeAnims.indexOf(anim);
      if (i !== -1) activeAnims.splice(i, 1);
      if (ghost && ghost.parentNode) ghost.parentNode.removeChild(ghost);
      anim.onfinish = null;
      anim.oncancel = null;
    }
    anim.onfinish = done;
    anim.oncancel = done;
  }

  function resetRowCache() {
    rowCache = {};
    rowCacheUnits = unitSystem;
    clearRowEffects();
  }

  function rowsFor(shown) {
    if (rowCacheUnits !== unitSystem) {
      rowCache = {};
      rowCacheUnits = unitSystem;
    }
    var missing = [];
    var i;
    for (i = 0; i < shown.length; i++) {
      if (!rowCache[rowKey(shown[i])]) missing.push(shown[i]);
    }
    if (missing.length) {
      var temp = document.createElement('tbody');
      temp.innerHTML = missing.map(rowHtml).join('');
      var built = temp.children;
      for (i = 0; i < built.length; i++) {
        rowCache[rowKey(missing[i])] = built[i];
      }
    }
    var rows = new Array(shown.length);
    for (i = 0; i < shown.length; i++) rows[i] = rowCache[rowKey(shown[i])];
    return rows;
  }

  function disconnectRowObserver() {
    if (rowObserver) {
      rowObserver.disconnect();
      rowObserver = null;
    }
    pendingRowSlots = [];
    if (rowFillFrame) {
      if (window.cancelAnimationFrame) cancelAnimationFrame(rowFillFrame);
      else clearTimeout(rowFillFrame);
      rowFillFrame = 0;
    }
  }

  function queueRowSlots(ids) {
    for (var i = 0; i < ids.length; i++) {
      if (pendingRowSlots.indexOf(ids[i]) === -1) pendingRowSlots.push(ids[i]);
    }
    if (rowFillFrame || !pendingRowSlots.length) return;
    rowFillFrame = raf(function () {
      rowFillFrame = 0;
      var batch = pendingRowSlots;
      pendingRowSlots = [];
      fillRowSlots(batch);
    });
  }

  // Fill placeholder rows that sit near the window. The row observer can miss
  // them when the table is scrolled sideways or a filter panel closes.
  function fillVisibleRowSlots() {
    if (!els.tbody) return;
    var slots = els.tbody.querySelectorAll('.row-placeholder');
    if (!slots.length) return;
    var viewportH = window.innerHeight || document.documentElement.clientHeight;
    var ids = [];
    for (var i = 0; i < slots.length; i++) {
      var rect = slots[i].getBoundingClientRect();
      if (rect.top > viewportH + 600) break;
      if (rect.height > 0 && rect.bottom >= -600) {
        ids.push(Number(slots[i].dataset.slot));
      }
    }
    if (ids.length) queueRowSlots(ids);
  }

  function fillRowSlots(ids) {
    if (!els.tbody || !ids.length) return;
    ids = ids.slice().sort(function (a, b) { return a - b; });
    var targets = [];
    for (var i = 0; i < ids.length; i++) {
      var ph = els.tbody.querySelector('.row-placeholder[data-slot="' + ids[i] + '"]');
      if (ph && shownRows[ids[i]]) targets.push({ ph: ph, product: shownRows[ids[i]] });
    }
    if (!targets.length) return;
    var products = targets.map(function (t) { return t.product; });
    var rows = rowsFor(products);
    var animate = pendingAnimate && !prefersReducedMotion();
    var oldVisible = pendingOldVisible || {};
    if (animate) {
      pendingAnimate = false;
      pendingOldVisible = null;
    }

    var viewportH = window.innerHeight || document.documentElement.clientHeight;
    var viewportW = window.innerWidth || document.documentElement.clientWidth;
    var headerH = siteHead ? siteHead.getBoundingClientRect().height : 0;
    var titleH = finderTop ? finderTop.getBoundingClientRect().height : 0;
    var headH = els.headRow ? els.headRow.getBoundingClientRect().height : 0;
    var filterH = els.filterRow ? els.filterRow.getBoundingClientRect().height : 0;
    var visibleTop = Math.min(viewportH, headerH + titleH + headH + filterH);
    var filterFrame = els.filterRow ? els.filterRow.getBoundingClientRect() : null;
    if (filterFrame && filterFrame.height > 0) {
      visibleTop = Math.max(visibleTop, Math.min(viewportH, filterFrame.bottom));
    }
    visibleTop = Math.max(0, visibleTop);

    var enterIndex = 0;
    for (var j = 0; j < targets.length; j++) {
      var row = rows[j];
      if (!row) continue;
      targets[j].ph.replaceWith(row);
      if (!animate) continue;
      var rect = row.getBoundingClientRect();
      if (rect.height === 0 || rect.top >= viewportH || rect.bottom <= visibleTop ||
          rect.right <= 0 || rect.left >= viewportW) continue;
      var key = row.dataset.id;
      if (Object.prototype.hasOwnProperty.call(oldVisible, key)) {
        var dy = oldVisible[key] - rect.top;
        if (Math.abs(dy) > 0.5) {
          var move = row.animate([
            { transform: 'translateY(' + dy + 'px)' },
            { transform: 'translateY(0)' }
          ], { duration: 190, easing: 'cubic-bezier(.2,.7,.2,1)' });
          trackAnim(move);
        }
      } else {
        var delay = Math.min(enterIndex, 5) * 10;
        enterIndex++;
        var enter = row.animate([
          { opacity: 0, transform: 'translateY(6px)' },
          { opacity: 1, transform: 'translateY(0)' }
        ], { duration: 180, delay: delay, easing: 'cubic-bezier(.2,.7,.2,1)', fill: 'backwards' });
        trackAnim(enter);
      }
    }
    updateTableFit();
  }

  function clearTableForMobile() {
    disconnectRowObserver();
    pendingAnimate = false;
    pendingOldVisible = null;
    if (hasRenderedRows || els.tbody.firstChild || rowCacheUnits !== unitSystem) {
      clearRowEffects();
      els.tbody.replaceChildren();
      rowCache = {};
      rowCacheUnits = unitSystem;
    }
    shownRows = [];
    hasRenderedRows = false;
  }

  // A fading copy of a row that just left, so it can animate out of the table.
  function ghostRow(row, table, wrap, rowRect, layout) {
    var box = document.createElement('div');
    box.className = 'row-ghost';
    box.setAttribute('aria-hidden', 'true');
    box.style.left = (layout.wrapRect.left + window.pageXOffset) + 'px';
    box.style.top = (rowRect.top + window.pageYOffset) + 'px';
    box.style.width = layout.wrapRect.width + 'px';
    box.style.height = rowRect.height + 'px';

    var ghostTable = document.createElement('table');
    ghostTable.className = table.className + ' ghost-table';
    ghostTable.style.width = layout.tableRect.width + 'px';
    ghostTable.style.left = (-wrap.scrollLeft) + 'px';

    var colgroup = document.createElement('colgroup');
    for (var i = 0; i < layout.colWidths.length; i++) {
      var col = document.createElement('col');
      col.style.width = layout.colWidths[i] + 'px';
      colgroup.appendChild(col);
    }
    ghostTable.appendChild(colgroup);

    var body = document.createElement('tbody');
    var clone = row.cloneNode(true);
    clone.removeAttribute('data-id');
    var rowIndex = Array.prototype.indexOf.call(row.parentNode.children, row);
    if (rowIndex % 2 === 1) clone.className = 'row-alt';
    body.appendChild(clone);
    ghostTable.appendChild(body);
    box.appendChild(ghostTable);
    document.body.appendChild(box);

    var anim = box.animate([
      { opacity: 1, transform: 'translateY(0)' },
      { opacity: 0, transform: 'translateY(-4px)' }
    ], { duration: 140, easing: 'ease-in' });
    trackAnim(anim, box);
    // Safety net in case the animation finish event is delayed.
    setTimeout(function () {
      if (box.parentNode) box.parentNode.removeChild(box);
    }, 170);
  }

  function updateRows(shown) {
    shownRows = shown;
    var animate = hasRenderedRows && !suppressRowAnimations && !prefersReducedMotion() &&
      typeof els.tbody.animate === 'function';
    suppressRowAnimations = false;
    clearRowEffects();
    disconnectRowObserver();

    var table = els.tbody.closest('table');
    var wrap = table ? table.closest('.matrix-wrap') : null;
    var viewportH = window.innerHeight || document.documentElement.clientHeight;
    var viewportW = window.innerWidth || document.documentElement.clientWidth;
    var tableVisible = !!(table && wrap && wrap.getClientRects().length && els.tbody.getClientRects().length);
    var shownKeys = {};
    var i, rect, key;
    for (i = 0; i < shown.length; i++) shownKeys[rowKey(shown[i])] = true;

    // Rows under the sticky header are not visible, even if they are in the window.
    var headerH = siteHead ? siteHead.getBoundingClientRect().height : 0;
    var titleH = finderTop ? finderTop.getBoundingClientRect().height : 0;
    var headH = els.headRow ? els.headRow.getBoundingClientRect().height : 0;
    var filterH = els.filterRow ? els.filterRow.getBoundingClientRect().height : 0;
    var visibleTop = Math.min(viewportH, headerH + titleH + headH + filterH);
    var frame = els.filterRow ? els.filterRow.getBoundingClientRect() : null;
    if (frame && frame.height > 0) {
      visibleTop = Math.max(visibleTop, Math.min(viewportH, frame.bottom));
    }
    visibleTop = Math.max(0, visibleTop);

    var oldVisible = {};
    var oldRows = els.tbody.children;
    if (animate && tableVisible) {
      var layout = {
        wrapRect: wrap.getBoundingClientRect(),
        tableRect: table.getBoundingClientRect(),
        colWidths: []
      };
      var headCells = els.headRow ? els.headRow.children : [];
      for (i = 0; i < headCells.length; i++) layout.colWidths.push(headCells[i].getBoundingClientRect().width);
      for (i = 0; i < oldRows.length; i++) {
        var oldRow = oldRows[i];
        if (oldRow.classList.contains('row-placeholder')) continue;
        rect = oldRow.getBoundingClientRect();
        if (rect.top >= viewportH) break;
        if (rect.height === 0 || rect.bottom <= visibleTop ||
            rect.right <= 0 || rect.left >= viewportW) continue;
        key = oldRow.dataset.id;
        oldVisible[key] = rect.top;
        if (!shownKeys[key]) ghostRow(oldRow, table, wrap, rect, layout);
      }
    }

    pendingAnimate = animate;
    pendingOldVisible = oldVisible;

    // Give every result a placeholder row now, so the page height and scrollbar
    // show the full result from the start. Real rows fill in near the viewport.
    var colCount = els.headRow ? els.headRow.children.length : 1;
    var rowH = isMobileView() ? 42 : ROW_PLACEHOLDER_H;
    var parts = new Array(shown.length);
    var openTag = '<tr class="row-placeholder" data-slot="';
    var closeTag = '" style="height:' + rowH + 'px" aria-hidden="true"><td colspan="' +
      colCount + '"><span class="loading-row"></span></td></tr>';
    for (i = 0; i < shown.length; i++) parts[i] = openTag + i + closeTag;
    els.tbody.innerHTML = parts.join('');
    hasRenderedRows = true;
    updateTableFit();
    if (!shown.length) return;

    if (!('IntersectionObserver' in window)) {
      var all = [];
      for (i = 0; i < shown.length; i++) all.push(i);
      fillRowSlots(all);
      return;
    }
    var obs = new IntersectionObserver(function (entries) {
      var ids = [];
      for (var e = 0; e < entries.length; e++) {
        if (!entries[e].isIntersecting) continue;
        obs.unobserve(entries[e].target);
        ids.push(Number(entries[e].target.dataset.slot));
      }
      if (ids.length) queueRowSlots(ids);
    }, { rootMargin: '600px 0px' });
    rowObserver = obs;
    var slots = els.tbody.children;
    for (i = 0; i < slots.length; i++) obs.observe(slots[i]);
    fillVisibleRowSlots();
  }

  // Fill every placeholder now, for browser Find and Print.
  function fillAllSlots() {
    var filled = false;
    if (els.tbody) {
      var rows = els.tbody.querySelectorAll('.row-placeholder');
      if (rows.length) {
        var rowIds = new Array(rows.length);
        for (var i = 0; i < rows.length; i++) rowIds[i] = Number(rows[i].dataset.slot);
        disconnectRowObserver();
        pendingAnimate = false;
        pendingOldVisible = null;
        fillRowSlots(rowIds);
        filled = true;
      }
    }
    return filled;
  }

  var printFilled = false;
  var printScrollY = 0;

  function onBeforePrint() {
    printScrollY = window.pageYOffset || document.documentElement.scrollTop || 0;
    printFilled = fillAllSlots();
  }

  // Put the placeholders back after printing, so scrolling stays fast.
  function onAfterPrint() {
    if (!printFilled) return;
    printFilled = false;
    suppressRowAnimations = true;
    render();
    var y = window.pageYOffset || document.documentElement.scrollTop || 0;
    if (Math.abs(y - printScrollY) > 0.5) window.scrollTo(window.pageXOffset || 0, printScrollY);
  }

  function wirePrintAndFind() {
    window.addEventListener('beforeprint', onBeforePrint);
    window.addEventListener('afterprint', onAfterPrint);
    document.addEventListener('keydown', function (e) {
      if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
      if (e.key !== 'f' && e.key !== 'F') return;
      fillAllSlots();
    }, true);
  }

  function pulseCount() {
    countAnims.forEach(function (anim) {
      try { anim.cancel(); } catch (err) {}
    });
    countAnims = [];
    [els.shown, els.shownInline].forEach(function (el) {
      if (!el || !el.animate) return;
      var anim = el.animate([
        { opacity: .45, transform: 'translateY(-2px)' },
        { opacity: 1, transform: 'translateY(0)' }
      ], { duration: 170, easing: 'cubic-bezier(.2,.7,.2,1)' });
      countAnims.push(anim);
      anim.onfinish = anim.oncancel = function () {
        var i = countAnims.indexOf(anim);
        if (i !== -1) countAnims.splice(i, 1);
      };
    });
  }

  // ---- Header search: maker or product name ----

  function searchTerm() {
    return els.search ? els.search.value.trim() : '';
  }

  function prepareProduct(product) {
    if (product._searchLc != null) return product;
    var maker = product.manufacturer || '';
    var name = product.name || '';
    var hay = maker + ' ' + name;
    if (Array.isArray(product.aliases)) hay += ' ' + product.aliases.join(' ');
    product._makerLc = maker.toLowerCase();
    product._nameLc = name.toLowerCase();
    product._searchLc = hay.toLowerCase();
    return product;
  }

  function wordsList(term) {
    term = String(term || '').trim().toLowerCase();
    return term ? term.split(/\s+/) : [];
  }

  function hasWords(hay, words) {
    for (var i = 0; i < words.length; i++) {
      if (hay.indexOf(words[i]) === -1) return false;
    }
    return true;
  }

  // Every word in the query must appear in the maker or the product name.
  function textMatch(product, term) {
    if (!term) return true;
    return hasWords(product._searchLc || prepareProduct(product)._searchLc, wordsList(term));
  }

  function fetchFamily(id) {
    return fetch(FAMILY[id].data + '?v=' + DATA_VERSION)
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        return {
          id: id,
          label: FAMILY[id].label,
          url: FAMILY[id].url,
          products: Array.isArray(data.products) ? data.products.map(prepareProduct) : []
        };
      })
      .catch(function () { return null; });
  }

  // Matches on other family pages become links, so types never mix in one table.
  function renderSearchNote(term) {
    if (!els.searchNote) return;
    els.searchNote.innerHTML = '';
    if (!hasTable) {
      els.searchNote.textContent = term ? 'No products in this category yet. The table will come later.' : '';
      els.searchNote.hidden = !term;
      return;
    }
    if (!term) {
      els.searchNote.hidden = true;
      return;
    }
    if (!others.length) {
      els.searchNote.hidden = true;
      loadOtherFamilies();
      return;
    }
    var count = 0;
    others.forEach(function (fam) {
      var n = fam.products.filter(function (p) { return textMatch(p, term); }).length;
      if (!n) return;
      var a = document.createElement('a');
      a.href = fam.url + '?q=' + encodeURIComponent(term) + (unitSystem === 'imperial' ? '&units=imperial' : '');
      a.textContent = n + (n === 1 ? ' match in ' : ' matches in ') + fam.label + ' →';
      els.searchNote.appendChild(a);
      count++;
    });
    els.searchNote.hidden = count === 0;
  }

  function scheduleRender() {
    if (renderTimer) clearTimeout(renderTimer);
    renderTimer = setTimeout(function () {
      renderTimer = 0;
      render();
    }, 100);
  }

  function onSearch() {
    if (hasTable) scheduleRender();
    else renderSearchNote(searchTerm());
  }

  function setParam(url, name, value) {
    if (value === '' || value == null) url.searchParams.delete(name);
    else url.searchParams.set(name, value);
  }

  // Put the current limits, filters and sort in the address bar, so a copied link keeps them.
  function syncUrl() {
    try {
      var url = new URL(window.location.href);
      cols.forEach(function (col) {
        var raw = col.input.value.trim();
        if (raw === '') url.searchParams.delete(col.param);
        else url.searchParams.set(col.param, raw);
      });
      var term = searchTerm();
      if (term === '') url.searchParams.delete('q');
      else url.searchParams.set('q', term);
      url.searchParams.delete('maker');
      if (selectedMakers !== null) {
        Object.keys(selectedMakers).sort(function (a, b) {
          return a.localeCompare(b, undefined, { sensitivity: 'base' });
        }).forEach(function (name) { url.searchParams.append('maker', name); });
      }
      setParam(url, 'prod', els.productFilter ? els.productFilter.value.trim() : '');
      if (els.typeFilter) setParam(url, 'type', els.typeFilter.value);
      if (TEXT_DEFS) {
        TEXT_DEFS.forEach(function (def) {
          setParam(url, def.param, els.gridFilters[def.key] ? els.gridFilters[def.key].value : '');
        });
      }
      setParam(url, 'sort', sortKey);
      setParam(url, 'dir', sortKey ? sortDir : '');
      if (unitSystem === 'imperial') url.searchParams.set('units', 'imperial');
      else url.searchParams.delete('units');
      window.history.replaceState(null, '', url);
    } catch (err) {
      // The finder still works without a URL update (for example, on file://).
    }
  }

  function render() {
    if (renderTimer) {
      clearTimeout(renderTimer);
      renderTimer = 0;
    }
    var active = activeFilters();
    var term = searchTerm();
    var makerActive = makerFilterActive();
    var selectedMakersNow = selectedMakers;
    var productTerm = els.productFilter ? els.productFilter.value.trim() : '';
    var typeTerm = els.typeFilter ? els.typeFilter.value : '';
    var textTerms = {};
    if (TEXT_DEFS) {
      TEXT_DEFS.forEach(function (def) {
        var el = els.gridFilters[def.key];
        textTerms[def.key] = el ? el.value : '';
      });
    }
    var shown = [];
    var hidden = 0;

    var termWords = wordsList(term);
    var productWords = wordsList(productTerm);
    products.forEach(function (p) {
      var state = check(p, active);
      var makerOk = selectedMakersNow === null || selectedMakersNow[p.manufacturer] === true;
      if (state === 'missing') hidden++;
      else if (state === 'ok' && makerOk && hasWords(p._searchLc, termWords) &&
               hasWords(p._nameLc, productWords) &&
               (typeTerm === '' || (p.type || '').toLowerCase() === typeTerm) &&
               (!TEXT_DEFS || TEXT_DEFS.every(function (def) {
                 var tv = textTerms[def.key];
                 return tv === '' || String(p[def.key] || '') === tv;
               }))) shown.push(p);
    });

    shown = sortShown(shown);

    lastMobileView = isMobileView();
    updateRows(shown);
    var prevCount = lastShownCount;
    els.shown.textContent = shown.length;
    if (els.shownInline) els.shownInline.textContent = shown.length;
    lastShownCount = shown.length;
    if (prevCount !== null && prevCount !== shown.length && !prefersReducedMotion()) pulseCount();
    els.total.textContent = products.length;
    if (els.totalInline) els.totalInline.textContent = products.length;
    els.empty.hidden = shown.length !== 0;
    var anyTextFilter = false;
    if (TEXT_DEFS) {
      anyTextFilter = TEXT_DEFS.some(function (def) { return textTerms[def.key] !== ''; });
    }
    els.clear.hidden = !(active.length > 0 || term !== '' || makerActive || productTerm !== '' || typeTerm !== '' || anyTextFilter);
    var noun = (category === 'grids' || category === 'ecb') ? 'product' : 'fabric';

    if (selectedMakers !== null && selectedMakerCount() === 0) {
      els.empty.textContent = 'No manufacturers selected. Choose one or more manufacturers, or clear filters.';
    } else if (term && shown.length === 0) {
      els.empty.textContent = active.length === 0
        ? 'No ' + noun + ' matches your search. Try another maker or product name.'
        : 'No ' + noun + ' meets your search and limits. Raise a limit, or clear them all.';
    } else {
      els.empty.textContent = 'No ' + noun + ' meets all your limits. Raise one limit, or clear them all.';
    }

    els.missing.hidden = hidden === 0;
    if (hidden > 0) {
      els.missing.textContent = hidden + (hidden === 1 ? ' ' + noun + ' hidden' : ' ' + noun + 's hidden') +
        ' (no value for a limit).';
    }

    renderSearchNote(term);
    syncUrl();
    updateSticky();
  }

  function clearFilters() {
    if (els.search) els.search.value = '';
    cols.forEach(function (col) { col.input.value = ''; });
    selectedMakers = null;
    syncMakerControls();
    if (els.productFilter) els.productFilter.value = '';
    if (els.typeFilter) els.typeFilter.value = '';
    if (TEXT_DEFS) {
      TEXT_DEFS.forEach(function (def) {
        if (els.gridFilters[def.key]) els.gridFilters[def.key].value = '';
      });
    }
    render();
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    var btns = document.querySelectorAll('.theme-btn');
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute('aria-pressed', btns[i].dataset.theme === theme ? 'true' : 'false');
    }
  }

  function wireTheme() {
    var btns = document.querySelectorAll('.theme-btn');
    for (var i = 0; i < btns.length; i++) {
      btns[i].addEventListener('click', function () {
        var theme = this.dataset.theme === 'dark' ? 'dark' : 'light';
        try { localStorage.setItem('geomatch-theme', theme); } catch (err) { /* ignore */ }
        applyTheme(theme);
      });
    }
    var current = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
    applyTheme(current);
  }

  function updateUnitButtons() {
    var btns = document.querySelectorAll('.unit-btn');
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute('aria-pressed', btns[i].dataset.unit === unitSystem ? 'true' : 'false');
    }
  }

  function setUnits(system) {
    if (system === unitSystem || (system !== 'metric' && system !== 'imperial')) return;
    var prev = unitSystem;
    unitSystem = system;
    try { localStorage.setItem('geomatch-units', system); } catch (err) { /* ignore */ }
    cols.forEach(function (col) {
      var hasUs = typeof col.us === 'number';
      if (col.input && col.input.value.trim() !== '' && hasUs) {
        var n = Number(col.input.value);
        if (Number.isFinite(n)) {
          var metric = prev === 'imperial' ? n / col.us : n;
          var shown = system === 'imperial' ? metric * col.us : metric;
          var digits = system === 'imperial' && typeof col.usDigits === 'number' ? col.usDigits : 3;
          col.input.value = String(Number(shown.toFixed(digits)));
        }
      }
      if (col.unitEl) col.unitEl.textContent = currentUnit(col);
      if (col.input) {
        col.input.setAttribute('aria-label', col.label + ', ' +
          (col.dir === 'max' ? 'at most' : 'at least') + ', ' + currentUnit(col));
      }
    });
    updateUnitButtons();
    resetRowCache();
    suppressRowAnimations = true;
    render();
  }

  function wireUnits() {
    var btns = document.querySelectorAll('.unit-btn');
    for (var i = 0; i < btns.length; i++) {
      btns[i].addEventListener('click', function () { setUnits(this.dataset.unit); });
    }
    updateUnitButtons();
  }

  // One popup, moved next to the header title you point at or tab to.
  function showTip(th) {
    if (!els.tip) return;
    els.tip.textContent = th.dataset.tip;
    els.tip.hidden = false;

    var r = th.getBoundingClientRect();
    var w = els.tip.offsetWidth;
    var h = els.tip.offsetHeight;
    var left = r.left + r.width / 2 - w / 2;
    left = Math.max(8, Math.min(left, window.innerWidth - w - 8));
    var top = r.bottom + 6;
    if (top + h > window.innerHeight - 8) top = r.top - h - 6;

    els.tip.style.left = left + 'px';
    els.tip.style.top = Math.max(8, top) + 'px';
  }

  function hideTip() {
    if (els.tip) els.tip.hidden = true;
  }

  function wireTips() {
    els.headRow.addEventListener('mouseover', function (e) {
      var th = e.target.closest('th[data-tip]');
      if (th) showTip(th);
    });
    els.headRow.addEventListener('mouseout', function (e) {
      var th = e.target.closest('th[data-tip]');
      if (th && !th.contains(e.relatedTarget)) hideTip();
    });
    els.headRow.addEventListener('focusin', function (e) {
      var th = e.target.closest('th[data-tip]');
      if (th) showTip(th);
    });
    els.headRow.addEventListener('focusout', function (e) {
      if (e.target.closest('th[data-tip]')) hideTip();
    });
    window.addEventListener('scroll', function () { if (els.tip && !els.tip.hidden) hideTip(); }, true);
    window.addEventListener('resize', hideTip);
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') hideTip();
    });
  }

  // Datasheet viewer: PDFs are drawn page by page with PDF.js, in a dialog
  // over the table. HTML spec pages still show in the frame.
  function loadPdfJs() {
    if (!pdfjsLib) {
      pdfjsLib = import('./vendor/pdf.min.mjs').then(function (lib) {
        lib.GlobalWorkerOptions.workerSrc = 'vendor/pdf.worker.min.mjs';
        return lib;
      });
    }
    return pdfjsLib;
  }

  function cancelPdfRenders() {
    var tasks = pdfRenderTasks;
    pdfRenderTasks = [];
    for (var i = 0; i < tasks.length; i++) {
      try { tasks[i].cancel(); } catch (err) { /* ignore */ }
    }
  }

  function trackPdfRender(task) {
    pdfRenderTasks.push(task);
    function done() {
      var i = pdfRenderTasks.indexOf(task);
      if (i > -1) pdfRenderTasks.splice(i, 1);
    }
    return task.promise.then(done, function (err) {
      done();
      if (err && err.name === 'RenderingCancelledException') return;
      throw err;
    });
  }

  function stopPdf() {
    drawId++;
    cancelPdfRenders();
    if (pdfDoc) {
      try { pdfDoc.destroy(); } catch (err) { /* ignore */ }
      pdfDoc = null;
    }
  }

  function viewerMsg(text, url) {
    if (!els.viewerPages) return;
    if (els.viewerCount) els.viewerCount.hidden = true;
    els.viewerPages.innerHTML = '';
    var p = document.createElement('p');
    p.className = 'viewer-msg';
    p.textContent = text;
    if (url) {
      var a = document.createElement('a');
      a.href = url;
      a.target = '_blank';
      a.rel = 'noopener';
      a.textContent = 'Open in new tab ↗';
      p.appendChild(document.createElement('br'));
      p.appendChild(a);
    }
    els.viewerPages.appendChild(p);
  }

  function updateViewerPageCount() {
    if (!els.viewerCount || !els.viewerBody || !els.viewerPages) return;
    var pages = els.viewerPages.querySelectorAll('canvas.viewer-page');
    if (pages.length < 2) {
      els.viewerCount.hidden = true;
      return;
    }
    var bodyRect = els.viewerBody.getBoundingClientRect();
    var mid = bodyRect.top + bodyRect.height / 2;
    var cur = 1;
    for (var i = 0; i < pages.length; i++) {
      if (pages[i].getBoundingClientRect().top <= mid) cur = i + 1;
      else break;
    }
    els.viewerCount.textContent = cur + ' / ' + pages.length;
    els.viewerCount.hidden = false;
  }

  // Draw the pages at the current zoom. Page width is set in CSS pixels;
  // the canvas bitmap is drawn larger so zoomed pages stay sharp. On a zoom
  // change the old pages stretch to the new width at once, then each page
  // swaps to a sharp canvas when it is ready.
  function drawPdf(doc, token) {
    var id = ++drawId;
    cancelPdfRenders();
    var pageCssW = Math.max(180, Math.floor(pdfBaseW * viewerZoom));
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var renderW = pageCssW * dpr;
    var oldPages = els.viewerPages.querySelectorAll('canvas.viewer-page');
    var keepOld = oldPages.length > 0;
    if (keepOld) {
      for (var p = 0; p < oldPages.length; p++) oldPages[p].style.width = pageCssW + 'px';
    } else {
      els.viewerPages.innerHTML = '';
    }

    function next(n) {
      if (n > doc.numPages || token !== viewerToken || id !== drawId) return Promise.resolve();
      return doc.getPage(n).then(function (page) {
        if (token !== viewerToken || id !== drawId) return;
        var pageBase = page.getViewport({ scale: 1 });
        var viewport = page.getViewport({ scale: renderW / pageBase.width });
        var canvas = document.createElement('canvas');
        canvas.className = 'viewer-page';
        canvas.width = Math.floor(viewport.width);
        canvas.height = Math.floor(viewport.height);
        canvas.style.width = pageCssW + 'px';
        canvas.style.height = 'auto';
        canvas.setAttribute('aria-label', 'Page ' + n + ' of ' + doc.numPages);
        var old = keepOld ? els.viewerPages.querySelectorAll('canvas.viewer-page')[n - 1] : null;
        if (!old) els.viewerPages.appendChild(canvas);
        var task = page.render({ canvasContext: canvas.getContext('2d'), viewport: viewport });
        return trackPdfRender(task).then(function () {
          if (token !== viewerToken || id !== drawId) return;
          if (old && old.parentNode) old.parentNode.replaceChild(canvas, old);
          return next(n + 1);
        });
      });
    }
    return next(1).then(function () {
      if (token === viewerToken && id === drawId) updateViewerPageCount();
    });
  }

  // Draw the PDF in a borderless dialog that takes the shape of page 1.
  function renderPdf(doc, token) {
    return doc.getPage(1).then(function (first) {
      if (token !== viewerToken || !els.viewer.open) return;
      var base = first.getViewport({ scale: 1 });
      var maxW = Math.min(window.innerWidth * 0.94, 1400);
      var maxH = window.innerHeight * 0.92;
      var fit = Math.min(maxW / base.width, maxH / base.height);
      var cssW = Math.max(180, Math.floor(base.width * fit));
      var cssH = Math.max(140, Math.floor(base.height * fit));
      pdfBaseW = cssW;
      els.viewer.style.width = cssW + 'px';
      els.viewer.style.height = cssH + 'px';
      try { els.viewerBody.focus({ preventScroll: true }); } catch (err) { els.viewerBody.focus(); }
      return drawPdf(doc, token);
    });
  }

  function applyZoomButtons() {
    if (!els.zoomIn) return;
    var i = ZOOM_STEPS.indexOf(viewerZoom);
    els.zoomIn.disabled = i >= ZOOM_STEPS.length - 1;
    els.zoomOut.disabled = i <= 0;
    els.zoomFit.disabled = viewerZoom === 1;
    els.zoomLevel.textContent = Math.round(viewerZoom * 100) + '%';
    if (els.viewerBody) els.viewerBody.classList.toggle('is-zoomed', viewerZoom > 1);
  }

  // Keep the point under the pointer fixed while zooming (or the centre for buttons).
  function setZoom(index, anchor) {
    if (!pdfDoc || !els.viewer.open) return;
    if (index < 0) index = 0;
    if (index >= ZOOM_STEPS.length) index = ZOOM_STEPS.length - 1;
    if (ZOOM_STEPS[index] === viewerZoom) return;
    var token = viewerToken;
    var body = els.viewerBody;
    var rect = body.getBoundingClientRect();
    var offsetX = anchor ? anchor.x - rect.left : body.clientWidth / 2;
    var offsetY = anchor ? anchor.y - rect.top : body.clientHeight / 2;
    var fx = body.scrollWidth > 0 ? (body.scrollLeft + offsetX) / body.scrollWidth : 0.5;
    var fy = body.scrollHeight > 0 ? (body.scrollTop + offsetY) / body.scrollHeight : 0.5;
    viewerZoom = ZOOM_STEPS[index];
    applyZoomButtons();
    drawPdf(pdfDoc, token).catch(function () { /* ignore */ });
    body.scrollLeft = Math.max(0, fx * body.scrollWidth - offsetX);
    body.scrollTop = Math.max(0, fy * body.scrollHeight - offsetY);
    updateViewerPageCount();
  }

  function stepZoom(delta, anchor) {
    var i = ZOOM_STEPS.indexOf(viewerZoom);
    setZoom((i < 0 ? 0 : i) + delta, anchor);
  }

  // Ctrl (or Cmd) + wheel zooms the PDF. A plain wheel scrolls the pages.
  // Small trackpad moves add up before one zoom step.
  function onViewerWheel(e) {
    if (!pdfDoc || !els.viewer.open || els.viewerBody.classList.contains('is-frame')) return;
    if (!(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    var delta = e.deltaY;
    if (e.deltaMode === 1) delta *= 16;
    else if (e.deltaMode === 2) delta *= window.innerHeight;
    var now = Date.now();
    if (now < wheelLockUntil) {
      wheelAccum = 0;
      return;
    }
    wheelAccum += delta;
    if (Math.abs(wheelAccum) < 50) return;
    var dir = wheelAccum < 0 ? 1 : -1;
    wheelAccum = 0;
    wheelLockUntil = now + 100;
    stepZoom(dir, { x: e.clientX, y: e.clientY });
  }

  function touchDistance(touches) {
    var dx = touches[0].clientX - touches[1].clientX;
    var dy = touches[0].clientY - touches[1].clientY;
    return Math.sqrt(dx * dx + dy * dy);
  }

  function touchMidpoint(touches) {
    return {
      x: (touches[0].clientX + touches[1].clientX) / 2,
      y: (touches[0].clientY + touches[1].clientY) / 2
    };
  }

  function touchesInViewerBody(e) {
    if (!els.viewerBody) return false;
    if (e.target && els.viewerBody.contains(e.target)) return true;
    for (var i = 0; i < e.touches.length; i++) {
      var node = document.elementFromPoint(e.touches[i].clientX, e.touches[i].clientY);
      if (node && els.viewerBody.contains(node)) return true;
    }
    return false;
  }

  function endViewerPinch() {
    if (!pinch) return;
    pinch = null;
    if (els.viewerPages) {
      els.viewerPages.style.transform = '';
      els.viewerPages.style.transformOrigin = '';
    }
    if (els.viewerBody) els.viewerBody.classList.remove('is-pinching');
    applyZoomButtons();
  }

  // Show the pinch scale at once with a transform. The sharp redraw runs on
  // release, so the PDF follows the fingers without waiting.
  function previewPinch(p) {
    if (!els.viewerPages) return;
    var min = ZOOM_STEPS[0];
    var max = ZOOM_STEPS[ZOOM_STEPS.length - 1];
    var target = p.startZoom * ((p.lastDist || p.startDist) / p.startDist);
    target = Math.max(min, Math.min(max, target));
    var ratio = target / p.startZoom;
    var dx = p.lastMid.x - p.startMid.x;
    var dy = p.lastMid.y - p.startMid.y;
    els.viewerPages.style.transformOrigin = p.originX + 'px ' + p.originY + 'px';
    els.viewerPages.style.transform = 'translate(' + dx.toFixed(1) + 'px,' + dy.toFixed(1) + 'px) scale(' + ratio.toFixed(4) + ')';
    if (els.zoomLevel) els.zoomLevel.textContent = Math.round(target * 100) + '%';
  }

  // Pinch on the PDF only changes the PDF zoom. Block the browser page zoom
  // so the page stays normal after the viewer closes.
  function onViewerTouchStart(e) {
    if (!els.viewer || !els.viewer.open || e.touches.length !== 2) return;
    if (e.cancelable) e.preventDefault();
    if (!pdfDoc || !els.viewerPages || els.viewerPages.hidden || !touchesInViewerBody(e)) {
      endViewerPinch();
      return;
    }
    if (pinch) endViewerPinch();
    var startDist = Math.max(1, touchDistance(e.touches));
    var mid = touchMidpoint(e.touches);
    var pagesRect = els.viewerPages.getBoundingClientRect();
    pinch = {
      startDist: startDist,
      startZoom: viewerZoom,
      lastDist: startDist,
      startMid: mid,
      lastMid: mid,
      originX: mid.x - pagesRect.left,
      originY: mid.y - pagesRect.top
    };
    if (els.viewerBody) els.viewerBody.classList.add('is-pinching');
  }

  function onViewerTouchMove(e) {
    if (!els.viewer || !els.viewer.open || e.touches.length < 2) return;
    if (e.cancelable) e.preventDefault();
    if (!pinch) return;
    pinch.lastDist = touchDistance(e.touches);
    pinch.lastMid = touchMidpoint(e.touches);
    previewPinch(pinch);
  }

  function onViewerTouchEnd(e) {
    if (e.touches && e.touches.length >= 2) return;
    if (!pinch) return;
    if (e.cancelable) e.preventDefault();
    var p = pinch;
    var target = p.startZoom * ((p.lastDist || p.startDist) / p.startDist);
    var min = ZOOM_STEPS[0];
    var max = ZOOM_STEPS[ZOOM_STEPS.length - 1];
    target = Math.max(min, Math.min(max, target));
    var best = 0;
    for (var i = 1; i < ZOOM_STEPS.length; i++) {
      if (Math.abs(ZOOM_STEPS[i] - target) < Math.abs(ZOOM_STEPS[best] - target)) best = i;
    }
    var anchor = p.lastMid;
    endViewerPinch();
    if (ZOOM_STEPS[best] !== viewerZoom) setZoom(best, anchor);
  }

  function viewerSheetUrls(link) {
    var urls = [];
    var primary = link.getAttribute('href');
    if (primary) urls.push(new URL(primary, document.baseURI).href);
    var alt = link.dataset.altUrl;
    if (alt) {
      var altUrl = new URL(alt, document.baseURI).href;
      if (urls.indexOf(altUrl) === -1) urls.push(altUrl);
    }
    return urls;
  }

  function updateViewerSheetButtons() {
    if (!els.viewerSheets) return;
    var buttons = els.viewerSheets.querySelectorAll('button');
    for (var i = 0; i < buttons.length; i++) {
      var active = i === viewerSheetIndex;
      buttons[i].classList.toggle('is-active', active);
      buttons[i].setAttribute('aria-pressed', active ? 'true' : 'false');
    }
  }

  function setViewerSheets(link) {
    viewerSheets = [];
    viewerSheetIndex = 0;
    if (!els.viewerSheets) return;
    els.viewerSheets.innerHTML = '';
    if (!link.classList.contains('prod-link')) {
      els.viewerSheets.hidden = true;
      return;
    }
    viewerSheets = viewerSheetUrls(link);
    if (viewerSheets.length < 2) {
      els.viewerSheets.hidden = true;
      return;
    }
    viewerSheets.forEach(function (sheetUrl, index) {
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'viewer-sheet';
      button.textContent = 'Datasheet ' + (index + 1);
      button.setAttribute('aria-label', 'View datasheet ' + (index + 1));
      button.addEventListener('click', function () { switchViewerSheet(index); });
      els.viewerSheets.appendChild(button);
    });
    els.viewerSheets.hidden = false;
    updateViewerSheetButtons();
  }

  function showViewerPdf(url) {
    viewerToken++;
    var token = viewerToken;
    endViewerPinch();
    stopPdf();
    viewerZoom = 1;
    pdfBaseW = 0;
    wheelAccum = 0;
    wheelLockUntil = 0;
    applyZoomButtons();
    if (els.viewerCount) els.viewerCount.hidden = true;
    if (els.viewerExt) { els.viewerExt.href = url; els.viewerExt.hidden = false; }
    els.viewerFrame.hidden = true;
    els.viewerFrame.removeAttribute('src');
    els.viewerBody.classList.remove('is-frame');
    els.viewerPages.hidden = false;
    els.viewerBody.scrollTop = 0;
    els.viewerBody.scrollLeft = 0;
    viewerMsg('Loading PDF…');

    loadPdfJs()
      .then(function (lib) { return lib.getDocument({ url: url }).promise; })
      .then(function (doc) {
        if (token !== viewerToken || !els.viewer.open) { doc.destroy(); return; }
        pdfDoc = doc;
        return renderPdf(doc, token);
      })
      .catch(function () {
        if (token !== viewerToken) return;
        var offline = navigator.onLine === false;
        viewerMsg(offline ? 'This datasheet is not saved for offline use.' : 'Could not show the PDF here.', url);
      });
  }

  function switchViewerSheet(index) {
    if (!viewerSheets[index] || index === viewerSheetIndex) return;
    viewerSheetIndex = index;
    updateViewerSheetButtons();
    showViewerPdf(viewerSheets[index]);
  }

  function openViewer(link) {
    if (!els.viewer || !els.viewerFrame || !els.viewerPages) return false;
    var url = link.href;
    if (typeof els.viewer.showModal !== 'function') {
      window.open(url, '_blank', 'noopener');
      return true;
    }

    openerLink = link;
    viewerToken++;
    var kind = link.dataset.kind || 'Datasheet';
    var isPdf = kind === 'Datasheet' || kind === 'ASTM';
    var name = link.dataset.name || (kind === 'ASTM' ? 'ASTM standard' : 'Datasheet');
    setViewerSheets(link);

    els.viewer.setAttribute('aria-label', name + (kind === 'ASTM' ? ' PDF' : (isPdf ? ' datasheet' : ' spec page')));
    stopPdf();
    viewerZoom = 1;
    pdfBaseW = 0;
    wheelAccum = 0;
    wheelLockUntil = 0;
    if (els.viewerTools) els.viewerTools.hidden = !isPdf;
    applyZoomButtons();
    els.viewer.style.width = '';
    els.viewer.style.height = '';

    if (isPdf) {
      els.viewerFrame.hidden = true;
      els.viewerFrame.removeAttribute('src');
      els.viewerBody.classList.remove('is-frame');
      els.viewerPages.hidden = false;
      els.viewerBody.scrollTop = 0;
      els.viewer.style.width = 'min(320px, 86vw)';
      els.viewer.style.height = '150px';
      if (els.viewerExt) els.viewerExt.hidden = false;
    } else {
      if (els.viewerExt) els.viewerExt.hidden = true;
      els.viewerPages.hidden = true;
      els.viewerBody.classList.add('is-frame');
      els.viewerFrame.title = 'Spec page for ' + name;
      els.viewerFrame.src = url;
      els.viewerFrame.hidden = false;
      els.viewer.style.width = 'min(1040px, 92vw)';
      els.viewer.style.height = '88vh';
    }

    if (!els.viewer.open) els.viewer.showModal();
    document.body.classList.add('viewer-open');

    if (isPdf) showViewerPdf(url);
    return true;
  }

  function resetViewer() {
    if (els.viewer && els.viewer.open) return;
    viewerToken++;
    endViewerPinch();
    stopPdf();
    viewerZoom = 1;
    pdfBaseW = 0;
    wheelAccum = 0;
    wheelLockUntil = 0;
    if (els.viewerTools) els.viewerTools.hidden = true;
    if (els.viewerExt) { els.viewerExt.hidden = true; els.viewerExt.href = '#'; }
    if (els.viewerCount) els.viewerCount.hidden = true;
    if (els.viewerSheets) {
      els.viewerSheets.hidden = true;
      els.viewerSheets.innerHTML = '';
    }
    viewerSheets = [];
    viewerSheetIndex = 0;
    if (els.viewerPages) els.viewerPages.innerHTML = '';
    if (els.viewerFrame) {
      els.viewerFrame.hidden = true;
      els.viewerFrame.src = 'about:blank';
    }
    if (els.viewerBody) els.viewerBody.classList.remove('is-frame');
    if (els.viewer) {
      els.viewer.style.width = '';
      els.viewer.style.height = '';
    }
    document.body.classList.remove('viewer-open');
    if (openerLink) openerLink.focus();
    openerLink = null;
  }

  function closeViewer() {
    if (els.viewer && els.viewer.open) els.viewer.close();
    resetViewer();
  }

  function onProductAreaClick(e) {
    var link = e.target.closest('a.prod-link');
    if (!link) {
      var row = e.target.closest('#rows tr');
      if (!row) return;
      link = row.querySelector('a.prod-link');
      if (!link) return;
      if (window.getSelection && String(window.getSelection()).trim()) return;
    }
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (openViewer(link)) e.preventDefault();
  }

  function setupMobile() {
    var wrap = document.querySelector('.matrix-wrap');
    if (!wrap) return;
    var tools = document.createElement('div');
    tools.className = 'mobile-tools';
    tools.innerHTML =
      '<button type="button" class="mobile-filter-toggle" id="mobile-filter-toggle" aria-expanded="false" aria-controls="filter-row">Filters</button>' +
      '<div class="mobile-sort" role="group" aria-label="Sort products">' +
        '<label class="mobile-sort-label" for="mobile-sort-key">Sort</label>' +
        '<select class="mobile-sort-select" id="mobile-sort-key"></select>' +
        '<button type="button" class="mobile-sort-dir" id="mobile-sort-dir" aria-label="Sort ascending" title="Ascending">↑</button>' +
      '</div>';
    wrap.parentNode.insertBefore(tools, wrap);
    els.mobileFilterToggle = document.getElementById('mobile-filter-toggle');
    els.mobileSortKey = document.getElementById('mobile-sort-key');
    els.mobileSortDir = document.getElementById('mobile-sort-dir');

    // Small hint in the count bar for sideways table scrolling.
    var bar = document.querySelector('.matrix-bar');
    var hint = document.createElement('span');
    hint.className = 'matrix-scroll-hint';
    hint.textContent = 'Swipe →';
    hint.setAttribute('aria-hidden', 'true');
    hint.hidden = true;
    if (bar) bar.appendChild(hint);
    els.scrollHint = hint;

    // The filter row opens in a bottom sheet on phones.
    var sheetHead = document.createElement('div');
    sheetHead.className = 'filter-sheet-head';
    sheetHead.innerHTML =
      '<span class="filter-sheet-title">Filters</span>' +
      '<button type="button" class="filter-sheet-close" aria-label="Close filters">×</button>';
    wrap.insertBefore(sheetHead, wrap.firstChild);
    var sheetActions = document.createElement('div');
    sheetActions.className = 'filter-sheet-actions';
    sheetActions.innerHTML =
      '<button type="button" class="filter-sheet-clear">Clear filters</button>' +
      '<button type="button" class="filter-sheet-apply">Show results</button>';
    wrap.appendChild(sheetActions);
    var backdrop = document.createElement('div');
    backdrop.className = 'filter-sheet-backdrop';
    document.body.appendChild(backdrop);

    function setFiltersOpen(open) {
      wrap.classList.toggle('show-filters', open);
      document.body.classList.toggle('filters-open', open);
      backdrop.classList.toggle('is-open', open);
      els.mobileFilterToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      els.mobileFilterToggle.textContent = open ? 'Hide filters' : 'Filters';
      updateTableFit();
      if (!open) raf(fillVisibleRowSlots);
    }

    els.mobileFilterToggle.addEventListener('click', function () {
      setFiltersOpen(!wrap.classList.contains('show-filters'));
    });
    sheetHead.querySelector('.filter-sheet-close').addEventListener('click', function () {
      setFiltersOpen(false);
    });
    sheetActions.querySelector('.filter-sheet-apply').addEventListener('click', function () {
      setFiltersOpen(false);
    });
    sheetActions.querySelector('.filter-sheet-clear').addEventListener('click', function () {
      clearFilters();
    });
    backdrop.addEventListener('click', function () { setFiltersOpen(false); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && wrap.classList.contains('show-filters')) setFiltersOpen(false);
    });
    wrap.addEventListener('scroll', function () {
      if (!isMobileView() || hint.hidden) return;
      var atEnd = wrap.scrollLeft + wrap.clientWidth >= wrap.scrollWidth - 2;
      hint.classList.toggle('is-hidden', atEnd);
    }, { passive: true });
    els.mobileSortKey.addEventListener('change', function () {
      sortKey = this.value;
      sortDir = 'asc';
      updateSortMarks();
      render();
    });
    els.mobileSortDir.addEventListener('click', function () {
      sortDir = sortDir === 'asc' ? 'desc' : 'asc';
      updateSortMarks();
      render();
    });
    if (mobileQuery) {
      var onMobileChange = function () {
        if (isMobileView() === lastMobileView) return;
        if (!isMobileView() && wrap.classList.contains('show-filters')) setFiltersOpen(false);
        render();
      };
      if (mobileQuery.addEventListener) mobileQuery.addEventListener('change', onMobileChange);
      else if (mobileQuery.addListener) mobileQuery.addListener(onMobileChange);
    }
    window.addEventListener('resize', function () {
      if (!isMobileView() && wrap.classList.contains('show-filters')) setFiltersOpen(false);
    });
  }

  function wireViewer() {
    if (!els.viewer) return;
    if (els.tbody) els.tbody.addEventListener('click', onProductAreaClick);
    document.addEventListener('click', function (e) {
      var link = e.target.closest('a.astm-link');
      if (!link) return;
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      if (openViewer(link)) e.preventDefault();
    });
    if (els.viewerClose) els.viewerClose.addEventListener('click', closeViewer);
    if (els.zoomIn) els.zoomIn.addEventListener('click', function () { stepZoom(1); });
    if (els.zoomOut) els.zoomOut.addEventListener('click', function () { stepZoom(-1); });
    if (els.zoomFit) els.zoomFit.addEventListener('click', function () { setZoom(0); });
    if (els.viewerBody) els.viewerBody.addEventListener('wheel', onViewerWheel, { passive: false });
    if (els.viewerBody) els.viewerBody.addEventListener('scroll', updateViewerPageCount, { passive: true });
    els.viewer.addEventListener('touchstart', onViewerTouchStart, { passive: false });
    els.viewer.addEventListener('touchmove', onViewerTouchMove, { passive: false });
    els.viewer.addEventListener('touchend', onViewerTouchEnd, { passive: false });
    els.viewer.addEventListener('touchcancel', onViewerTouchEnd, { passive: false });
    if (els.viewerBody) {
      els.viewerBody.addEventListener('pointerdown', function (e) {
        if (!pdfDoc || !e.target.closest || !e.target.closest('.viewer-pages')) return;
        try { els.viewerBody.focus({ preventScroll: true }); } catch (err) { /* ignore */ }
        if (viewerZoom <= 1 || e.pointerType !== 'mouse' || e.button !== 0) return;
        panDrag = {
          id: e.pointerId,
          x: e.clientX,
          y: e.clientY,
          left: els.viewerBody.scrollLeft,
          top: els.viewerBody.scrollTop,
          moved: false
        };
        els.viewerBody.classList.add('is-panning');
        try { els.viewerBody.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      });
      els.viewerBody.addEventListener('pointermove', function (e) {
        if (!panDrag || e.pointerId !== panDrag.id) return;
        var dx = e.clientX - panDrag.x;
        var dy = e.clientY - panDrag.y;
        if (!panDrag.moved && Math.abs(dx) < 3 && Math.abs(dy) < 3) return;
        panDrag.moved = true;
        els.viewerBody.scrollLeft = panDrag.left - dx;
        els.viewerBody.scrollTop = panDrag.top - dy;
      });
      var endPan = function (e) {
        if (!panDrag || (e && e.pointerId !== panDrag.id)) return;
        panDrag = null;
        els.viewerBody.classList.remove('is-panning');
      };
      els.viewerBody.addEventListener('pointerup', endPan);
      els.viewerBody.addEventListener('pointercancel', endPan);
      els.viewerBody.addEventListener('dblclick', function (e) {
        if (!pdfDoc || !e.target.closest || !e.target.closest('.viewer-pages')) return;
        var anchor = { x: e.clientX, y: e.clientY };
        if (viewerZoom === 1) setZoom(ZOOM_STEPS.indexOf(2), anchor);
        else setZoom(0, anchor);
      });
    }
    els.viewer.addEventListener('keydown', function (e) {
      if (!pdfDoc || e.ctrlKey || e.metaKey || e.altKey) return;
      var tag = e.target && e.target.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (e.key === '+' || e.key === '=') { e.preventDefault(); stepZoom(1); }
      else if (e.key === '-' || e.key === '_') { e.preventDefault(); stepZoom(-1); }
      else if (e.key === '0') { e.preventDefault(); setZoom(0); }
    });
    // A click on the dark area around the panel closes it.
    els.viewer.addEventListener('click', function (e) {
      if (e.target === els.viewer) closeViewer();
    });
    // Esc: close the same way as the button.
    els.viewer.addEventListener('cancel', function (e) {
      e.preventDefault();
      closeViewer();
    });
    els.viewer.addEventListener('close', resetViewer);
  }

  function loadOtherFamilies() {
    if (othersPromise) return othersPromise;
    var ids = Object.keys(FAMILY).filter(function (id) { return id !== category; });
    if (!ids.length) {
      othersPromise = Promise.resolve();
      return othersPromise;
    }
    othersPromise = Promise.all(ids.map(fetchFamily)).then(function (list) {
      others = list.filter(Boolean);
      renderSearchNote(searchTerm());
    });
    return othersPromise;
  }

  // Default order: lowest grab tensile first, or lowest ultimate tensile for grids and composites.
  function setDefaultSort() {
    sortKey = '';
    sortDir = 'asc';
    if (isSortable('grab_tensile')) {
      sortKey = 'grab_tensile';
      sortDir = 'asc';
    } else if (isSortable('tensile')) {
      sortKey = 'tensile';
      sortDir = 'asc';
    }
  }

  // Fill the boxes from the URL, so a shared link or the Back button keeps its limits, filters and sort.
  function applyUrlState() {
    var params = new URLSearchParams(window.location.search);
    cols.forEach(function (col) {
      var v = params.get(col.param);
      if (v !== null && v !== '' && Number.isFinite(Number(v))) col.input.value = v;
      else col.input.value = '';
    });
    if (els.search) els.search.value = params.get('q') || '';
    selectedMakers = null;
    var makerParams = params.getAll('maker').filter(function (value) { return value.trim() !== ''; });
    if (makerParams.length) {
      var pickedMakers = Object.create(null);
      var matchedMakers = 0;
      makerParams.forEach(function (raw) {
        var wanted = raw.trim().toLowerCase();
        var exact = makerOptions.filter(function (opt) { return opt.name.toLowerCase() === wanted; });
        var matches = exact.length ? exact : makerOptions.filter(function (opt) {
          return opt.name.toLowerCase().indexOf(wanted) !== -1;
        });
        matches.forEach(function (opt) {
          if (!pickedMakers[opt.name]) { pickedMakers[opt.name] = true; matchedMakers++; }
        });
      });
      selectedMakers = matchedMakers === makerOptions.length ? null : pickedMakers;
    }
    if (els.productFilter) els.productFilter.value = params.get('prod') || '';
    if (els.typeFilter) els.typeFilter.value = params.get('type') || '';
    if (TEXT_DEFS) {
      TEXT_DEFS.forEach(function (def) {
        var input = els.gridFilters[def.key];
        if (!input) return;
        var val = params.get(def.param) || '';
        var ok = !val || Array.prototype.some.call(input.options, function (o) { return o.value === val; });
        input.value = ok ? val : '';
      });
    }
    var urlSort = params.get('sort') || '';
    if (urlSort && isSortable(urlSort)) {
      sortKey = urlSort;
      sortDir = params.get('dir') === 'desc' ? 'desc' : 'asc';
    } else {
      setDefaultSort();
    }
    updateSortMarks();
    syncMakerControls();
    render();
  }

  function load() {
    return fetch('data/' + category + '.json?v=' + DATA_VERSION)
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        products = Array.isArray(data.products) ? data.products.map(prepareProduct) : [];
        buildColumns();
        setDefaultSort();
        renderHead();
        applyUrlState();
      });
  }

  // Fill the search box from the URL, so a link from another table keeps the search.
  var startQuery = new URLSearchParams(window.location.search).get('q');
  if (els.search && startQuery) els.search.value = startQuery;

  if (els.search) {
    els.search.addEventListener('input', onSearch);
    els.search.addEventListener('search', onSearch);
  }

  wireTheme();
  if (hasTable) setupMobile();
  wireViewer();

  if (!hasTable) return;

  wireUnits();
  wireSort();
  wirePrintAndFind();
  els.filterRow.addEventListener('input', scheduleRender);
  els.filterRow.addEventListener('change', scheduleRender);
  els.clear.addEventListener('click', clearFilters);
  window.addEventListener('resize', function () {
    if (isMobileView() !== lastMobileView) { render(); return; }
    updateSticky(); updateTitleStuck();
  });
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('popstate', applyUrlState);
  wireTips();
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(updateSticky);
  }

  load().catch(function () {
    els.missing.textContent =
      'Could not load the product data. Open the site from a local web server or GitHub Pages.';
    els.missing.hidden = false;
  });
})();
