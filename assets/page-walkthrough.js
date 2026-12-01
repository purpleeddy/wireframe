/* Format "walkthrough": one scenario at a time, a board per step and the move between
   two steps. Scenarios come from the project's outline; the build has followed every
   link and worked out what kind of move each one is. A touch document sets the steps
   in lines, frame beside frame, with the move in the gutter between two of them. */
(() => {
  const {DATA, T, esc, fill, screens} = WF;
  const outline = DATA.outline.walkthrough;
  const W = T.walkthrough;
  const touch = DATA.project.touch;
  const GUTTER = 112;       // between two steps of a line: room for the arrow and the words of the move
  // The arrow of a move: to the next frame of the line, or down to the next line after the last frame of one.
  const ARROWS = '<svg class="arrow right" viewBox="0 0 96 12" width="96" height="12" aria-hidden="true"><path d="M0 6H87" fill="none" stroke="currentColor" stroke-width="1.2"/><path d="M96 6l-10-4.5v9z" fill="currentColor"/></svg>' +
    '<svg class="arrow down" viewBox="0 0 12 32" width="12" height="32" aria-hidden="true"><path d="M6 0V23" fill="none" stroke="currentColor" stroke-width="1.2"/><path d="M6 32l-4.5-10h9z" fill="currentColor"/></svg>';

  const stepId = (scenario, i) => `${scenario.id}/${i + 1}`;
  function move(step) {
    const link = screens.get(step.screen).links.find(candidate => candidate.label === step.link);
    return `<div class="move" data-move="${esc(step.move)}">${touch ? ARROWS : ''}<div><b>${esc(step.link)}</b>` +
      `<span>${esc([W.moves[step.move], link.condition].filter(Boolean).join(' · '))}</span></div></div>`;
  }
  // A step of a line: its number and note above the frame, the frame without its caption strip, then the move.
  function stepHtml(scenario, step, i, next) {
    const screen = screens.get(step.screen), n = scenario.steps.length;
    return `<li class="step${next ? '' : ' last'}" id="${esc(stepId(scenario, i))}" data-screen="${esc(screen.id)}" style="--cw:${screen.w};--ch:${screen.h - screen.top}">` +
      `<div class="cell-label"><div><a class="single" href="#screen/${esc(screen.id)}">${i + 1}. ${esc(screen.title)}</a>` +
      `<span class="meta">${esc([fill(W.step, {i: i + 1, n}), T.sitemap.kinds[screen.mode], screen.id].join(' · '))}</span></div>` +
      `<p>${esc(step.note || screen.purpose)}</p></div>` +
      `<div class="frames">${WF.frames(screen, false, {crop: true, canvas: screen.canvas})}</div>${next}</li>`;
  }
  // Steps to a line and their scale for the width at hand; the move after the last step of a line turns down.
  function lay(root) {
    const list = root.querySelector('.steps'), steps = [...list.children];
    const laid = WF.plan(list.clientWidth || WF.ROOM, steps.map(step => Number(step.style.getPropertyValue('--cw'))), GUTTER);
    list.style.setProperty('--per', laid.per);
    list.style.setProperty('--s', laid.scale);
    steps.forEach((step, i) => step.classList.toggle('turn', i % laid.per === laid.per - 1 && i < steps.length - 1));
  }
  function render(root, arg) {
    const id = arg.split('/')[0];
    const at = id ? outline.scenarios.findIndex(candidate => candidate.id === id) : 0;
    if (at < 0) return false;
    const scenario = outline.scenarios[at], n = scenario.steps.length;
    const steps = scenario.steps.map((step, i) => {
      const next = (i < n - 1 ? move(step) : '');
      return touch ? stepHtml(scenario, step, i, next) : WF.board(screens.get(step.screen), {id: stepId(scenario, i), level: 3, caption: step.note,
        lead: fill(W.step, {i: i + 1, n})}) + next;
    }).join('');
    root.innerHTML = `<div class="document walkthrough"><div class="intro"><h1>${esc(DATA.project.title)}</h1><p>${esc(outline.intro || '')}</p></div>` +
      `<div class="controls"><label for="scenario-pick">${esc(W.pick)}</label><select id="scenario-pick">${outline.scenarios.map(option =>
        `<option value="${esc(option.id)}"${option === scenario ? ' selected' : ''}>${esc(option.title)}</option>`).join('')}</select></div>` +
      `<section class="scenario" data-scenario="${esc(scenario.id)}"><div class="meta">${esc(fill(W.count, {i: at + 1, n: outline.scenarios.length, steps: n}))}</div>` +
      `<h2>${esc(scenario.title)}</h2><p>${esc(scenario.goal)}</p><p class="done"><b>${esc(W.acceptance)}</b> ${esc(scenario.acceptance)}</p>` +
      (touch && DATA.project.data === 'fictional' ? `<p class="notice">${esc(T.row.notice)}</p>` : '') +
      `<nav class="route" aria-label="${esc(W.steps)}">${scenario.steps.map((step, i) =>
        `<a href="#walkthrough/${esc(stepId(scenario, i))}">${i + 1}. ${esc(screens.get(step.screen).title)}</a>`).join('')}</nav></section>` +
      (touch ? `<ol class="steps">${steps}</ol>` : steps) + WF.footer() + '</div>';
    WF.bind(root);
    root.querySelector('#scenario-pick').addEventListener('change', event => { location.hash = '#walkthrough/' + event.target.value; });
    scenario.steps.forEach((step, i) => {
      const board = document.getElementById(stepId(scenario, i));
      // the element that performs the link taken is marked on the frame
      const taken = new Set(WF.elementsOf(screens.get(step.screen)).filter(e => e.links.includes(step.link)).map(e => `${step.screen}|${e.key}`));
      board.querySelectorAll('.hit').forEach(hit => hit.classList.toggle('taken', taken.has(hit.dataset.el)));
      board.querySelector('a.single').addEventListener('click', () => WF.leave('#walkthrough/' + board.id, T.single.back_walkthrough));
    });
    if (touch) WF.follow(() => lay(root));
  }

  WF.page('walkthrough', {nav: T.nav.walkthrough, render});
})();
