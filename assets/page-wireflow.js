/* Format "wireflow": each task as a map. The build has placed every frame and drawn the
   arrows, marks and labels as one picture that lies over them; this page only puts the
   frames where the build says. The list under a map says the same in words: it is what a
   screen reader and a printed page carry. */
(() => {
  const {DATA, T, esc, fill, screens} = WF;
  const outline = DATA.outline.wireflow;
  const W = T.wireflow;
  const maps = new Map(outline.maps.map(map => [map.id, map]));
  const overlays = new Map();

  function overlayUrl(map) {
    if (!overlays.has(map.id)) overlays.set(map.id, WF.pictureUrl(map.overlay));
    return overlays.get(map.id);
  }
  const share = (value, of) => `${(value / of * 100).toFixed(3)}%`;
  const place = (box, map) => `left:${share(box[0], map.w)};top:${share(box[1], map.h)};width:${share(box[2], map.w)};height:${share(box[3], map.h)}`;

  // A frame on a map is the stored frame, moved up by its caption strip so the strip is cut off:
  // the map carries one caption of its own.
  function node(map, item) {
    const screen = screens.get(item.screen);
    return `<a class="node" id="${esc(map.id)}/${esc(screen.id)}" href="#screen/${esc(screen.id)}" style="${place(item.box, map)}">` +
      `<img src="${WF.frameUrl(screen)}" alt="${esc(fill(T.board.frame_alt, {title: screen.title}))}" loading="lazy" ` +
      `style="margin-top:-${share(screen.top, screen.w)}"></a>`;
  }
  const to = id => `<a href="#screen/${esc(id)}">${esc(screens.get(id).title)}</a>`;
  function row(edge) {
    if (edge.entry) {
      return `<li data-entry="${esc(edge.entry)}"><b>${esc(edge.kind)}</b>${edge.text ? ` · ${esc(edge.text)}` : ''} → ${to(edge.to)}` +
        (edge.back ? ` · ${esc(fill(W.entry_back, {screen: screens.get(edge.back).title}))}` : '') + '</li>';
    }
    const words = [T.gestures[edge.gesture] || W.tap, T.transitions[edge.transition] || W.push];
    const end = edge.stub
      ? `<a href="#wireflow/${esc(edge.stub.map)}/${esc(edge.to)}">${esc(fill(W.stub, {screen: screens.get(edge.to).title, map: maps.get(edge.stub.map).title}))}</a>`
      : to(edge.to);
    return `<li>${to(edge.from)} · <b>${esc(edge.link)}</b> · ${esc(words.join(' · '))} → ${end}` +
      (edge.condition ? ` · ${esc(edge.condition)}` : '') + '</li>';
  }
  function stub(map, edge) {
    const label = fill(W.stub, {screen: screens.get(edge.to).title, map: maps.get(edge.stub.map).title});
    return `<a class="stub" href="#wireflow/${esc(edge.stub.map)}/${esc(edge.to)}" style="${place(edge.stub.box, map)}" aria-label="${esc(label)}"></a>`;
  }
  function section(map, i) {
    const count = fill(W.count, {i: i + 1, n: outline.maps.length, screens: map.nodes.length, arrows: map.edges.length});
    return `<section class="flowmap" id="${esc(map.id)}" aria-labelledby="t-${esc(map.id)}"><div class="meta">${esc(count)}</div>` +
      `<h2 id="t-${esc(map.id)}">${esc(map.title)}</h2><p>${esc(map.intro || '')}</p>` +
      `<div class="map-scroll" tabindex="0" role="group" aria-label="${esc(fill(W.map_label, {title: map.title}))}">` +
      `<div class="map" style="--w:${map.w};--h:${map.h}">${map.nodes.map(item => node(map, item)).join('')}` +
      `<img class="over" src="${overlayUrl(map)}" alt="">${map.edges.filter(edge => edge.stub).map(edge => stub(map, edge)).join('')}</div></div>` +
      `<p class="legend">${esc(W.legend)}</p>` +
      `<details class="fold arrows"><summary><b>${esc(W.edges)}</b><span>${map.edges.length}</span></summary>` +
      `<ol>${map.edges.map(row).join('')}</ol></details></section>`;
  }
  function render(root, arg) {
    const id = arg.split('/')[0];
    if (id && !maps.has(id)) return false;
    root.innerHTML = `<div class="document wireflow"><div class="intro"><h1>${esc(DATA.project.title)}</h1><p>${esc(outline.intro || '')}</p></div>` +
      (outline.maps.length > 1 ? `<nav class="route">${outline.maps.map(map =>
        `<a href="#wireflow/${esc(map.id)}">${esc(map.title)}</a>`).join('')}</nav>` : '') +
      outline.maps.map(section).join('') + WF.footer() + '</div>';
    // a frame opens its single view, which returns to this node
    root.querySelectorAll('a.node').forEach(link => link.addEventListener('click', () => WF.leave('#wireflow/' + link.id, T.single.back_wireflow)));
    root.querySelectorAll('.arrows a[href^="#screen/"]').forEach(link => link.addEventListener('click', () =>
      WF.leave('#wireflow/' + link.closest('.flowmap').id, T.single.back_wireflow)));
  }
  // The list is the printed form of a map, so it is unfolded for the printer.
  window.addEventListener('beforeprint', () => document.querySelectorAll('.arrows').forEach(list => { list.open = true; }));

  WF.page('wireflow', {nav: T.nav.wireflow, render});
})();
