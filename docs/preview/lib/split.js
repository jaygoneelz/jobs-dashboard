// List on the left, the picked role on the right. Only on wide screens; phones keep full cards.
export const WIDE = '(min-width: 1040px)';

// Role cards are list items; shown on their own they still need a list around them.
export function asList(node) {
  if (node.tagName !== 'LI') return node;
  const ul = document.createElement('ul');
  ul.className = 'solo';
  ul.append(node);
  return ul;
}

export function makeSplit({ list, pane, detail, onWideChange }) {
  const mq = matchMedia(WIDE);
  let current = null;
  let ids = [];

  const wide = () => mq.matches;

  function mark() {
    for (const li of list.querySelectorAll(':scope > [data-jid]')) {
      if (li.dataset.jid === current) li.setAttribute('aria-current', 'true');
      else li.removeAttribute('aria-current');
    }
  }

  function show() {
    const node = wide() && current ? detail(current) : null;
    pane.hidden = !node;
    pane.replaceChildren(...(node ? [asList(node)] : []));
    mark();
  }

  // Call after each list render with the ids in display order.
  function sync(order) {
    ids = order;
    if (!ids.includes(current)) current = ids[0] || null;
    show();
  }

  function pick(id, focus) {
    current = id;
    show();
    if (focus) pane.focus({ preventScroll: true });
  }

  // A pick button on each row, only when the pane is showing.
  function pickButton(id, label, title) {
    if (!wide()) return null;
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'pick';
    b.textContent = title;
    b.setAttribute('aria-label', `Show details: ${label}`);
    b.addEventListener('click', () => pick(id, false));
    return b;
  }

  // Up/Down (or j/k) move between roles and open each one.
  list.addEventListener('keydown', (e) => {
    if (!wide() || !e.target.classList?.contains('pick')) return;
    const step = { ArrowDown: 1, ArrowUp: -1, j: 1, k: -1 }[e.key];
    if (!step) return;
    const picks = [...list.querySelectorAll(':scope > [data-jid] .pick')];
    const next = picks[picks.indexOf(e.target) + step];
    if (!next) return;
    e.preventDefault();
    next.focus();
    next.scrollIntoView({ block: 'nearest' });
    pick(next.closest('[data-jid]').dataset.jid, false);
  });

  const onChange = () => { show(); if (onWideChange) onWideChange(); };
  mq.addEventListener('change', onChange);

  return {
    wide, sync, pick, pickButton,
    refresh: show,
    destroy() { mq.removeEventListener('change', onChange); },
  };
}
