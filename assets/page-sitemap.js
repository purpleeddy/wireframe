/* Format "sitemap": the pages, tabs, panels and states of a product as one outline. A name
   unfolds the line that says what its node is for, with the link to its frame; the box
   before a name folds what stands under it. Two levels show at first. The list under the
   tree says the same in words: it is what a screen reader can rely on. */
(() => {
  const {DATA, T, esc, fill} = WF;
  const S = T.sitemap, outline = DATA.outline.sitemap, tree = outline.tree, about = outline.nodes;
  const deep = tree.nodes.filter(node => node.fold && node.depth >= outline.shown).map(node => node.id);     // the branches that start folded
  const lined = tree.nodes.filter(node => node.note).map(node => node.id);
  const folded = new Set(deep), noted = new Set();      // what the reader folded and unfolded outlives a visit to another page
  const count = fill(S.count, {n: tree.nodes.length - 1, levels: tree.x.length - 1});
  let view = null;

  function listHtml(at) {
    const node = tree.nodes[at], item = about[node.id], kids = [];
    for (let i = at + 1; i < tree.nodes.length && tree.nodes[i].depth > node.depth; i++) if (tree.nodes[i].depth === node.depth + 1) kids.push(i);
    return `<li>${item.screen ? `<a href="#screen/${esc(item.screen)}">${esc(item.label)}</a>` : `<b>${esc(item.label)}</b>`}` +
      (node.tail ? ` <span class="meta">${esc(node.tail[0])}</span>` : '') + (item.note ? ` · ${esc(item.note)}` : '') +
      (kids.length ? `<ul>${kids.map(listHtml).join('')}</ul>` : '') + '</li>';
  }
  function show() {
    view.draw();
    document.getElementById('sm_notes').setAttribute('aria-pressed', String(lined.every(id => noted.has(id))));
  }
  // A name unfolds the line under it, and folds it again.
  function open(id) {
    if (!about[id].note) return;
    if (noted.has(id)) noted.delete(id); else noted.add(id);
    show();
  }
  function render(root, arg) {
    if (arg && !about[arg]) return false;
    root.innerHTML = `<div class="document facts sitemap"><div class="intro"><h1>${esc(outline.title)}</h1><p>${esc(outline.intro || '')}</p></div>` +
      `<div class="tree-room"><div class="tree-fit"><div class="controls"><button type="button" id="sm_unfold">${esc(S.unfold)}</button>` +
      `<button type="button" id="sm_fold">${esc(S.fold)}</button><button type="button" id="sm_notes" aria-pressed="false">${esc(S.notes)}</button></div>` +
      `<div class="tree-scroll"><div id="sm_tree"></div></div></div></div><p class="legend">${esc(S.help)}</p>` +
      `<details class="fold" id="sm_list"><summary><b>${esc(S.list)}</b><span>${esc(count)}</span></summary>` +
      `<ul class="outline">${listHtml(0)}</ul></details>${WF.footer()}</div>`;
    view = WF.tree.mount(document.getElementById('sm_tree'), tree, {name: fill(S.label, {title: outline.title}), folded, noted,
      label: id => about[id].label, href: id => '#sitemap/' + id, go: id => '#screen/' + about[id].screen, open});
    if (arg) {      // a link to a node shows it with its line unfolded
      view.reveal(arg);
      if (about[arg].note) noted.add(arg);
    }
    show();
    document.getElementById('sm_unfold').addEventListener('click', () => { folded.clear(); show(); });
    document.getElementById('sm_fold').addEventListener('click', () => {
      folded.clear();
      deep.forEach(id => folded.add(id));
      show();
    });
    document.getElementById('sm_notes').addEventListener('click', () => {
      const all = lined.every(id => noted.has(id));
      noted.clear();
      if (!all) lined.forEach(id => noted.add(id));
      show();
    });
    // a frame opened from here returns to its node, or to the list
    root.firstElementChild.addEventListener('click', event => {
      const link = event.target.closest('a[href^="#screen/"]');
      if (link) WF.leave(link.dataset.of ? '#sitemap/' + link.dataset.of : '#sitemap', T.single.back_sitemap);
    });
  }
  // A printed site map is whole: every branch and every line unfolded, and as it was afterwards.
  let before = null;
  window.addEventListener('beforeprint', () => {
    if (!view || !document.getElementById('sm_tree')) return;
    before = [new Set(folded), new Set(noted)];
    folded.clear();
    lined.forEach(id => noted.add(id));
    show();
  });
  window.addEventListener('afterprint', () => {
    if (!before || !document.getElementById('sm_tree')) return;
    noted.clear();
    before[0].forEach(id => folded.add(id));
    before[1].forEach(id => noted.add(id));
    before = null;
    show();
  });

  WF.page('sitemap', {nav: T.nav.sitemap, render});
})();
