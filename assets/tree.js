/* A tree that folds. The build has measured every label and fixed the column of each level,
   the track of each connector and the room above each node; this file only decides which
   rows show and where each one stands, with those numbers. Every text carries its measured
   width, so the drawing holds when the reader's machine substitutes another font. It knows
   nodes, not what they stand for: the page gives the label, the link and what opening does.
   A tree by level takes the width of a wider window, up to the build's cap: the spare width
   goes to the room before the line at the right edge, so columns and connectors stay as
   measured. An outline has a row per node and, under a row, a line that the page unfolds. */
WF.tree = (() => {
  const {esc} = WF;
  let live = null;        // draws the tree that is on the page again when the window changes its width
  window.addEventListener('resize', () => { if (live) live(); });

  // options: label(id), href(id), open(id, element), name (what a screen reader calls the tree),
  // folded (a Set of node ids, owned by the page), marked() (the Set of ids to highlight, or null);
  // an outline also takes noted (the Set of ids whose line shows) and go(id) (where the link after a line leads).
  function mount(host, G, options) {
    const lined = G.indent > 0;                 // an outline
    const fit = host.closest('.tree-fit');      // the block that takes the tree's width: the controls stand in it, above the tree
    const nodes = G.nodes.map(node => ({...node, kids: [], up: null, x: G.x[node.depth]}));
    const byId = new Map(nodes.map(node => [node.id, node]));
    const trail = [];
    nodes.forEach(node => {       // the list is parents before children, each with its level
      trail.length = node.depth;
      node.up = trail[node.depth - 1] || null;
      if (node.up) node.up.kids.push(node);
      trail.push(node);
    });
    const root = nodes[0], folded = options.folded;
    const shown = node => folded.has(node.id) ? [] : node.kids;
    const noted = node => lined && node.note && options.noted.has(node.id);
    let current = root.id, list = [];

    // A tree by level: a row per node that shows nothing under it; a branch stands on the row
    // of its first child, and the room above a row is the largest any node starting on it asks
    // for. An outline: a row per node, and a line that shows under a row moves the next one down.
    function rows() {
      let y = G.top, first = true, line = 0;
      list = [];
      (function place(node, room) {
        room = Math.max(room, node.gap);
        const kids = shown(node);
        list.push(node);
        if (lined || !kids.length) {
          y += first ? 0 : G.pitch + room + line;
          first = false;
          node.at = y;
          line = noted(node) ? G.line : 0;
        }
        kids.forEach((kid, i) => place(kid, lined || i ? 0 : room));
        if (kids.length && !lined) node.at = kids[0].at;
      })(root, 0);
      return y + line + Math.floor(G.pitch / 2) + G.pad;
    }
    // The measured width, or the width of the room up to the build's cap when a line stands at
    // the right edge and can move there. The block with the controls takes the same width. In
    // a room narrower than the tree the block keeps the room's width and the tree scrolls.
    function width() {
      const room = fit ? fit.parentElement.clientWidth : 0;
      const w = G.tail ? Math.max(G.w, Math.min(room, G.fill)) : G.w;
      if (fit) fit.style.width = room >= G.w ? `${w}px` : '';
      return w;
    }
    const run = (x, y, size, text, width, cls) => `<text x="${x}" y="${(y + size * 0.36).toFixed(1)}" font-size="${size}" ` +
      `${cls ? `class="${cls}" ` : ''}textLength="${width}" lengthAdjust="spacingAndGlyphs">${esc(text)}</text>`;

    function draw() {
      const inside = host.contains(document.activeElement), marked = options.marked ? options.marked() : null;
      const h = rows(), w = width(), edge = w - G.pad;
      const out = [`<svg xmlns="http://www.w3.org/2000/svg" class="tree" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" ` +
        `role="tree" aria-label="${esc(options.name)}">`];
      G.heads.forEach(([text, width], depth) => out.push(run(G.x[depth], G.head - 14, G.small, text, width, 'head')));
      if (G.tail) out.push(run(edge - G.tail[1], G.head - 14, G.small, G.tail[0], G.tail[1], 'head'));
      const rules = lined ? [] : [`M${G.pad} ${G.head + 0.5}H${edge}`], wires = [], marks = [], items = [], lines = [];
      list.forEach(node => {
        const y = node.at, kids = shown(node), branch = node.kids.length > 0;
        const at = lined ? node.x + G.box + G.box_gap : node.x;       // where the label starts
        // the fold box of a branch: before the label of an outline, after it in a tree by level
        const x = lined ? node.x + 0.5 : Math.round(node.x + node.w + G.box_gap) + 0.5, mid = x + G.box / 2;
        if (kids.length && lined) {         // down from the box, then across to the label of a leaf or the box of a branch
          const trunk = node.x + Math.floor(G.box / 2) + 1.5;
          wires.push(`M${trunk} ${y + G.box / 2 + 1.5}V${kids[kids.length - 1].at + 0.5}` +
            kids.map(kid => `M${trunk} ${kid.at + 0.5}H${kid.kids.length ? kid.x - 3 : kid.x + G.box + G.box_gap - G.clear}`).join(''));
        } else if (kids.length) {
          const track = G.track[node.depth + 1] + 0.5, last = kids[kids.length - 1];
          wires.push(`M${x + G.box} ${y + 0.5}H${kids[0].x - G.clear}` + (last.at > y ? `M${track} ${y + 0.5}V${last.at + 0.5}` : '') +
            kids.slice(1).map(kid => `M${track} ${kid.at + 0.5}H${kid.x - G.clear}`).join(''));
        }
        if (branch) {
          marks.push(`<g class="fold" data-fold="${esc(node.id)}" aria-hidden="true"><rect class="reach" x="${x - 6}" y="${y - 11}" width="${G.box + 12}" height="22"/>` +
            `<rect x="${x}" y="${y - G.box / 2 + 0.5}" width="${G.box}" height="${G.box}"/>` +
            `<path d="M${x + 3} ${y + 0.5}H${x + G.box - 3}${kids.length ? '' : `M${mid} ${y - 2}V${y + 3}`}"/>` +
            (kids.length || lined ? '' : run(x + G.box + G.clear, y, G.small, node.fold[0], node.fold[1], 'quiet')) + '</g>');
        }
        // After the label: in an outline the word of the node, which says what it hides when it is folded;
        // in a tree by level the line at the right edge of a leaf's row, tied to its label by a rule under the row.
        const tail = lined ? (branch && !kids.length ? node.fold : node.tail) : branch ? null : node.tail;
        const reach = lined ? node.w + 2 * G.clear + (tail ? G.after + tail[1] : 0) : branch ? node.w + 2 * G.clear : edge + 2 * G.clear - node.x;
        if (!lined && !branch) rules.push(`M${node.x} ${y + G.pitch / 2 + 0.5}H${edge}`);
        items.push(`<a class="tn${marked && marked.has(node.id) ? ' found' : ''}" id="${esc(node.id)}" href="${esc(options.href(node.id))}" role="treeitem" ` +
          `aria-level="${node.depth + 1}"${branch ? ` aria-expanded="${kids.length > 0}"` : ''}${lined ? '' : ' aria-haspopup="dialog"'} ` +
          `tabindex="${node.id === current ? 0 : -1}" data-y="${y}">` +
          `<rect class="bg" x="${at - G.clear}" y="${y - 11}" width="${reach.toFixed(1)}" height="22"/>` +
          `<rect class="bar" x="${at - G.clear}" y="${y - 11}" width="3" height="22"/>` +
          run(at, y, G.size, options.label(node.id), node.w, (lined ? node.bold : branch) ? 'branch' : '') +
          (tail ? run(lined ? at + node.w + G.after : edge - tail[1], y, G.small, tail[0], tail[1], 'quiet') : '') + '</a>');
        if (noted(node)) {      // the line under the row, and at the end of the row the link to what the node shows
          lines.push(run(at, y + G.line, G.note, node.note[0], node.note[1], 'note') + (node.link ? `<a class="go" data-of="${esc(node.id)}" href="${esc(options.go(node.id))}">` +
            `${run(at + node.w + G.after + (tail ? tail[1] : 0) + G.link[2], y, G.small, G.link[0], G.link[1])}</a>` : ''));
        }
      });
      host.innerHTML = out.join('') + `<path class="rule" d="${rules.join('')}"/><path class="wire" d="${wires.join('')}"/>` +
        marks.join('') + items.join('') + lines.join('') + '</svg>';
      if (inside) focus(current);
    }
    const element = id => host.querySelector(`a.tn[id="${CSS.escape(id)}"]`);
    // One node is the stop of the Tab key: the one that had the focus last.
    function stop(id) {
      const previous = element(current), next = element(id);
      if (previous) previous.setAttribute('tabindex', '-1');
      current = id;
      if (next) next.setAttribute('tabindex', '0');
      return next;
    }
    function focus(id) {
      const next = stop(id);
      if (next) next.focus();
    }
    host.addEventListener('focus', event => {      // however a node got the focus, the Tab stop follows it
      const item = event.target.closest && event.target.closest('a.tn');
      if (item && item.id !== current) stop(item.id);
    }, true);
    // Unfold everything above a node, so that it shows.
    function reveal(id) {
      for (let node = byId.get(id).up; node; node = node.up) folded.delete(node.id);
      current = id;
    }
    function fold(id, on) {
      if (on) folded.add(id); else folded.delete(id);
      // a node that folds away hands the focus to the branch that hides it
      for (let node = byId.get(current); node; node = node.up) if (node.up && folded.has(node.up.id)) current = node.up.id;
      draw();
    }

    host.addEventListener('click', event => {
      const box = event.target.closest('.fold'), item = event.target.closest('a.tn');
      if (box) fold(box.dataset.fold, !folded.has(box.dataset.fold));
      if (!item || event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;      // a modified click opens the link as the browser does
      event.preventDefault();
      focus(item.id);
      options.open(item.id, item);
    });
    host.addEventListener('keydown', event => {
      const item = event.target.closest('a.tn');
      if (!item) return;
      const node = byId.get(item.id), at = list.indexOf(node), open = shown(node).length > 0;
      const to = {ArrowDown: list[at + 1], ArrowUp: list[at - 1], Home: list[0], End: list[list.length - 1],
        ArrowRight: open ? node.kids[0] : null, ArrowLeft: open ? null : node.up}[event.key];
      if (event.key === ' ') options.open(node.id, item);
      else if (event.key === 'ArrowRight' && node.kids.length && !open) fold(node.id, false);
      else if (event.key === 'ArrowLeft' && open) fold(node.id, true);
      else if (to) focus(to.id);
      else if (!(event.key in {ArrowDown: 1, ArrowUp: 1, ArrowRight: 1, ArrowLeft: 1})) return;
      event.preventDefault();
    });

    draw();
    live = () => { if (host.isConnected) draw(); };
    return {draw, focus, reveal, element, branches: nodes.filter(node => node.kids.length).map(node => node.id), under: id => {
      const all = [];
      (function walk(node) { node.kids.forEach(kid => { all.push(kid.id); walk(kid); }); })(byId.get(id));
      return all;
    }, root: root.id, parent: id => byId.get(id).up && byId.get(id).up.id, rows: () => list.map(node => ({id: node.id, y: node.at}))};
  }

  return {mount};
})();
