/* Format "board": each listed frame at full size beside the reason for each of its zones. */
(() => {
  const {DATA, T, esc, screens} = WF;
  const outline = DATA.outline.board;

  function render(root) {
    root.innerHTML = `<div class="document"><div class="intro"><h1>${esc(DATA.project.title)}</h1><p>${esc(outline.intro || '')}</p></div>` +
      outline.screens.map(id => WF.board(screens.get(id), {id: 'board-' + id, level: 2, notes: true})).join('') + WF.footer() + '</div>';
    WF.bind(root);
    root.querySelectorAll('a.single').forEach(link => link.addEventListener('click', () =>
      WF.leave('#board/' + link.closest('.board').id, T.single.back_board)));
  }

  WF.page('board', {nav: T.nav.board, render});
})();
