/* GeoMatch service worker.
   Saves the app shell, all four data files, logos, fonts and the PDF viewer
   on install so the tables work without a connection. Datasheets (PDFs) are
   downloaded on request with the button below the table.
   Bump CORE_CACHE when the precache list changes. */
'use strict';

var CORE_CACHE = 'geomatch-core-2026-12-22-29';
var PDF_CACHE = 'geomatch-pdfs-v2';

var CORE_PATHS = [
  './',
  'index.html',
  'woven.html',
  'nonwoven.html',
  'geogrids.html',
  'ecb.html',
  'properties.html',
  'composites.html',
  'style.css',
  'fonts.css',
  'app.js',
  'pwa.js',
  'manifest.webmanifest',
  'favicon.ico',
  'icons/logo.svg',
  'icons/icon-192.png',
  'icons/icon-512.png',
  'icons/icon-maskable-512.png',
  'icons/apple-touch-icon.png',
  'vendor/pdf.min.mjs',
  'vendor/pdf.worker.min.mjs',
  'fonts/fraunces-latin.woff2',
  'fonts/ibm-plex-mono-400-latin.woff2',
  'fonts/ibm-plex-mono-500-latin.woff2',
  'fonts/ibm-plex-sans-latin.woff2',
  'data/ecb.json',
  'data/grids.json',
  'data/woven.json',
  'data/nonwoven.json',
  'offline-pdfs.json',
  'logos/ace.png',
  'logos/acf.png',
  'logos/ads.png',
  'logos/agru.png',
  'logos/amanco-wavin.png',
  'logos/american-excelsior.png',
  'logos/amoco.png',
  'logos/armtec.png',
  'logos/belton.png',
  'logos/bmp-supplies.png',
  'logos/bontexgeo.png',
  'logos/bostd.png',
  'logos/bw.png',
  'logos/carthage.png',
  'logos/dalco.png',
  'logos/dewitt.png',
  'logos/donlow.png',
  'logos/dupont.png',
  'logos/ecbverdyol.png',
  'logos/edilfloor.png',
  'logos/enviroscape.png',
  'logos/erosion-tech.png',
  'logos/fibertex.png',
  'logos/fiberweb.png',
  'logos/freudenberg.png',
  'logos/geopool.png',
  'logos/geotexan.png',
  'logos/gse.png',
  'logos/hanes.png',
  'logos/hoechst-celanese.png',
  'logos/huesker.png',
  'logos/indfab.png',
  'logos/kansas-erosion.png',
  'logos/layfield.svg',
  'logos/maccaferri.png',
  'logos/mkb.png',
  'logos/naue.png',
  'logos/nedia.png',
  'logos/nilex.png',
  'logos/permathene.png',
  'logos/phillips-fibers.png',
  'logos/polyfelt.png',
  'logos/profile-products.png',
  'logos/propex.png',
  'logos/salix.png',
  'logos/skaps.png',
  'logos/soleno.svg',
  'logos/solmax.png',
  'logos/srw.png',
  'logos/strata.svg',
  'logos/syntec.png',
  'logos/tenax.png',
  'logos/ten-cate-nicolon.png',
  'logos/tencate.png',
  'logos/tensar.png',
  'logos/terrafix.png',
  'logos/terram.png',
  'logos/texel.svg',
  'logos/thrace.png',
  'logos/titan.png',
  'logos/typar.png',
  'logos/us-erosion.png',
  'logos/usfabrics.png',
  'logos/winfab.svg',
  'logos/winter-excelsior.png'
];

var BASE = new URL('./', self.location.href);

function pathUrl(path) {
  return new URL(path, BASE).href;
}

// Cache lookups ignore ?v= cache-busting queries.
function keyFor(url) {
  var u = new URL(url, BASE);
  u.search = '';
  u.hash = '';
  return u.href;
}

function report(port, msg) {
  if (!port) return;
  try { port.postMessage(msg); } catch (err) { /* client closed */ }
}

async function coreStatus() {
  var cache = await caches.open(CORE_CACHE);
  var cached = 0;
  var missing = [];
  for (var i = 0; i < CORE_PATHS.length; i++) {
    var key = keyFor(pathUrl(CORE_PATHS[i]));
    var hit = await cache.match(key);
    if (hit) cached++;
    else missing.push(CORE_PATHS[i]);
  }
  return {
    complete: cached === CORE_PATHS.length,
    cached: cached,
    total: CORE_PATHS.length,
    missing: missing.slice(0, 8)
  };
}

