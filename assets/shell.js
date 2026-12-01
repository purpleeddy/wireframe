/* Document shell: router, frame boards, element notes. It shows frozen frames and their
   notes; it runs no product logic. Pages are added by the kits that follow this file. */
const WF = (() => {
  const DATA = JSON.parse(document.getElementById('wf-data').textContent);
  const T = DATA.strings;
  const app = document.getElementById('app');
  const pages = {};
  const urls = new Map();
  const screens = new Map(DATA.screens.map(s => [s.id, s]));

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const fill = (text, values) => String(text).replace(/\{(\w+)\}/g, (_, key) => values[key] ?? '');
  const pad2 = n => String(n).padStart(2, '0');

  // A drawing shown as an image is a document of its own and sees no font of the page. When the file
  // carries the measured faces they are stored once and written into each drawing as it is handed out.
  const drawn = svg => DATA.fonts ? svg.replace('<title>', `<style>${DATA.fonts}</style><title>`) : svg;
  const pictureUrl = svg => URL.createObjectURL(new Blob([drawn(svg)], {type: 'image/svg+xml'}));
  // A frame is stored once, by content hash, and handed to every <img> as one object URL.
  function frameUrl(screen) {
    if (!urls.has(screen.frame)) {
      urls.set(screen.frame, pictureUrl(DATA.frames[screen.frame]));
    }
    return urls.get(screen.frame);
  }

  // ---- element notes -----------------------------------------------------
  function basis(ref) {
    const counts = {};
    ref.sources.forEach(row => { const type = DATA.sources[row.id].type; counts[type] = (counts[type] || 0) + 1; });
    const parts = Object.keys(T.basis).filter(type => counts[type]).map(type => `${T.basis[type]} ${counts[type]}`);
    if (ref.convention) parts.push(`${T.basis.convention}: ${T.conventions[ref.convention]}`);
    return parts.concat(T.basis.own).join(' · ');
  }

  // Every element of a screen: the full-length render holds the ones the first screen does not show.
  const elementsOf = screen => (screen.full || screen).elements;
  // A screen drawn on several canvases: the frame of each, and every element any of them draws.
  const variants = screen => [screen, ...(screen.pair || []).map(other => ({...other, id: screen.id, title: screen.title}))];
  function everyElement(screen) {
    const seen = new Set();
    return variants(screen).flatMap(elementsOf).filter(e => !seen.has(e.key) && seen.add(e.key)).sort((a, b) => a.n - b.n);
  }
  // What a link adds to its label in a note: the gesture when it is not a tap, how the target
  // arrives when it is not a plain push, and the way to the same result without the gesture.
  function linkWords(link) {
    const words = [T.gestures[link.gesture], T.transitions[link.transition], link.condition];
    if (link.alt) words.push(fill(T.note.alt, {link: link.alt.split('/').pop()}));
    if (link.no_alt) words.push(fill(T.note.no_alt, {why: link.no_alt}));
    return words.filter(Boolean).map(word => ` · ${esc(word)}`).join('');
  }

  // One source row as the notes, the fact pages and the diagrams show it: its type, its title, what it supports, its limit.
  function sourceHtml(row) {
    const source = DATA.sources[row.id];
    return `<article class="source"><div class="meta">${esc(T.basis[source.type])}</div><h4>${esc(source.title)}</h4>` +
      `<p><b>${esc(T.note.supports)}</b> ${esc(row.supports)}</p><p class="limit"><b>${esc(T.note.limit)}</b> ${esc(row.limit)}</p></article>`;
  }

  function noteHtml(screen, key) {
    const el = everyElement(screen).find(e => e.key === key), ref = DATA.refs[el.ref];
    const zone = screen.zones.find(z => z.key === el.zone);
    const actions = screen.links.filter(link => el.links.includes(link.label));
    const sources = ref.sources.map(sourceHtml).join('');
    // One basis section: with no source a single line says what the element rests on (a convention,
    // or nothing but the designer), so the line that position, size and order are own whatever the
    // sources show is left out.
    const own = ref.own.concat(sources ? [T.note.own_always] : []);
    const owned = own.length ? `<ul data-part="own">${own.map(item => `<li>${esc(item)}</li>`).join('')}</ul>` : '';
    return `<div class="meta">${esc(fill(T.note.element, {screen: screen.title, n: el.n}))}</div>` +
      `<h2 id="note-title">${esc(ref.label)}</h2><p class="meta">${esc(T.kinds[ref.kind])} · ${esc(basis(ref))}</p>` +
      `<h3>${esc(T.note.purpose)}</h3><p data-part="purpose">${esc(ref.purpose)}</p>` +
      (zone ? `<h3>${esc(T.note.zone)} · ${esc(zone.title)}</h3><p>${esc(zone.why)}</p>` : '') +
      `<h3>${esc(T.note.basis)}</h3>` + (sources ? `${owned}<div data-part="sources">${sources}</div>` :
        `<div data-part="sources"><p>${esc(ref.convention ? T.note.convention_only : T.note.no_sources)}</p></div>${owned}`) +
      (actions.length ? `<h3>${esc(T.note.actions)}</h3><ul data-part="actions">${actions.map(a =>
        `<li>${esc(a.label)} → <a href="#screen/${esc(a.target)}">${esc(screens.get(a.target).title)}</a>${linkWords(a)}</li>`).join('')}</ul>` : '');
  }

  // ---- dialogs: Esc closes the one on top, so a note closes before what is under it ----
  const stack = [];
  let dismissed = false;
  function show(dialog) {
    if (!dialog.open) dialog.showModal();
    if (!stack.includes(dialog)) stack.push(dialog);
  }
  function hide(dialog) {
    const at = stack.indexOf(dialog);
    if (at >= 0) stack.splice(at, 1);
    if (dialog.open) dialog.close();
  }
  function dismiss(event) {
    if (!stack.length) return;
    event.preventDefault();
    if (dismissed) return;          // one key press can arrive as keydown and as cancel
    dismissed = true;
    setTimeout(() => { dismissed = false; });
    hide(stack[stack.length - 1]);
  }
  function dialog(element) {
    element.addEventListener('cancel', dismiss);
    element.addEventListener('click', event => { if (event.target === element) hide(element); });
    return element;
  }
  document.addEventListener('keydown', event => { if (event.key === 'Escape') dismiss(event); });

  const note = dialog(document.getElementById('note'));
  let opener = null;      // what opened the dialog, when it is to get the focus back
  note.querySelector('.dialog-bar button').textContent = T.note.close;
  note.querySelector('.dialog-bar button').addEventListener('click', () => hide(note));
  note.addEventListener('close', () => {
    if (note.open) return;      // opened again before the event arrived: that opening keeps its opener
    if (opener && opener.isConnected) opener.focus({preventScroll: true});
    opener = null;
  });
  // The one dialog of the document: the note of an element, or the detail of an item.
  function say(title, html, from) {
    const body = document.getElementById('note-body');
    note.querySelector('.dialog-bar span').textContent = title;
    body.innerHTML = html;
    body.querySelectorAll('a').forEach(a => a.addEventListener('click', () => stack.slice().forEach(hide)));
    opener = from || null;
    show(note);
  }
  function openNote(screenId, key) {
    say(T.note.title, noteHtml(screens.get(screenId), key));
  }

  // ---- a frame with its element positions, and the board around it ---------
  // Every size below comes from the frame's own width and height, so frames of different
  // canvases can sit in one document.
  function hits(screen, full) {
    const w = screen.w, h = full ? screen.full.h : screen.h;
    return [...(full ? screen.full : screen).elements].sort((a, b) => b.box[2] * b.box[3] - a.box[2] * a.box[3]).map(e => {
      const [x, y, bw, bh] = e.box;
      return `<button class="hit" data-n="${e.n}" data-el="${esc(screen.id)}|${esc(e.key)}" ` +
        `style="left:${x / w * 100}%;top:${y / h * 100}%;width:${bw / w * 100}%;height:${bh / h * 100}%" ` +
        `aria-label="${e.n}. ${esc(DATA.refs[e.ref].label)}"></button>`;
    }).join('');
  }
  function image(screen, alt, full) {
    const shown = full ? {frame: screen.full.frame} : screen;
    return `<img src="${frameUrl(shown)}" width="${screen.w}" height="${full ? screen.full.h : screen.h}" alt="${esc(alt)}" loading="lazy">`;
  }
  const tall = screen => screen.h > screen.w;
  const FLOOR = 0.85;       // a tall frame is read at its own size: it gives up this much to save a line, and no more
  const ROOM = 1224;        // the column of a document at its full width, taken while nothing is laid out
  // A frame takes the width it is given and never scrolls sideways: it is one drawing, sharp at
  // any size, and its hits are placed in percent. A wide frame is not blown up past 1.4 of its
  // width. A tall one stands at its own width, times the scale of the row it stands in, and is
  // never enlarged. `how.fit` is for an overlay, which has to show a frame whole: it reduces a
  // tall frame to the height of the window, down to 0.85 and no further. `how.crop` cuts the
  // caption strip off, as a map does, where the document names the frame itself.
  function drawing(screen, full, how = {}) {
    const shown = full ? screen.full : screen, cut = how.crop ? shown.top : 0;
    const size = tall(screen)
      ? how.fit ? `--fit:calc((100vh - 124px)*${(screen.w / (shown.h - cut)).toFixed(4)});width:max(${Math.round(screen.w * FLOOR)}px,min(${screen.w}px,var(--fit)));max-width:100%`
        : `--w:${screen.w};width:calc(var(--w)*var(--s,1)*1px);max-width:100%`
      : `max-width:${Math.round(screen.w * 1.4)}px`;
    const inner = `${image(screen, fill(T.board.frame_alt, {title: screen.title}), full)}<div class="hits">${hits(screen, full)}</div>`;
    return `<div class="drawing${cut ? ' cropped' : ''}" style="${size}">` +
      (cut ? `<div class="sheet" style="margin-top:-${(cut / screen.w * 100).toFixed(3)}%">${inner}</div>` : inner) + '</div>' +
      (full ? `<p class="legend">${esc(T.board.fold)}</p>` : '');
  }
  // The frames of a board: one, or the same screen on each canvas of the project, side by side under the canvas names.
  // A cell of a row or a step of a line says which canvas it wants (`how.canvas`: one of them, or null for
  // each); a screen that does not exist there shows the frame it has. In a document of several canvases
  // every such frame stands under its canvas name, so the frames of a line start level.
  function frames(screen, full, how = {}) {
    const level = Boolean(DATA.project.canvases) && how.canvas !== undefined;
    if (!screen.pair && !level) return drawing(screen, full, how);
    const all = variants(screen), wanted = how.canvas ? [all.find(shown => shown.canvas === how.canvas) || all[0]] : all;
    return `<div class="pair">${wanted.map(shown => `<figure><figcaption>${esc(T.canvases[shown.canvas] || shown.canvas)}</figcaption>` +
      `${drawing(shown, full && Boolean(shown.full), how)}</figure>`).join('')}</div>`;
  }
  // A line of tall frames: as few lines as hold them at 0.85 of their size or more, the lines
  // even, one scale for all of them and never above 1. `spare` is the width the first line
  // leaves beside it. `gap` is what stands between two frames.
  function plan(room, widths, gap) {
    const n = widths.length, sum = list => list.reduce((a, b) => a + b, 0);
    const fit = Math.max(1, Math.floor((room + gap) / (FLOOR * Math.max(...widths) + gap)));
    const per = Math.ceil(n / Math.ceil(n / fit));
    let scale = 1;
    for (let i = 0; i < n; i += per) {
      const line = widths.slice(i, i + per);
      scale = Math.min(scale, (room - (line.length - 1) * gap) / sum(line));
    }
    scale = Math.floor(scale * 10000) / 10000;      // rounded down, so a line is never wider than its room
    const first = widths.slice(0, per);
    return {per, lines: Math.ceil(n / per), scale, spare: room - sum(first) * scale - first.length * gap};
  }
  // A page whose layout follows the width of the window names what to set again when that changes.
  let relay = null;
  window.addEventListener('resize', () => { if (relay) relay(); });
  function follow(run) { relay = run; run(); }
  function zoneNotes(screen) {
    const groups = screen.zones.map(zone => ({zone, items: everyElement(screen).filter(e => e.zone === zone.key)}));
    return `<aside class="notes" aria-label="${esc(T.board.notes)}"><ol>${groups.map(({zone, items}) =>
      `<li><div class="zone-title">${esc(zone.title)}</div><p>${esc(zone.why)}</p><ul>${items.map(e =>
        `<li><button data-el="${esc(screen.id)}|${esc(e.key)}"><span class="n">${pad2(e.n)}</span><span><b>${esc(DATA.refs[e.ref].label)}</b>` +
        `<small>${esc(basis(DATA.refs[e.ref]))}</small></span></button></li>`).join('')}</ul></li>`).join('')}</ol></aside>`;
  }
  // options: id, level (heading level), caption, lead (text before the mode), notes (zone notes beside the frame).
  // A tall frame leaves the width beside it free, so its zone notes always sit there.
  function board(screen, options = {}) {
    const tag = `h${options.level || 2}`;
    const lead = [options.lead, T.modes[screen.mode], screen.id,
      screen.only && fill(T.board.only, {canvas: T.canvases[screen.only] || screen.only})].filter(Boolean).join(' · ');
    const notes = options.notes || tall(screen);
    return `<section class="board${notes ? ' with-notes' : ''}${tall(screen) ? ' tall' : ''}" id="${esc(options.id || '')}" data-screen="${esc(screen.id)}" style="--w:${screen.w}">` +
      `<div class="board-head"><div><div class="meta">${esc(lead)}</div><${tag}>${esc(screen.title)}</${tag}>` +
      `<p>${esc(options.caption || screen.purpose)}</p>` +
      (screen.draft ? `<p class="draft">${esc(fill(T.board.draft, {why: screen.draft}))}</p>` : '') + '</div><div class="board-tools">' +
      (variants(screen).some(shown => shown.full) ? `<button type="button" class="full-length" aria-pressed="false">${esc(T.board.full)}</button>` : '') +
      (options.single === false ? '' : `<a class="single" href="#screen/${esc(screen.id)}">${esc(T.board.single)}</a>`) + '</div></div>' +
      `<div class="board-body"><div class="frames">${frames(screen)}</div>${notes ? zoneNotes(screen) : ''}</div></section>`;
  }
  // Hits and note rows open the element note; a note row also lights up its position on the frame.
  // The full-length button swaps a board's frame for the whole screen and back.
  function bind(root) {
    // a page with a wide frame beside notes may grow until that frame stands at its full size
    const page = root.querySelector('.document');
    const wide = Math.max(0, ...[...root.querySelectorAll('.board.with-notes:not(.tall)')].map(holder => screens.get(holder.dataset.screen).w));
    if (page && wide) {
      page.classList.add('roomy');
      page.style.setProperty('--wide', wide);
    }
    root.querySelectorAll('.full-length').forEach(button => button.addEventListener('click', () => {
      const holder = button.closest('.board, .cell'), on = button.getAttribute('aria-pressed') !== 'true';
      button.setAttribute('aria-pressed', String(on));
      redraw(holder, on);
    }));
    bindNotes(root, root);
  }
  // Draw the frames of a board or of a cell again: cut and on the canvas its holder says.
  function redraw(holder, full) {
    const named = holder.dataset.canvas;        // a cell names its canvas, or none for each of them; a board says nothing
    const how = {crop: 'crop' in holder.dataset, canvas: named === undefined ? undefined : named || null};
    holder.querySelector('.frames').innerHTML = frames(screens.get(holder.dataset.screen), full, how);
    bindNotes(holder.querySelector('.frames'), holder);
  }
  function bindNotes(root, scope) {
    root.querySelectorAll('[data-el]').forEach(button => {
      const [screenId, key] = button.dataset.el.split('|');
      button.addEventListener('click', () => openNote(screenId, key));
      if (button.classList.contains('hit')) return;
      const twin = () => scope.querySelector(`.hit[data-el="${CSS.escape(button.dataset.el)}"]`);
      button.addEventListener('mouseenter', () => twin()?.classList.add('hot'));
      button.addEventListener('mouseleave', () => twin()?.classList.remove('hot'));
    });
  }

  // ---- pages and routing -------------------------------------------------
  let back = null;        // where a single view returns to: {hash, label}
  function page(name, definition) { pages[name] = definition; }
  function leave(hash, label) {
    back = {hash, label};
    try { history.replaceState(history.state, '', hash); } catch (error) { /* some viewers lock history: `back` still holds the place */ }
  }
  // The caption strip of a fictional frame already says that its names and values are invented
  // and that it is static. The footer says so once more only where the document also shows a frame
  // without its strip (a row and a line of a touch document, a map, a tall frame in the overlay of
  // a strip) or prints the notice inside a picture (a tree, a diagram).
  function bare() {
    const formats = DATA.project.formats || [], touch = DATA.project.touch;
    const overlay = (DATA.outline.screens?.groups || []).some(group => group.boards.some(b => b.strip &&
      b.strip.cells.some(cell => tall(screens.get(cell.screen)))));
    return formats.some(name => ['wireflow', 'treemap', 'flow'].includes(name) ||
      (touch && ['screens', 'walkthrough'].includes(name)) || (name === 'screens' && overlay));
  }
  function footer() {
    const invented = DATA.project.data === 'fictional', lines = [fill(T.footer.date, {date: DATA.project.date})];
    if (DATA.screens.length && (!invented || bare())) lines.push(...(invented ? [T.footer.fictional] : []), T.footer.static);
    if (invented && Object.keys(DATA.items).length) lines.push(T.footer.fictional_items);
    if (invented && DATA.outline.flow) lines.push(T.footer.fictional_flow);
    if (DATA.project.orientation) lines.push(fill(T.footer.orientation, {why: DATA.project.orientation.why}));
    return `<footer class="end">${lines.map(line => `<p>${esc(line)}</p>`).join('')}</footer>`;
  }
  function single(id) {
    const screen = screens.get(id);
    if (!screen) return false;
    const home = back || {hash: '#' + Object.keys(pages)[0], label: T.single.back};
    app.innerHTML = `<div class="document"><p class="return"><a href="${esc(home.hash)}">← ${esc(home.label)}</a></p>` +
      board(screen, {id: 'single', level: 1, notes: true, single: false}) + footer() + '</div>';
    bind(app);
    return true;
  }
  function route() {
    const [name, ...rest] = decodeURIComponent(location.hash.slice(1)).split('/');
    const arg = rest.join('/');
    const first = Object.keys(pages)[0];
    stack.slice().forEach(hide);
    relay = null;
    let shown = name;
    if (name === 'screen' && single(arg)) shown = back ? back.hash.slice(1).split('/')[0] : first;
    else if (pages[name] && pages[name].render(app, arg) !== false) back = null;
    else { shown = first; pages[first].render(app, ''); }
    document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('active', a.dataset.page === shown));
    const named = name !== 'screen' && arg ? document.getElementById(arg) : null;
    const target = named && app.contains(named) ? named : null;     // an id in a hash never reaches the shell's own elements
    if (target) {
      const fold = target.closest('details');
      if (fold) fold.open = true;
      target.scrollIntoView({block: 'start'});
      (target.querySelector('a, button') || target).focus({preventScroll: true});
    } else window.scrollTo(0, 0);
  }
  function start() {
    document.title = DATA.project.title;
    document.querySelector('.doc-title').textContent = DATA.project.title;
    document.getElementById('nav').innerHTML = Object.entries(pages).filter(([, p]) => p.nav)
      .map(([name, p]) => `<a href="#${name}" data-page="${name}">${esc(p.nav)}</a>`).join('');
    const toggle = document.getElementById('positions');
    toggle.parentElement.hidden = !DATA.screens.length;       // a document of facts has no frame to mark
    toggle.nextElementSibling.textContent = T.positions;
    toggle.addEventListener('change', () => document.body.classList.toggle('positions', toggle.checked));
    window.addEventListener('hashchange', route);
    route();
  }

  return {DATA, T, screens, esc, sourceHtml, fill, pad2, frameUrl, pictureUrl, drawn, image, drawing, frames, redraw, plan, follow, ROOM, board, zoneNotes, bind, page, leave,
          footer, dialog, show, hide, say, start, tall, elementsOf, everyElement};
})();
