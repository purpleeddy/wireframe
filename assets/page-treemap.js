/* Format "treemap": the items as one tree. A label opens the detail of its item, the box
   after a branch folds it, and the search unfolds the way to every match and folds the
   branches that hold none. The list under the tree says the same in words: it is what a
   screen reader can rely on. */
(() => {
  const {DATA, T, esc, fill} = WF;
  const F = WF.facts, M = T.treemap, outline = DATA.outline.treemap, tree = outline.tree;
  const ids = new Set(tree.nodes.map(node => node.id));
  F.homes.treemap = ids;
  const levels = tree.x.length;
  const folded = new Set();       // the folds outlive a visit to another page
  let kept = null;                // the folds the reader had before searching
  let query = '', found = null, view = null;

  function listHtml(id) {
    const kids = tree.nodes.filter(node => node.id !== outline.root && F.items[node.id].parent === id);
    return `<li><a href="#treemap/${esc(id)}">${esc(F.items[id].label)}</a> <span class="meta">${esc(F.items[id].basis)}</span>` +
      (kids.length ? `<ul>${kids.map(kid => listHtml(kid.id)).join('')}</ul>` : '') + '</li>';
  }
  function open(id, from) {
    WF.say(T.facts.title, F.detail(id, 'treemap', true), from);
  }
  // Searching sets the folds: the way to each match is open, a branch with no match under it is shut.
  function search(text) {
    const wanted = F.words(text);
    if (wanted.length && !kept) kept = new Set(folded);
    query = text;
    found = wanted.length ? new Set([...ids].filter(id => F.matches(id, wanted))) : null;
    if (found || kept) folded.clear();
    if (found) view.branches.filter(id => !view.under(id).some(under => found.has(under))).forEach(id => folded.add(id));
    else if (kept) { kept.forEach(id => folded.add(id)); kept = null; }
    show();
  }
  function show() {
    view.draw();
    const none = found !== null && found.size === 0;
    document.getElementById('tm_tree').hidden = none;
    document.getElementById('tm_empty').hidden = !none;
    document.getElementById('tm_status').textContent = found ? fill(M.found, {n: found.size, m: ids.size}) : fill(M.count, {n: ids.size, levels});
  }
  function render(root, arg) {
    if (arg && !ids.has(arg)) return false;
    root.innerHTML = `<div class="document facts treemap fills" style="--fill:${tree.fill}"><div class="intro"><h1>${esc(outline.title)}</h1><p>${esc(outline.intro || '')}</p></div>` +
      `<div class="tree-room"><div class="tree-fit"><div class="controls"><input type="search" id="tm_search" placeholder="${esc(T.facts.search)}" aria-label="${esc(T.facts.search)}" value="${esc(query)}">` +
      `<button type="button" id="tm_unfold">${esc(M.unfold)}</button><button type="button" id="tm_fold">${esc(M.fold)}</button>` +
      `<output id="tm_status" role="status" style="margin-right:${tree.pad}px"></output></div>` +
      `<div class="tree-scroll"><div id="tm_tree"></div></div></div></div><p id="tm_empty" hidden>${esc(M.empty)}</p>` +
      `<p class="legend">${esc(M.help)}</p><p class="legend">${esc(T.facts.structure)}</p>` +
      `<details class="fold" id="tm_list"><summary><b>${esc(M.list)}</b><span>${esc(fill(M.count, {n: ids.size, levels}))}</span></summary>` +
      `<ul class="outline">${listHtml(outline.root)}</ul></details>${WF.footer()}</div>`;
    view = WF.tree.mount(document.getElementById('tm_tree'), tree, {name: fill(M.label, {title: outline.title}), folded,
      label: id => F.items[id].label, href: id => '#treemap/' + id, marked: () => found, open});
    if (arg) view.reveal(arg);
    show();
    const box = document.getElementById('tm_search');
    box.addEventListener('input', () => search(box.value));
    box.addEventListener('keydown', event => {       // Enter goes to the first match
      const first = found && tree.nodes.find(node => found.has(node.id));
      if (event.key === 'Enter' && first) view.focus(first.id);
    });
    document.getElementById('tm_unfold').addEventListener('click', () => { folded.clear(); show(); });
    document.getElementById('tm_fold').addEventListener('click', () => {
      folded.clear();
      view.branches.filter(id => id !== view.root).forEach(id => folded.add(id));
      show();
    });
    if (arg) open(arg, view.element(arg));
  }
  // A printed tree is whole: every branch unfolded, and folded again afterwards.
  let before = null;
  window.addEventListener('beforeprint', () => {
    if (!view || !document.getElementById('tm_tree')) return;
    before = new Set(folded);
    folded.clear();
    show();
  });
  window.addEventListener('afterprint', () => {
    if (!before || !document.getElementById('tm_tree')) return;
    before.forEach(id => folded.add(id));
    before = null;
    show();
  });

  WF.page('treemap', {nav: T.nav.treemap, render});
})();
