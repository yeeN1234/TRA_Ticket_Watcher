// Polls /api/watches every POLL_INTERVAL_MS and patches the dashboard DOM
// in place. We only touch fields that actually changed so we do not
// disturb hover state, input focus, or animations.
//
// Pauses when the tab is hidden (visibilitychange) and resumes on
// reveal so we are not hammering the server for a tab no one is looking at.

(function () {
  const POLL_INTERVAL_MS = 15000;

  const list = document.querySelector("[data-watch-list]");
  if (!list) return; // empty dashboard or different page

  let timer = null;
  let inFlight = false;

  function setText(el, value) {
    if (el && el.textContent !== String(value)) {
      el.textContent = value;
    }
  }

  function updateStat(name, value) {
    const el = document.querySelector(`[data-stat="${name}"]`);
    setText(el, value);
  }

  function updateRow(row, data) {
    // Status pill: label + css class
    const statusEl = row.querySelector('[data-field="status"]');
    if (statusEl) {
      const prevCss = statusEl.getAttribute("data-status-css");
      const nextCss = data.status.css;
      if (prevCss !== nextCss) {
        statusEl.classList.remove(`status-${prevCss}`);
        statusEl.classList.add(`status-${nextCss}`);
        statusEl.setAttribute("data-status-css", nextCss);
      }
      setText(statusEl, data.status.label);
    }

    // Row tinting: watch-row-<css>
    const prevRowCss = row.getAttribute("data-row-css");
    const nextRowCss = data.status.css;
    if (prevRowCss !== nextRowCss) {
      row.classList.remove(`watch-row-${prevRowCss}`);
      row.classList.add(`watch-row-${nextRowCss}`);
      row.setAttribute("data-row-css", nextRowCss);
    }

    // Last-checked text
    const lastEl = row.querySelector('[data-field="last-check"]');
    setText(lastEl, `最近查詢：${data.last_checked_at_local}`);

    // Snapshot badge
    const badgeEl = row.querySelector('[data-field="snapshot-badge"]');
    if (badgeEl) {
      if (data.summary) {
        badgeEl.classList.remove("muted");
        setText(
          badgeEl,
          `已抓 ${data.summary.row_count} 班 · ${data.summary.checked_at_local}`,
        );
      } else {
        badgeEl.classList.add("muted");
        setText(badgeEl, "尚未抓到資料");
      }
    }
  }

  async function poll() {
    if (inFlight || document.hidden) return;
    inFlight = true;
    try {
      const res = await fetch("/api/watches", { headers: { Accept: "application/json" } });
      if (!res.ok) return;
      const payload = await res.json();
      updateStat("total", payload.stats.total);
      updateStat("running", payload.stats.running);
      updateStat("needs_attention", payload.stats.needs_attention);
      updateStat("changed", payload.stats.changed);
      for (const w of payload.watches) {
        const row = list.querySelector(`[data-watch-id="${w.id}"]`);
        if (row) updateRow(row, w);
      }
    } catch (err) {
      // Network blips are not interesting; just retry next tick.
    } finally {
      inFlight = false;
    }
  }

  function start() {
    if (timer !== null) return;
    timer = setInterval(poll, POLL_INTERVAL_MS);
  }

  function stop() {
    if (timer === null) return;
    clearInterval(timer);
    timer = null;
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      stop();
    } else {
      poll();
      start();
    }
  });

  start();
})();
