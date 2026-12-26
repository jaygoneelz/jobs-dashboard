// The search-and-filters bar every dashboard shares: one Filters button that opens the panel and says how many are on.
export function bindFilterToggle(btn, panel) {
  btn.onclick = () => {
    panel.hidden = !panel.hidden;
    btn.setAttribute('aria-expanded', String(!panel.hidden));
  };
}

export function showActive(btn, n) {
  btn.textContent = n ? `Filters (${n})` : 'Filters';
  btn.classList.toggle('on', n > 0);
  btn.setAttribute('aria-label', n ? `Filters, ${n} on` : 'Filters');
}

export function countActive(values, defaults = {}, skip = ['q']) {
  return Object.entries(values).filter(([k, v]) => !skip.includes(k) && v !== '' && v !== false && v != null && v !== defaults[k]).length;
}
