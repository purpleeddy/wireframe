/* Format "flow": a process or a structure as a diagram of boxes and arrows. The build has
   placed every box, routed every arrow and drawn the whole as one picture; this page lays
   a button over each box, which opens what the box says and what it rests on. Under the
   drawing the steps stand in their order, and the arrows as a list: that is what a
   screen reader and a printed page carry. */
(() => {
  const {DATA, T, esc, fill} = WF;
  const F = T.flow, outline = DATA.outline.flow;
  const diagrams = new Map(outline.diagrams.map(diagram => [diagram.id, diagram]));
  const pictures = new Map();

  function picture(diagram) {
    if (!pictures.has(diagram.id)) pictures.set(diagram.id, WF.pictureUrl(diagram.overlay));
    return pictures.get(diagram.id);
  }
  const share = (value, of) => `${(value / of * 100).toFixed(3)}%`;
  const place = (box, diagram) => `left:${share(box[0], diagram.w)};top:${share(box[1], diagram.h)};width:${share(box[2], diagram.w)};height:${share(box[3], diagram.h)}`;
  const word = holder => [F.kinds[holder.kind], F.status[holder.status]].filter(Boolean).join(' · ');
  const name = node => (node.n ? `${node.n}. ` : '') + node.label;
  const box = (diagram, id) => diagram.nodes.find(node => node.id === id);
  const to = (diagram, id) => `<a href="#flow/${esc(diagram.id)}/${esc(id)}">${esc(name(box(diagram, id)))}</a>`;

  // What a box or an arrow rests on: what in it is the author's own, then its source rows.
  function rests(holder) {
    const sources = holder.sources.map(WF.sourceHtml).join('');
    return (holder.own.length ? `<h3>${esc(F.own)}</h3><ul data-part="own">${holder.own.map(entry => `<li>${esc(entry)}</li>`).join('')}</ul>` : '') +
      `<h3>${esc(T.note.sources)}</h3><div data-part="sources">${sources || `<p>${esc(F.no_sources)}</p>`}</div>`;
  }
  // An arrow in words: its label, where it leads, when, whether it is there, and what it rests on.
  function arrow(diagram, edge, from) {
    const words = [edge.condition, F.status[edge.status], edge.back ? T.transitions.back : '', edge.basis].filter(Boolean);
    return (from ? `${to(diagram, edge.from)} · ` : '') + (edge.label ? `<b>${esc(edge.label)}</b> ` : '') + `→ ${to(diagram, edge.to)}` +
      words.map(text => ` · ${esc(text)}`).join('');
  }
  function noteHtml(diagram, node) {
    const leads = diagram.edges.filter(edge => edge.from === node.id);
    return `<div class="meta">${esc([diagram.title, node.lane, node.n ? fill(F.step, {n: node.n}) : '', word(node)].filter(Boolean).join(' · '))}</div>` +
      `<h2 id="note-title">${esc(node.label)}</h2>` + (node.basis ? `<p class="meta" data-part="basis">${esc(node.basis)}</p>` : '') +
      (node.what ? `<h3>${esc(F.what)}</h3><p data-part="what">${esc(node.what)}</p>` : '') + rests(node) +
      (leads.length ? `<h3>${esc(F.leads)}</h3><ul data-part="leads">${leads.map(edge => `<li>${arrow(diagram, edge)}</li>`).join('')}</ul>` : '');
  }
  function section(diagram, i) {
    const count = fill(F.count, {i: i + 1, n: outline.diagrams.length, boxes: diagram.nodes.length, arrows: diagram.edges.length});
    const steps = diagram.nodes.filter(node => node.n);
    return `<section class="flowmap diagram" id="${esc(diagram.id)}" aria-labelledby="t-${esc(diagram.id)}"><div class="meta">${esc(count)}</div>` +
      `<h2 id="t-${esc(diagram.id)}">${esc(diagram.title)}</h2><p>${esc(diagram.intro || '')}</p>` +
      `<div class="map-scroll" tabindex="0" role="group" aria-label="${esc(fill(F.label, {title: diagram.title}))}">` +
      `<div class="map" style="--w:${diagram.w};--h:${diagram.h}"><img class="over" src="${picture(diagram)}" alt="">` +
      diagram.nodes.map(node => `<button type="button" class="box" id="${esc(diagram.id)}/${esc(node.id)}" data-box="${esc(diagram.id)}/${esc(node.id)}" ` +
        `style="${place(node.box, diagram)}" aria-label="${esc(fill(F.open, {label: name(node)}))}"></button>`).join('') + '</div></div>' +
      `<p class="legend">${esc(F.legend)}</p>` +
      (steps.length ? `<h3>${esc(F.steps)}</h3><ol class="steps">${steps.map(node => `<li value="${node.n}"><button type="button" data-box="${esc(diagram.id)}/${esc(node.id)}">` +
        `${esc(node.label)}</button> <span class="meta">${esc(node.lane)}</span>${node.what ? ` · ${esc(node.what)}` : ''}</li>`).join('')}</ol>` : '') +
      `<details class="fold arrows"><summary><b>${esc(F.edges)}</b><span>${diagram.edges.length}</span></summary><ol>${diagram.edges.map(edge =>
        `<li>${arrow(diagram, edge, true)}${edge.own.length || edge.sources.length ? `<ul>${edge.own.map(entry => `<li>${esc(F.own)}: ${esc(entry)}</li>`).join('')}` +
          `${edge.sources.map(row => `<li>${esc(T.basis[DATA.sources[row.id].type])} · ${esc(DATA.sources[row.id].title)}: ${esc(row.supports)} ` +
            `${esc(T.note.limit)} ${esc(row.limit)}</li>`).join('')}</ul>` : ''}</li>`).join('')}</ol></details></section>`;
  }
  function open(key, from) {
    const [id, nodeId] = key.split('/'), diagram = diagrams.get(id);
    WF.say(F.title, noteHtml(diagram, box(diagram, nodeId)), from);
  }
  function render(root, arg) {
    const [id, nodeId] = arg.split('/');
    if (id && (!diagrams.has(id) || nodeId && !box(diagrams.get(id), nodeId))) return false;
    root.innerHTML = `<div class="document flow"><div class="intro"><h1>${esc(DATA.project.title)}</h1><p>${esc(outline.intro || '')}</p></div>` +
      (outline.diagrams.length > 1 ? `<nav class="route">${outline.diagrams.map(diagram =>
        `<a href="#flow/${esc(diagram.id)}">${esc(diagram.title)}</a>`).join('')}</nav>` : '') +
      outline.diagrams.map(section).join('') + WF.footer() + '</div>';
    root.querySelectorAll('[data-box]').forEach(button => button.addEventListener('click', () => open(button.dataset.box, button)));
    if (nodeId) open(arg, document.getElementById(arg));      // a link to a box shows what it says
  }
  // The list is the printed form of a diagram, so it is unfolded for the printer.
  window.addEventListener('beforeprint', () => document.querySelectorAll('.arrows').forEach(list => { list.open = true; }));

  WF.page('flow', {nav: T.nav.flow, render});
})();
