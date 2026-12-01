/* Format "catalog": the items as a table, a tab per group. A row unfolds to the detail of
   its item; the search and the filters hide the rows that do not fit. Every tab is in the
   page at once, so a printed copy carries all of them with every row unfolded. */
(() => {
  const {DATA, T, esc, fill} = WF;
  const F = WF.facts, C = T.catalog, outline = DATA.outline.catalog;
  const tabOf = new Map(outline.tabs.flatMap(tab => tab.rows.map(([id]) => [id, tab.id])));
  F.homes.catalog = new Set(tabOf.keys());
  const open = new Set(), picks = {};     // unfolded rows, and the value chosen for each filter: both outlive a visit to another page
  let shown = outline.tabs[0].id, query = '';
  const byId = id => document.getElementById(id);
  const cell = (label, html, cls) => `<td${cls ? ` class="${cls}"` : ''} data-label="${esc(label)}">${html}</td>`;

  function rowHtml([id, group], columns) {
    const item = F.items[id];
    return `<tr class="row" id="${esc(id)}"><td class="item"><button type="button" class="rowfold" aria-expanded="false" aria-controls="d_${esc(id)}">${esc(item.label)}</button>` +
      (group ? `<small>${esc(group)}</small>` : '') + '</td>' +
      columns.map(name => cell(name, esc(item.fields[name] ?? T.facts.none))).join('') + cell(T.facts.basis, esc(item.basis), 'basis') + '</tr>' +
      `<tr class="detail" id="d_${esc(id)}" hidden><td colspan="${columns.length + 2}">${F.detail(id, 'catalog', false)}</td></tr>`;
  }
  function panelHtml(tab, i) {
    const item = F.items[tab.id], columns = outline.columns;
    return `<section class="panel" id="cat_p${i}" role="tabpanel" aria-labelledby="${esc(tab.id)}" data-tab="${esc(tab.id)}">` +
      `<p class="lead">${esc(item.what)}</p><table><caption>${esc(item.label)} · ${esc(fill(C.count, {n: tab.rows.length}))}</caption>` +
      `<thead><tr><th scope="col">${esc(C.item)}</th>${columns.map(name => `<th scope="col">${esc(name)}</th>`).join('')}<th scope="col">${esc(T.facts.basis)}</th></tr></thead>` +
      `<tbody>${tab.rows.map(row => rowHtml(row, columns)).join('')}</tbody></table></section>`;
  }
  // Which tab is open, which rows fit the search and the filters, which of them are unfolded,
  // and what the status line says about the open tab.
  function apply() {
    const wanted = F.words(query);
    let rows = [], fits = [];
    outline.tabs.forEach((tab, i) => {
      const on = tab.id === shown, button = byId(tab.id), ids = tab.rows.map(([id]) => id);
      const kept = ids.filter(id => F.matches(id, wanted) && Object.entries(picks).every(([name, value]) => !value || F.items[id].fields[name] === value));
      button.setAttribute('aria-selected', String(on));
      button.setAttribute('tabindex', on ? '0' : '-1');
      byId('cat_p' + i).hidden = !on;
      ids.forEach(id => {
        const unfolded = kept.includes(id) && open.has(id);
        byId(id).hidden = !kept.includes(id);
        byId(id).classList.toggle('open', unfolded);
        byId(id).querySelector('.rowfold').setAttribute('aria-expanded', String(unfolded));
        byId('d_' + id).hidden = !unfolded;
      });
      if (on) [rows, fits] = [ids, kept];
    });
    const narrowed = fits.length < rows.length;
    byId('cat_status').textContent = narrowed ? fill(C.found, {n: fits.length, m: rows.length}) : fill(C.count, {n: rows.length});
    byId('cat_empty').hidden = fits.length > 0;
    const all = byId('cat_all'), every = fits.length > 0 && fits.every(id => open.has(id));
    all.textContent = every ? C.close : C.open;
    all.disabled = !fits.length;
    all.onclick = () => { fits.forEach(id => every ? open.delete(id) : open.add(id)); apply(); };
  }
  function render(root, arg) {
    if (arg && !tabOf.has(arg) && !outline.tabs.some(tab => tab.id === arg)) return false;
    if (tabOf.has(arg)) {         // a link to a row: its tab, with nothing in the way of the row
      shown = tabOf.get(arg);
      open.add(arg);
      query = '';
      Object.keys(picks).forEach(name => delete picks[name]);
    } else if (arg) shown = arg;
    root.innerHTML = `<div class="document facts catalog"><div class="intro"><h1>${esc(outline.title)}</h1><p>${esc(outline.intro || '')}</p></div>` +
      `<div class="tabs" role="tablist" aria-label="${esc(C.tabs)}"${outline.tabs.length < 2 ? ' hidden' : ''}>${outline.tabs.map(tab =>
        `<button type="button" role="tab" id="${esc(tab.id)}" aria-controls="cat_p${outline.tabs.indexOf(tab)}">${esc(F.items[tab.id].label)} <span>${tab.rows.length}</span></button>`).join('')}</div>` +
      `<div class="controls"><input type="search" id="cat_search" placeholder="${esc(T.facts.search)}" aria-label="${esc(T.facts.search)}" value="${esc(query)}">` +
      outline.filters.map((filter, i) => `<label>${esc(filter.field)} <select id="cat_f${i}"><option value="">${esc(C.all)}</option>${filter.values.map(value =>
        `<option${picks[filter.field] === value ? ' selected' : ''}>${esc(value)}</option>`).join('')}</select></label>`).join('') +
      `<button type="button" id="cat_all"></button><output id="cat_status" role="status"></output></div>` +
      outline.tabs.map(panelHtml).join('') + `<p id="cat_empty" hidden>${esc(C.empty)}</p>` +
      `<p class="legend">${esc(T.facts.structure)}</p>${WF.footer()}</div>`;
    apply();
    const tabs = [...root.querySelectorAll('[role=tab]')];
    const pick = (button, focus) => { shown = button.id; apply(); if (focus) button.focus(); };
    tabs.forEach((button, i) => {
      button.addEventListener('click', () => pick(button));
      button.addEventListener('keydown', event => {
        const to = {ArrowRight: tabs[i + 1] || tabs[0], ArrowLeft: tabs[i - 1] || tabs[tabs.length - 1], Home: tabs[0], End: tabs[tabs.length - 1]}[event.key];
        if (!to) return;
        event.preventDefault();
        pick(to, true);
      });
    });
    byId('cat_search').addEventListener('input', event => { query = event.target.value; apply(); });
    outline.filters.forEach((filter, i) => byId('cat_f' + i).addEventListener('change', event => { picks[filter.field] = event.target.value; apply(); }));
    // A row unfolds from its button, or from anywhere on the row.
    root.querySelectorAll('tr.row').forEach(row => row.addEventListener('click', () => {
      if (open.has(row.id)) open.delete(row.id); else open.add(row.id);
      apply();
    }));
  }
  // A printed catalog is whole: every tab, every row and every detail. The screen comes back afterwards.
  window.addEventListener('beforeprint', () => document.querySelectorAll('.catalog .panel, .catalog tr').forEach(part => { part.hidden = false; }));
  window.addEventListener('afterprint', () => { if (document.querySelector('.catalog')) apply(); });

  WF.page('catalog', {nav: T.nav.catalog, render});
})();
