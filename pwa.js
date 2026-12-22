/* GeoMatch offline support: registers the service worker, checks that the
   app shell is saved, and wires the "Download all datasheets" button. */
(function () {
  'use strict';

  var btn = document.getElementById('offline-btn');
  var coreEl = document.getElementById('offline-status');
  var warningEl = document.getElementById('offline-warning');
  var pdfEl = document.getElementById('offline-pdf-status');
  if (!btn && !coreEl) return;

  if (!('serviceWorker' in navigator) || !('caches' in window) || !window.isSecureContext) {
    if (btn) btn.hidden = true;
    if (coreEl) coreEl.textContent = 'Offline saving is not available in this browser.';
    return;
  }

  function setCore(text) {
    if (coreEl) coreEl.textContent = text || '';
  }

  function setPdfStatus(text) {
    if (pdfEl) pdfEl.textContent = text || '';
  }

  function setWarning(text) {
    if (warningEl) warningEl.textContent = text || '';
  }

  function fmtCount(value) {
    return Number(value || 0).toLocaleString('en-US');
  }

  function fmtSize(bytes) {
    var n = bytes || 0;
    var mb = n / 1048576;
    if (mb >= 10) return Math.round(mb) + ' MB';
    if (mb >= 1) return mb.toFixed(1) + ' MB';
    return Math.max(1, Math.round(n / 1024)) + ' KB';
  }

  function setButton(label, disabled, ready) {
    if (!btn) return;
    btn.hidden = false;
    btn.disabled = !!disabled;
    btn.classList.toggle('is-ready', !!ready);
    btn.textContent = label;
  }

  // Send a message to the active service worker and collect its replies.
  function sendWorker(type, onMessage) {
    return new Promise(function (resolve, reject) {
      var channel = new MessageChannel();
      var settled = false;
      channel.port1.onmessage = function (e) {
        var msg = e.data || {};
        if (onMessage) onMessage(msg);
        if (!settled && (msg.type === 'OFFLINE_STATUS' || msg.type === 'OFFLINE_DONE' || msg.type === 'PDF_DONE')) {
          settled = true;
          resolve(msg);
        }
      };
      navigator.serviceWorker.ready.then(function (reg) {
        var worker = reg.active || reg.waiting || reg.installing;
        if (!worker) {
          reject(new Error('No service worker'));
          return;
        }
        worker.postMessage({ type: type }, [channel.port2]);
      }).catch(reject);
    });
  }

  function applyState(state) {
    if (!state) return;

    if (state.pdfTotal > 0) {
      if (state.pdfComplete) {
        setWarning('All ' + fmtCount(state.pdfTotal) + ' datasheets are saved for offline use.');
      } else if (state.pdfCached > 0) {
        var left = state.pdfTotal - state.pdfCached;
        var leftBytes = Math.max(0, (state.pdfBytes || 0) - (state.pdfCachedBytes || 0));
        setWarning(fmtCount(left) + ' of ' + fmtCount(state.pdfTotal) + ' datasheets still to download (about ' +
          fmtSize(leftBytes) + '). Use Wi-Fi and keep the app open.');
      } else {
        setWarning('Download all ' + fmtCount(state.pdfTotal) + ' datasheets for offline use. This adds about ' +
          fmtSize(state.pdfBytes) + '. Use Wi-Fi and keep the app open.');
      }
    }

    if (state.pdfComplete) {
      setButton('All datasheets saved', true, true);
      setPdfStatus('');
    } else {
      setButton(state.pdfCached > 0 ? 'Download remaining datasheets' : 'Download all datasheets', false, false);
      setPdfStatus('');
    }

    if (state.coreComplete) {
      setCore('Tables, logos and viewer are saved automatically.');
    } else if (navigator.onLine === false) {
      setCore('Connect once to finish saving tables, logos and viewer.');
    } else {
      setCore('Saving tables, logos and viewer…');
    }
  }

  function check() {
    return sendWorker('CHECK_CACHE').then(function (state) {
      if (!state.coreComplete && navigator.onLine !== false) {
        setCore('Saving tables, logos and viewer…');
        return sendWorker('CACHE_CORE').then(function () {
          return sendWorker('CHECK_CACHE');
        });
      }
      return state;
    }).then(applyState).catch(function () {
      if (btn) btn.hidden = true;
      setCore('Offline saving is not available right now.');
    });
  }

  if (btn) {
    btn.hidden = false;
    btn.addEventListener('click', function () {
      if (btn.disabled) return;

      if (navigator.onLine === false) {
        setPdfStatus('You are offline. Connect to Wi-Fi to download datasheets.');
        return;
      }

      if (navigator.storage && navigator.storage.persist) {
        try { navigator.storage.persist().catch(function () {}); } catch (err) {}
      }

      btn.disabled = true;
      btn.classList.remove('is-ready');
      btn.textContent = 'Saving PDFs…';
      setPdfStatus('Starting datasheet download…');

      sendWorker('CACHE_PDFS', function (msg) {
        if (msg.type === 'PDF_PROGRESS') {
          btn.textContent = 'Saving PDFs…';
          setPdfStatus('Saved ' + fmtCount(msg.saved) + ' of ' + fmtCount(msg.total) +
            ' PDFs — ' + fmtSize(msg.bytesSaved) + ' of ' + fmtSize(msg.bytesTotal) +
            (msg.failed ? ' (' + fmtCount(msg.failed) + ' failed)' : ''));
        }
      }).then(function (res) {
        if (res.ok && res.complete) {
          setButton('All datasheets saved', true, true);
          setWarning('All ' + fmtCount(res.total) + ' datasheets are saved for offline use.');
          setPdfStatus('All datasheets are saved for offline use.');
        } else {
          setButton(res.saved > 0 ? 'Continue downloading datasheets' : 'Retry download', false, false);
          var text = 'Saved ' + fmtCount(res.saved) + ' of ' + fmtCount(res.total) + ' PDFs.';
          if (res.failed > 0) text += ' Some files failed.';
          text += ' Connect to Wi-Fi and try again.';
          setPdfStatus(text);
        }
      }).catch(function () {
        setButton('Download all datasheets', false, false);
        setPdfStatus('Could not start the download. Reload the page and try again.');
      });
    });
  }

  window.addEventListener('online', function () { check(); });

  var started = false;
  function start() {
    if (started) return;
    started = true;
    navigator.serviceWorker.register('sw.js', { scope: './' })
      .then(function () { return navigator.serviceWorker.ready; })
      .then(function () { return check(); })
      .catch(function () {
        if (btn) btn.hidden = true;
        setCore('Offline saving is not available right now.');
      });
  }

  if (document.readyState === 'complete') start();
  else window.addEventListener('load', start);
})();
