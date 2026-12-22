/* GeoMatch offline support: registers the service worker and wires the
   "Download for offline" button in the footer. */
(function () {
  'use strict';

  var btn = document.getElementById('offline-btn');
  var statusEl = document.getElementById('offline-status');
  if (!btn && !statusEl) return;

  if (!('serviceWorker' in navigator) || !('caches' in window) || !window.isSecureContext) {
    if (btn) btn.hidden = true;
    if (statusEl) statusEl.textContent = 'Offline saving is not available in this browser.';
    return;
  }

  function setStatus(text) {
    if (statusEl) statusEl.textContent = text || '';
  }

  function setReady(ready) {
    if (!btn) return;
    btn.hidden = false;
    btn.disabled = !!ready;
    btn.classList.toggle('is-ready', !!ready);
    btn.textContent = ready ? 'Saved for offline' : 'Download for offline';
  }

  // Send a message to the active service worker and collect its replies.
  function sendWorker(type, onMessage) {
    return new Promise(function (resolve, reject) {
      var channel = new MessageChannel();
      var settled = false;
      channel.port1.onmessage = function (e) {
        var msg = e.data || {};
        if (onMessage) onMessage(msg);
        if (!settled && (msg.type === 'OFFLINE_STATUS' || msg.type === 'OFFLINE_DONE')) {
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
    if (state.complete) {
      setReady(true);
      setStatus('All tables are saved for offline use.');
    } else {
      setReady(false);
      setStatus('Saves all tables for offline use.');
    }
  }

  function check() {
    return sendWorker('CHECK_CACHE').then(applyState).catch(function () {
      if (btn) btn.hidden = true;
      setStatus('Offline saving is not available right now.');
    });
  }

  if (btn) {
    btn.hidden = false;
    btn.addEventListener('click', function () {
      if (btn.disabled) return;

      if (navigator.onLine === false) {
        setStatus('You are offline. Connect once to save the tables.');
        sendWorker('CHECK_CACHE').then(function (state) {
          if (state.complete) applyState(state);
        }).catch(function () {});
        return;
      }

      btn.disabled = true;
      btn.textContent = 'Saving…';
      setStatus('Saving tables…');
      sendWorker('CACHE_CORE', function (msg) {
        if (msg.type === 'OFFLINE_PROGRESS') {
          setStatus('Saving tables… ' + msg.done + ' / ' + msg.total);
        }
      }).then(function (res) {
        if (res.ok) {
          setReady(true);
          setStatus('All tables are saved for offline use.');
        } else {
          btn.disabled = false;
          btn.textContent = 'Retry download';
          setStatus('Some files could not be saved. Check your connection and try again.');
        }
      }).catch(function () {
        btn.disabled = false;
        btn.textContent = 'Download for offline';
        setStatus('Could not start the offline save. Reload the page and try again.');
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
        setStatus('Offline saving is not available right now.');
      });
  }

  if (document.readyState === 'complete') start();
  else window.addEventListener('load', start);
})();