// Fetch and cache any missing core files. Existing entries stay in place.
async function saveCore(port) {
  var cache = await caches.open(CORE_CACHE);
  var total = CORE_PATHS.length;
  var done = 0;
  var cached = 0;
  var failed = [];
  var next = 0;
  var workers = Math.min(6, total);

  async function worker() {
    while (next < total) {
      var path = CORE_PATHS[next++];
      var url = pathUrl(path);
      var key = keyFor(url);
      var have = false;
      try {
        if (await cache.match(key)) have = true;
      } catch (err) { have = false; }
      if (!have) {
        try {
          var res = await fetch(url, { cache: 'reload' });
          if (!res || res.status !== 200) throw new Error('HTTP ' + (res ? res.status : '?'));
          await cache.put(key, res);
          have = true;
        } catch (err) {
          failed.push(path);
        }
      }
      done++;
      if (have) cached++;
      report(port, {
        type: 'OFFLINE_PROGRESS',
        done: done,
        total: total,
        cached: cached
      });
    }
  }

  var pool = [];
  for (var i = 0; i < workers; i++) pool.push(worker());
  await Promise.all(pool);

  var state = {
    ok: failed.length === 0,
    complete: cached === total,
    cached: cached,
    total: total,
    failed: failed.slice(0, 8)
  };
  report(port, {
    type: 'OFFLINE_DONE',
    ok: state.ok,
    complete: state.complete,
    cached: state.cached,
    total: state.total,
    failed: state.failed
  });
  return state;
}

var pdfManifestCache = null;
var pdfManifestCheckedAt = 0;

// Keep the query string here, because PDF cache keys carry ?rev=.
function fullKey(url) {
  var u = new URL(url, BASE);
  u.hash = '';
  return u.href;
}

function pdfKeyFor(item) {
  var u = new URL(pathUrl(item.path));
  u.search = item.rev ? '?rev=' + encodeURIComponent(item.rev) : '';
  u.hash = '';
  return u.href;
}

function relativePathFor(url) {
  var u = new URL(url, BASE);
  if (u.pathname.indexOf(BASE.pathname) !== 0) return null;
  var rel = u.pathname.slice(BASE.pathname.length);
  try { return decodeURIComponent(rel); } catch (err) { return rel; }
}

function parsePdfManifest(data) {
  var files = Array.isArray(data && data.files) ? data.files : [];
  var totalBytes = 0;
  var clean = [];
  for (var i = 0; i < files.length; i++) {
    var item = files[i];
    if (!item || !item.path) continue;
    var bytes = typeof item.bytes === 'number' ? item.bytes : 0;
    var rev = typeof item.rev === 'string' ? item.rev : '';
    totalBytes += bytes;
    clean.push({ path: item.path, bytes: bytes, rev: rev });
  }
  return {
    count: clean.length,
    bytes: clean.length && typeof data.bytes === 'number' ? data.bytes : totalBytes,
    files: clean
  };
}

// Prefer the network so a new manifest appears after data or PDF changes.
// The core cache is the offline fallback.
async function getPdfManifest(force) {
  var now = Date.now();
  var cache = await caches.open(CORE_CACHE);
  var url = pathUrl('offline-pdfs.json');
  var stale = now - pdfManifestCheckedAt > 5 * 60 * 1000;
  if (force || !pdfManifestCache || stale) {
    pdfManifestCheckedAt = now;
    try {
      var res = await fetch(url + '?t=' + now, { cache: 'no-store' });
      if (res && res.status === 200) {
        await cache.put(url, res.clone());
        pdfManifestCache = parsePdfManifest(await res.json());
        return pdfManifestCache;
      }
    } catch (err) { /* offline: fall back to the cached copy */ }
  }
  if (pdfManifestCache) return pdfManifestCache;
  var hit = await cache.match(url);
  if (!hit) {
    try {
      var fetched = await fetch(url);
      if (fetched && fetched.status === 200) {
        await cache.put(url, fetched.clone());
        hit = fetched;
      }
    } catch (err) { /* handled below */ }
  }
  if (!hit || !hit.ok) return { count: 0, bytes: 0, files: [] };
  try {
    pdfManifestCache = parsePdfManifest(await hit.json());
  } catch (err) {
    return { count: 0, bytes: 0, files: [] };
  }
  return pdfManifestCache;
}

async function pdfStatus(force) {
  var manifest = await getPdfManifest(force);
  var cache = await caches.open(PDF_CACHE);
  var keys = await cache.keys();
  var have = Object.create(null);
  for (var i = 0; i < keys.length; i++) have[fullKey(keys[i].url)] = true;
  var cached = 0;
  var cachedBytes = 0;
  for (var j = 0; j < manifest.files.length; j++) {
    var item = manifest.files[j];
    if (have[pdfKeyFor(item)]) {
      cached++;
      cachedBytes += item.bytes || 0;
    }
  }
  var total = manifest.files.length;
  return {
    count: total,
    cached: cached,
    missing: total - cached,
    bytes: manifest.bytes || 0,
    cachedBytes: cachedBytes,
    complete: total > 0 && cached === total
  };
}

