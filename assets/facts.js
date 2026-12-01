/* What the fact pages share: the detail of an item (what it is, what in it is the author's
   own, its source rows, the items related to it), links between the pages that show the
   same item, and the search. The line that says what an item rests on comes from the build. */
WF.facts = (() => {
  const {DATA, T, esc} = WF;
  const F = T.facts, items = DATA.items;
  const homes = {};       // page name -> the ids it shows; each fact page adds its own

  const plain = text => String(text).normalize('NFC').toLowerCase();
  // Everything of an item a reader may search for.
  const haystack = new Map(Object.entries(items).map(([id, item]) => [id, plain([id, item.label, item.what, item.basis,
    ...Object.values(item.fields), ...item.own, ...item.sources.flatMap(row => [DATA.sources[row.id].title, row.supports, row.limit])].join(' '))]));
  const words = query => plain(query).split(/\s+/).filter(Boolean);
  const matches = (id, wanted) => wanted.every(word => haystack.get(id).includes(word));

  function path(id) {
    const labels = [];
    for (let at = items[id].parent; at; at = items[at].parent) labels.unshift(items[at].label);
    return labels;
  }
  // A link to an item on the page that is open, or on another page that shows it; its plain label when none does.
  function link(id, page) {
    const home = [page, ...Object.keys(homes)].find(name => homes[name] && homes[name].has(id));
    return home ? `<a href="#${home}/${esc(id)}">${esc(items[id].label)}</a>` : esc(items[id].label);
  }
  // `whole` adds what a table row already shows: the label, the basis line and the fields.
  function detail(id, page, whole) {
    const item = items[id];
    const sources = item.sources.map(WF.sourceHtml).join('');
    const fields = Object.entries(item.fields).map(([name, value]) => `<dt>${esc(name)}</dt><dd>${esc(value)}</dd>`).join('');
    const other = Object.keys(homes).find(name => name !== page && homes[name].has(id));
    return `<div class="meta">${esc([...path(id), ''].join(' › '))}<a href="#${page}/${esc(id)}">${esc(id)}</a></div>` +
      (whole ? `<h2 id="note-title">${esc(item.label)}</h2><p class="meta" data-part="basis">${esc(item.basis)}</p>` : '') +
      `<h3>${esc(F.what)}</h3><p data-part="what">${esc(item.what)}</p>` +
      (whole && fields ? `<dl class="fields">${fields}</dl>` : '') +
      (item.own.length ? `<h3>${esc(F.own_items)}</h3><ul data-part="own">${item.own.map(entry => `<li>${esc(entry)}</li>`).join('')}</ul>` : '') +
      `<h3>${esc(F.sources)}</h3><div data-part="sources">${sources || `<p>${esc(F.no_sources)}</p>`}</div>` +
      (item.related.length ? `<h3>${esc(F.related)}</h3><ul data-part="related">${item.related.map(to => `<li>${link(to, page)}</li>`).join('')}</ul>` : '') +
      (other ? `<p class="elsewhere"><a href="#${other}/${esc(id)}">${esc(F['in_' + other])}</a></p>` : '');
  }

  return {items, homes, words, matches, path, link, detail};
})();
