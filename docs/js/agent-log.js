// Filters, search and jump links for the agent transcript page. The page is
// complete without this file: the controls stay hidden and every step is
// still there inside its <details>.
(function () {
  const root = document.getElementById('agent-log');
  if (!root) return;

  const $$ = (selector, from = root) => Array.from(from.querySelectorAll(selector));
  const blocks = $$('[data-block]');
  const groups = $$('details');
  const filters = $$('[data-filter]');
  const search = document.getElementById('agent-log-search');
  const toggle = document.getElementById('agent-log-toggle');
  const status = root.querySelector('.agent-log__status');
  const readout = root.querySelector('.agent-log__readout');
  const cells = $$('.agent-log__cells a');
  let kind = 'all';

  root.classList.add('is-ready');

  function setOpen(open) {
    groups.forEach((group) => { group.open = open; });
    toggle.setAttribute('aria-expanded', String(open));
    toggle.textContent = open ? 'Collapse all' : 'Expand all';
  }

  function apply() {
    const term = search.value.trim().toLowerCase();
    const narrowed = kind !== 'all' || term !== '';
    const matches = (el) => !term || el.textContent.toLowerCase().includes(term);
    let shown = 0;

    blocks.forEach((block) => {
      const items = $$('li[id^="step-"]', block);
      const rightKind = kind === 'all' || block.dataset.block === kind;
      let hits = 0;
      if (items.length) {
        items.forEach((item) => {
          item.hidden = !(rightKind && matches(item));
          if (!item.hidden) hits += 1;
        });
      } else {
        hits = rightKind && matches(block) ? 1 : 0;
      }
      block.hidden = hits === 0;
      shown += hits;
    });

    cells.forEach((cell) => {
      const step = document.getElementById(cell.hash.slice(1));
      cell.classList.toggle('is-dim', step.hidden);
    });
    $$('.agent-log__turn').forEach((turn) => {
      turn.hidden = !turn.querySelector('[data-block]:not([hidden])');
    });
    filters.forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.filter === kind));
    });
    setOpen(narrowed);
    if (!narrowed) status.textContent = '';
    else if (shown === 0) status.textContent = 'Nothing in the log matches.';
    else status.textContent = `Showing ${shown} ${shown === 1 ? 'entry' : 'entries'}.`;
  }

  function reset() {
    kind = 'all';
    search.value = '';
    apply();
  }

  // Filtered-out or collapsed targets have no position to scroll to, so reveal
  // them before following the link.
  function reveal(hash) {
    const target = /^#(step|turn)-\d+$/.test(hash) && document.getElementById(hash.slice(1));
    if (!target) return;
    if (target.hidden || target.closest('[hidden]')) reset();
    const group = target.closest('details');
    if (group) group.open = true;
    $$('.is-target').forEach((el) => el.classList.remove('is-target'));
    target.classList.add('is-target');
    target.scrollIntoView({ block: target.matches('li') ? 'center' : 'start' });
  }

  filters.forEach((button) => button.addEventListener('click', () => {
    kind = button.dataset.filter;
    apply();
  }));
  search.addEventListener('input', apply);
  toggle.addEventListener('click', () => setOpen(toggle.getAttribute('aria-expanded') !== 'true'));

  // Swap the native tooltips for a line under the map, which shows instantly.
  readout.hidden = false;
  cells.forEach((cell) => {
    cell.dataset.label = cell.title;
    cell.removeAttribute('title');
  });
  const map = root.querySelector('.agent-log__map');
  map.addEventListener('mouseover', (event) => {
    readout.textContent = event.target.dataset.label || '';
  });
  map.addEventListener('mouseleave', () => { readout.textContent = ''; });

  root.addEventListener('click', (event) => {
    const link = event.target.closest('a[href^="#"]');
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    history.pushState(null, '', link.hash);
    reveal(link.hash);
  });
  window.addEventListener('popstate', () => reveal(location.hash));
  reveal(location.hash);
}());