// Download every datasheet in offline-pdfs.json that is new or changed.
// Unchanged PDFs stay in the cache; cache keys include the file revision.
async function saveAllPdfs(port) {
  var manifest = await getPdfManifest(true);
  var files = manifest.files;
  var total = files.length;
  if (!total) {
    var empty = { ok: false, complete: false, saved: 0, total: 0, failed: 0, bytesSaved: 0, bytesTotal: 0 };
    report(port, {
      type: 'PDF_DONE', ok: false, complete: false, saved: 0, total: 0,
      failed: 0, bytesSaved: 0, bytesTotal: 0
    });
    return empty;
  }

  var cache = await caches.open(PDF_CACHE);
  var cacheKeys = await cache.keys();
  var have = Object.create(null);
  for (var i = 0; i < cacheKeys.length; i++) have[fullKey(cacheKeys[i].url)] = true;

  var cached = 0;
  var cachedBytes = 0;
  var totalBytes = 0;
  var pending = [];
  for (var j = 0; j < files.length; j++) {
    var file = files[j];
    if (!file || !file.path) continue;
    var size = file.bytes || 0;
    totalBytes += size;
    if (have[pdfKeyFor(file)]) {
      cached++;
      cachedBytes += size;
    } else {
      pending.push(file);
    }
  }

  var failed = 0;
  var next = 0;
  var consecutiveFailures = 0;
  var stopped = false;
  var lastReport = 0;

  function sendProgress(force) {
    var now = Date.now();
    if (!force && now - lastReport < 250) return;
    lastReport = now;
    report(port, {
      type: 'PDF_PROGRESS',
      saved: cached,
      total: total,
      failed: failed,
      bytesSaved: cachedBytes,
      bytesTotal: totalBytes
    });
  }

  sendProgress(true);
  var workers = Math.min(4, pending.length);

  async function worker() {
    while (!stopped) {
      var index = next++;
      if (index >= pending.length) return;
      var item = pending[index];
      var url = pathUrl(item.path);
      var fetchUrl = url + (item.rev ? '?rev=' + encodeURIComponent(item.rev) : '');
      try {
        var res = await fetch(fetchUrl, { cache: 'no-store' });
        if (!res || res.status !== 200) throw new Error('HTTP ' + (res ? res.status : '?'));
        await cache.put(pdfKeyFor(item), res);
        cached++;
        cachedBytes += item.bytes || 0;
        consecutiveFailures = 0;
      } catch (err) {
        failed++;
        consecutiveFailures++;
        if (consecutiveFailures >= 5) stopped = true;
      }
      sendProgress(false);
    }
  }

  var pool = [];
  for (var w = 0; w < workers; w++) pool.push(worker());
  await Promise.all(pool);

  var complete = cached === total;
  if (complete) {
    // Drop old revisions and PDFs that are no longer in the manifest.
    try {
      var valid = Object.create(null);
      for (var v = 0; v < files.length; v++) valid[pdfKeyFor(files[v])] = true;
      var allKeys = await cache.keys();
      for (var k = 0; k < allKeys.length; k++) {
        if (!valid[fullKey(allKeys[k].url)]) await cache.delete(allKeys[k]);
      }
    } catch (err) { /* cleanup is best effort */ }
  }

  var state = {
    ok: failed === 0 && complete,
    complete: complete,
    saved: cached,
    total: total,
    failed: failed,
    bytesSaved: cachedBytes,
    bytesTotal: totalBytes
  };
  report(port, {
    type: 'PDF_DONE',
    ok: state.ok,
    complete: state.complete,
    saved: state.saved,
    total: state.total,
    failed: state.failed,
    bytesSaved: state.bytesSaved,
    bytesTotal: state.bytesTotal
  });
  return state;
}

self.addEventListener('install', function (event) {
  event.waitUntil(saveCore(null).then(function () {
    return self.skipWaiting();
  }));
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (key) {
        if (key.indexOf('geomatch-core-') === 0 && key !== CORE_CACHE) return caches.delete(key);
        if (key.indexOf('geomatch-pdfs-') === 0 && key !== PDF_CACHE) return caches.delete(key);
      }));
    }).then(function () {
      return self.clients.claim();
    })
  );
});

