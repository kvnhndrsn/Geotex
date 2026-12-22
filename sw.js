/* GeoMatch service worker.
   Saves the app shell, all four data files, logos, fonts and the PDF viewer
   on install so the tables work without a connection.
   Bump CORE_CACHE when the precache list changes. */
'use strict';

var CORE_CACHE = 'geomatch-core-2026-12-22-4';
var PDF_CACHE = 'geomatch-pdfs-v1';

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
      '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Offline — GeoMatch</title><p>This page is not saved for offline use. <a href="./">Open GeoMatch</a></p>',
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
  var hit = await cache.match(key);
  if (hit) return hit;
  try {
    var res = await fetch(request);
    var cacheable = res && res.status === 200 && !request.headers.has('range');
    if (cacheable) await cache.put(key, res.clone());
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
    event.waitUntil(coreStatus().then(function (state) {
      report(port, {
        type: 'OFFLINE_STATUS',
        complete: state.complete,
        cached: state.cached,
        total: state.total,
        missing: state.missing
      });
    }).catch(function () {
      report(port, {
        type: 'OFFLINE_STATUS',
        complete: false,
        cached: 0,
        total: CORE_PATHS.length,
        missing: []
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
  }
});
