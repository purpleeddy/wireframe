/* Format "screens": the overview in use order, the gallery of every frame, and the
   overlay a strip cell opens. Groups, boards, strips, rows and detail lists all come from
   the project's outline. */
(() => {
  const {DATA, T, esc, fill, pad2, screens} = WF;
  const outline = DATA.outline.screens;
  const touch = DATA.project.touch;     // tall frames are read at their own size, so a board becomes a row of them
  const strips = [];              // the cells of each strip, in the order the overview draws them
  let open = null;                // the cell the overlay shows: {strip, i, from}
  const GAP = 16;                 // between two frames of a row
  const BESIDE = 340;             // the least width zone notes take beside the first line of a row; with less they fold under it
  const LONG = 120, SHORT = 24;   // how much longer than the glass a screen is before its row draws it whole, or offers to

  // ---- overview ----------------------------------------------------------
  function stripHtml(board) {
    const cells = board.strip.cells, k = strips.push(cells) - 1;
    return `<div class="strip${WF.tall(screens.get(cells[0].screen)) ? ' tall' : ''}" id="s-${esc(board.screen)}"><div class="meta">${esc(board.strip.label)} · ${esc(T.overview.strip_help)}</div><ol>` +
      cells.map((cell, i) => {
        const screen = screens.get(cell.screen);
        return `<li id="c-${esc(board.screen)}-${i}"><a href="#screen/${esc(cell.screen)}" data-strip="${k}" data-i="${i}" aria-haspopup="dialog">` +
          `${WF.image(screen, '')}<b>${esc(cell.label)}</b><span>${esc(cell.note || '')}</span><small>${esc(cell.screen)}</small></a></li>`;
      }).join('') + '</ol></div>';
  }
  function detailsHtml(group) {
    const modes = Object.keys(T.mode_groups).filter(mode => group.details.some(id => screens.get(id).mode === mode));
    const count = mode => group.details.filter(id => screens.get(id).mode === mode).length;
    const rows = modes.map(mode => group.details.filter(id => screens.get(id).mode === mode).map(id => {
      const screen = screens.get(id);
      return `<li id="d-${esc(group.id)}-${esc(id)}"><span>${esc(T.mode_groups[mode])}</span><a href="#screen/${esc(id)}">${esc(screen.title)}</a>` +
        `<span>${esc(screen.purpose)}</span><small>${esc(id)}</small></li>`;
    }).join('')).join('');
    return `<details class="fold" id="d-${esc(group.id)}"><summary><b>${esc(T.overview.details)}</b>` +
      `<span>${esc(modes.map(mode => `${T.mode_groups[mode]} ${count(mode)}`).join(' · '))}</span></summary><ul>${rows}</ul></details>`;
  }

  // ---- a row: the screen of a board, then its other frames, each once and at reading size ----
  // The caption strip of every frame is cut; its label stands above it and the row says once that the data is invented.
  const longer = shown => shown.full ? shown.full.h - shown.full.top - (shown.h - shown.top) : 0;
  function cellHtml(board, cell, i) {
    const screen = screens.get(cell.screen), lead = i === 0, extra = longer(screen);
    const full = lead && screen.mode === 'page' && extra >= LONG;        // the lead shows what scrolls; the frames beside it compare on the first screen
    const words = [T.sitemap.kinds[screen.mode], screen.id, screen.only && fill(T.board.only, {canvas: T.canvases[screen.only] || screen.only})];
    const canvas = lead ? '' : screen.canvas;       // the lead shows every canvas of the project; the switch of a paired row moves the others
    return `<div class="cell${lead ? ' lead' : ''}" id="c-${esc(board.screen)}-${i}" data-screen="${esc(screen.id)}" data-crop data-canvas="${esc(canvas)}">` +
      `<div class="cell-label"><div><a href="#screen/${esc(screen.id)}">${esc(cell.label || screen.title)}</a>` +
      `<span class="meta">${esc(words.filter(Boolean).join(' · '))}</span>` +
      (extra >= SHORT ? `<button type="button" class="full-length" aria-pressed="${full}">${esc(T.board.full)}</button>` : '') +
      `</div><p>${esc(cell.note || '')}</p></div>` +
      `<div class="frames">${WF.frames(screen, full, {crop: true, canvas: canvas || null})}</div></div>`;
  }
  function rowHtml(board, step) {
    const screen = screens.get(board.screen), cells = [{screen: board.screen, label: board.label, note: board.note}, ...board.row];
    const canvases = DATA.project.canvases && cells.length > 1 ? DATA.project.canvases : [];
    return `<section class="row" id="b-${esc(board.screen)}" data-screen="${esc(screen.id)}">` +
      `<div class="board-head"><div><div class="meta">${esc([pad2(step), cells.length > 1 && fill(T.row.count, {n: cells.length})].filter(Boolean).join(' · '))}</div>` +
      `<h3>${esc(screen.title)}</h3><p>${esc(board.caption || screen.purpose)}</p>` +
      (DATA.project.data === 'fictional' ? `<p class="notice">${esc(T.row.notice)}</p>` : '') + '</div><div class="board-tools">' +
      (canvases.length ? `<span class="switch" role="group">${canvases.map((name, i) =>
        `<button type="button" data-canvas="${esc(name)}" aria-pressed="${i === 0}">${esc(T.canvases[name] || name)}</button>`).join('')}</span>` : '') +
      `<a class="single" href="#screen/${esc(screen.id)}">${esc(T.board.single)}</a></div></div>` +
      `<div class="row-body"><div class="row-frames">${cells.map((cell, i) => cellHtml(board, cell, i)).join('')}</div>${WF.zoneNotes(screen)}</div>` +
      `<details class="row-notes"><summary>${esc(T.board.notes)} · ${esc(fill(T.row.notes, {zones: screen.zones.length, elements: WF.everyElement(screen).length}))}</summary></details></section>`;
  }
  // Set every row for the width it has: frames to a line and their scale, and the zone notes beside the first line or folded under the row.
  function lay(root) {
    root.querySelectorAll('.row').forEach(row => {
      const body = row.querySelector('.row-body'), cells = [...row.querySelectorAll('.cell')];
      const widths = cells.map(cell => [...cell.querySelectorAll('.drawing')].map(shown =>
        Number(shown.style.getPropertyValue('--w')) || screens.get(cell.dataset.screen).w));
      const laid = WF.plan(body.clientWidth || WF.ROOM, widths.flat(), GAP);
      body.style.setProperty('--per', laid.per);
      body.style.setProperty('--s', laid.scale);
      cells.forEach((cell, i) => {
        const span = Math.min(widths[i].length, laid.per);        // the frames of a pair stand side by side while a line holds two
        cell.style.setProperty('--n', span);
        cell.style.setProperty('--cw', span > 1 ? widths[i].reduce((a, b) => a + b, 0) : Math.max(...widths[i]));
      });
      const beside = laid.spare >= BESIDE, fold = row.querySelector('.row-notes');
      row.classList.toggle('beside', beside);
      (beside ? body : fold).append(row.querySelector('.notes'));
      fold.hidden = beside;
    });
  }
  function bindRows(root) {
    // the switch of a paired row puts its other frames on the other canvas; the lead keeps both
    root.querySelectorAll('.switch button').forEach(button => button.addEventListener('click', () => {
      const row = button.closest('.row');
      row.querySelectorAll('.switch button').forEach(other => other.setAttribute('aria-pressed', String(other === button)));
      row.querySelectorAll('.cell:not(.lead)').forEach(cell => {
        const long = cell.querySelector('.full-length');
        cell.dataset.canvas = button.dataset.canvas;
        WF.redraw(cell, Boolean(long) && long.getAttribute('aria-pressed') === 'true');
      });
      lay(root);
    }));
    WF.follow(() => lay(root));
  }

  function overview(root) {
    strips.length = 0;
    let step = 0;
    const groups = outline.groups.map((group, g) =>
      `<section class="group" id="g-${esc(group.id)}"><div class="group-head"><span>${pad2(g + 1)}</span><div><h2>${esc(group.title)}</h2>` +
      `<p>${esc(group.note || '')}</p></div></div>` +
      group.boards.map(board => touch ? rowHtml(board, ++step) : WF.board(screens.get(board.screen), {id: 'b-' + board.screen, level: 3, caption: board.caption,
        lead: pad2(++step)}) + (board.strip ? stripHtml(board) : '')).join('') +
      (group.details.length ? detailsHtml(group) : '') + '</section>').join('');
    root.innerHTML = `<div class="document overview"><div class="intro"><h1>${esc(DATA.project.title)}</h1><p>${esc(outline.intro || '')}</p></div>` +
      `<nav class="route">${outline.groups.map(group => `<a href="#overview/g-${esc(group.id)}">${esc(group.title)}</a>`).join('')}` +
      `<a class="aside" href="#gallery">${esc(fill(T.overview.gallery_link, {n: DATA.screens.length}))}</a></nav>` +
      groups + WF.footer() + overlayHtml() + '</div>';
    WF.bind(root);
    bindOverview(root);
    if (touch) bindRows(root);
  }
  // A link that leaves the overview first records where it was clicked, so the single
  // view can return to that board, cell or row.
  function anchorOf(link) {
    const holder = link.closest('li[id], .cell[id], .strip[id], .board[id], .row[id], .fold[id], .group[id]');
    return holder ? '#overview/' + holder.id : '#overview';
  }
  function bindOverview(root) {
    root.querySelectorAll('a[href^="#screen/"]').forEach(link => link.addEventListener('click', event => {
      const plain = !(event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button);
      if (link.dataset.strip !== undefined && plain) {
        event.preventDefault();
        show(Number(link.dataset.strip), Number(link.dataset.i), link);
        return;
      }
      WF.leave(link.closest('#overlay') ? anchorOf(open.from) : anchorOf(link), T.single.back_overview);
    }));
    const dialog = WF.dialog(document.getElementById('overlay'));
    document.getElementById('ov-prev').addEventListener('click', () => move(-1));
    document.getElementById('ov-next').addEventListener('click', () => move(1));
    document.getElementById('ov-close').addEventListener('click', () => WF.hide(dialog));
    dialog.addEventListener('keydown', event => {
      if (document.getElementById('note').open) return;       // the note on top owns the keys
      if (event.key === 'ArrowLeft') move(-1);
      if (event.key === 'ArrowRight') move(1);
    });
    dialog.addEventListener('close', () => { if (open && open.from.isConnected) open.from.focus({preventScroll: true}); });
  }

  // ---- overlay: one cell of a strip, large, over the overview ----------------
  function overlayHtml() {
    return `<dialog class="overlay" id="overlay" aria-labelledby="ov-title"><div class="dialog-bar"><div class="pos"><ol class="dots" id="ov-dots"></ol>` +
      `<span id="ov-count"></span></div><div class="ov-nav"><button type="button" id="ov-prev" aria-label="${esc(T.overlay.prev)}">←</button>` +
      `<button type="button" id="ov-next" aria-label="${esc(T.overlay.next)}">→</button><a id="ov-single" href="#overview">${esc(T.board.single)}</a>` +
      `<button type="button" id="ov-close">${esc(T.overlay.close)}</button></div></div>` +
      `<div class="ov-head"><div class="meta" id="ov-label"></div><h3 id="ov-title"></h3><p id="ov-note"></p></div>` +
      `<div class="ov-body" id="ov-body"></div><p class="help">${esc(T.overlay.help)}</p></dialog>`;
  }
  function show(strip, i, from) {
    const cells = strips[strip], cell = cells[i], screen = screens.get(cell.screen);
    const byId = id => document.getElementById(id);
    open = {strip, i, from};
    byId('ov-label').textContent = [T.modes[screen.mode], screen.id].join(' · ');
    byId('ov-title').textContent = cell.label;
    byId('ov-note').textContent = cell.note || screen.purpose;
    byId('ov-count').textContent = fill(T.overlay.count, {i: i + 1, n: cells.length});
    byId('ov-dots').innerHTML = cells.map((c, j) =>
      `<li><button type="button" data-go="${j}" aria-label="${esc(c.label)}"${j === i ? ' aria-current="true"' : ''}></button></li>`).join('');
    byId('ov-dots').querySelectorAll('button').forEach(dot => dot.addEventListener('click', () => show(strip, Number(dot.dataset.go), from)));
    byId('ov-prev').disabled = i === 0;
    byId('ov-next').disabled = i === cells.length - 1;
    byId('ov-single').setAttribute('href', '#screen/' + cell.screen);
    // the overlay is the one place a tall frame is fitted to the window's height: its bar names the frame, so the strip is cut
    byId('ov-body').innerHTML = WF.drawing(screen, false, {fit: true, crop: WF.tall(screen)});
    byId('ov-body').dataset.screen = screen.id;
    WF.bind(byId('ov-body'));
    WF.show(byId('overlay'));
  }
  function move(by) {
    const next = open.i + by;
    if (next >= 0 && next < strips[open.strip].length) show(open.strip, next, open.from);
  }

  // ---- gallery -------------------------------------------------------------
  function gallery(root) {
    root.innerHTML = `<div class="document"><div class="intro"><h1>${esc(T.gallery.title)}</h1>` +
      `<p>${esc(fill(T.gallery.intro, {n: DATA.screens.length}))}</p></div>` +
      `<div class="controls"><input type="search" id="gallery-search" placeholder="${esc(T.gallery.search)}" aria-label="${esc(T.gallery.search)}"></div>` +
      `<div class="gallery${touch ? ' tall' : ''}">${DATA.screens.map(screen =>
        `<a class="card${WF.tall(screen) ? '' : ' wide'}" href="#screen/${esc(screen.id)}" data-text="${esc([screen.id, screen.title, screen.purpose, T.modes[screen.mode]].join(' ').toLowerCase())}">` +
        `${WF.image(screen, screen.title)}<b>${esc(screen.title)}</b><span>${esc(T.modes[screen.mode])} · ${esc(screen.id)}</span></a>`).join('')}</div>` +
      `<p id="gallery-empty" hidden>${esc(T.gallery.empty)}</p>${WF.footer()}</div>`;
    const cards = [...root.querySelectorAll('.card')];
    cards.forEach(card => card.addEventListener('click', () => WF.leave('#gallery', T.single.back_gallery)));
    root.querySelector('#gallery-search').addEventListener('input', event => {
      const query = event.target.value.trim().toLowerCase();
      cards.forEach(card => { card.hidden = !card.dataset.text.includes(query); });
      root.querySelector('#gallery-empty').hidden = cards.some(card => !card.hidden);
    });
  }

  WF.page('overview', {nav: T.nav.overview, render: overview});
  WF.page('gallery', {nav: T.nav.gallery, render: gallery});
})();