async function handlePage(request, key) {
  var cache = await caches.open(CORE_CACHE);
  try {
    var res = await fetch(request);
    if (res && res.status === 200) cache.put(key, res.clone());
    return res;
  } catch (err) {
    var hit = await cache.match(key);
    if (hit) return hit;
    return new Response(
      '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Offline — GeoSpecs</title><p>This page is not saved for offline use. <a href="./">Open GeoSpecs</a></p>',
      { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
    );
  }
}

async function handleFresh(request, key) {
  var cache = await caches.open(CORE_CACHE);
  try {
    var res = await fetch(request);
    if (res && res.status === 200) cache.put(key, res.clone());
    return res;
  } catch (err) {
    var hit = await cache.match(key);
    if (hit) return hit;
    return new Response('{"products":[]}', {
      status: 503,
      headers: { 'Content-Type': 'application/json; charset=utf-8' }
    });
  }
}

function handleAsset(event, request, key) {
  return caches.open(CORE_CACHE).then(function (cache) {
    return cache.match(key).then(function (cached) {
      var network = fetch(request).then(function (res) {
        if (res && res.status === 200) cache.put(key, res.clone());
        return res;
      }).catch(function () {
        return null;
      });
      if (cached) {
        event.waitUntil(network);
        return cached;
      }
      return network.then(function (res) {
        if (res) return res;
        return new Response('Offline', {
          status: 503,
          headers: { 'Content-Type': 'text/plain; charset=utf-8' }
        });
      });
    });
  });
}

async function handlePdf(request, key) {
  var cache = await caches.open(PDF_CACHE);
  var manifest = await getPdfManifest(false);
  var rel = relativePathFor(request.url);
  var entry = null;
  if (rel) {
    for (var i = 0; i < manifest.files.length; i++) {
      if (manifest.files[i].path === rel) { entry = manifest.files[i]; break; }
    }
  }
  var cacheKey = entry ? pdfKeyFor(entry) : key;
  var hit = await cache.match(cacheKey);
  if (hit) return hit;
  try {
    var res = await fetch(request);
    var cacheable = res && res.status === 200 && !request.headers.has('range');
    if (cacheable) await cache.put(cacheKey, res.clone());
    return res;
  } catch (err) {
    return new Response('This datasheet is not saved for offline use.', {
      status: 503,
      headers: { 'Content-Type': 'text/plain; charset=utf-8' }
    });
  }
}

self.addEventListener('fetch', function (event) {
  var request = event.request;
  if (request.method !== 'GET') return;
  var url;
  try { url = new URL(request.url); } catch (err) { return; }
  if (url.origin !== self.location.origin) return;
  if (url.pathname.indexOf(BASE.pathname) !== 0) return;

  var key = keyFor(request.url);

  if (/\.pdf$/i.test(url.pathname)) {
    event.respondWith(handlePdf(request, key));
    return;
  }
  if (request.mode === 'navigate') {
    event.respondWith(handlePage(request, key));
    return;
  }
  if (url.pathname.indexOf(BASE.pathname + 'data/') === 0 && /\.json$/i.test(url.pathname)) {
    event.respondWith(handleFresh(request, key));
    return;
  }
  var assetKey = key;
  event.respondWith(handleAsset(event, request, assetKey));
});

self.addEventListener('message', function (event) {
  var data = event.data || {};
  var port = event.ports && event.ports[0];
  if (data.type === 'CHECK_CACHE') {
    event.waitUntil(Promise.all([coreStatus(), pdfStatus(true)]).then(function (results) {
      var core = results[0];
      var pdf = results[1];
      report(port, {
        type: 'OFFLINE_STATUS',
        complete: core.complete,
        cached: core.cached,
        total: core.total,
        missing: core.missing,
        coreComplete: core.complete,
        pdfComplete: pdf.complete,
        pdfCached: pdf.cached,
        pdfMissing: pdf.missing,
        pdfTotal: pdf.count,
        pdfBytes: pdf.bytes,
        pdfCachedBytes: pdf.cachedBytes
      });
    }).catch(function () {
      report(port, {
        type: 'OFFLINE_STATUS',
        complete: false,
        cached: 0,
        total: CORE_PATHS.length,
        missing: [],
        coreComplete: false,
        pdfComplete: false,
        pdfCached: 0,
        pdfTotal: 0,
        pdfBytes: 0,
        pdfCachedBytes: 0
      });
    }));
  } else if (data.type === 'CACHE_CORE') {
    event.waitUntil(saveCore(port).catch(function () {
      report(port, {
        type: 'OFFLINE_DONE',
        ok: false,
        complete: false,
        cached: 0,
        total: CORE_PATHS.length,
        failed: []
      });
    }));
  } else if (data.type === 'CACHE_PDFS') {
    event.waitUntil(saveAllPdfs(port).catch(function () {
      report(port, {
        type: 'PDF_DONE',
        ok: false,
        complete: false,
        saved: 0,
        total: 0,
        failed: 0,
        bytesSaved: 0,
        bytesTotal: 0
      });
    }));
  }
});
