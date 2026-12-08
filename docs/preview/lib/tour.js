// Guided tour: highlights one part of the page at a time with a tip and Back / Next / Skip.
const STEPS = [
  { sel: '.switch', title: 'Pick a dashboard', text: 'Four ways to search: Scale-up visa sponsors, roles your skills transfer to, Europe and Gibraltar, or every UK job if you don’t need sponsorship.' },
  { sel: '#jd-cv', title: 'Add your CV', text: 'Upload it once, or try a sample. It’s read on this device only, then every dashboard ranks roles by how well you match.' },
  { sel: '#jd-view .headline', title: 'Your summary', text: 'How many roles fit you right now. It updates as you filter.' },
  { sel: '#jd-view .filters:not([hidden]), #jd-view #extras', title: 'Narrow it down', text: 'Search, filter by match, level or city, show roles that are new since your last visit, or hide ones paying below the visa minimum.' },
  { sel: '#jd-view .split', wide: true, title: 'Browse and compare', text: 'Pick any role on the left to see it on the right: how you match, pay and visa notes. Use the up and down arrow keys to move through the list.' },
  { sel: '#jd-view [data-jid]', narrow: true, title: 'Browse roles', text: 'Each card shows how well you match, the pay and any visa signals. Tap a title to open the advert.' },
  { sel: '#jd-view .detail', wide: true, title: 'Act on a role', text: 'Save it, mark it applied, hide it, share a link, or report a problem with the listing.' },
  { sel: '#jd-mylist-btn', title: 'Track applications', text: 'My list keeps every role from saved to offer, with notes and a nudge to follow up 10 days after you apply. It stays on this device.' },
];

const WIDE = '(min-width: 1040px)';

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

function visible(sel) {
  for (const n of document.querySelectorAll(sel)) {
    const r = n.getBoundingClientRect();
    if (r.width > 0 && r.height > 0) return n;
  }
  return null;
}

export function startTour({ onDone } = {}) {
  document.getElementById('jd-tour')?.remove();
  const wide = matchMedia(WIDE).matches;
  const steps = STEPS.filter((s) => !(s.wide && !wide) && !(s.narrow && wide) && visible(s.sel));
  if (!steps.length) return;
  const back = document.activeElement;
  const root = el('div');
  root.id = 'jd-tour';
  const shield = el('div', 'tour-shield');
  const spot = el('div', 'tour-spot');
  const tip = el('div', 'tour-tip');
  tip.setAttribute('role', 'dialog');
  tip.setAttribute('aria-modal', 'true');
  tip.setAttribute('aria-labelledby', 'jd-tour-title');
  tip.setAttribute('aria-describedby', 'jd-tour-text');
  root.append(shield, spot, tip);
  document.body.append(root);
  let i = 0;

  function close() {
    removeEventListener('resize', place);
    removeEventListener('scroll', place, true);
    document.removeEventListener('keydown', key, true);
    root.remove();
    if (onDone) onDone();
    if (back && back.focus) back.focus({ preventScroll: true });
  }

  function place() {
    const target = visible(steps[i].sel);
    if (!target) return;
    const r = target.getBoundingClientRect();
    const pad = 6;
    Object.assign(spot.style, { top: `${r.top - pad}px`, left: `${r.left - pad}px`, width: `${r.width + pad * 2}px`, height: `${r.height + pad * 2}px` });
    const tw = tip.offsetWidth, th = tip.offsetHeight, vw = innerWidth, vh = innerHeight;
    const below = r.bottom + pad + 12, above = r.top - pad - 12 - th;
    let top = below + th <= vh ? below : above >= 8 ? above : Math.max(8, vh - th - 8);
    let left = Math.min(Math.max(8, r.left), vw - tw - 8);
    tip.style.top = `${top}px`;
    tip.style.left = `${Math.max(8, left)}px`;
  }

  function show(n) {
    i = n;
    const s = steps[i];
    const target = visible(s.sel);
    target.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    const last = i === steps.length - 1;
    const h = el('h2', null, s.title);
    h.id = 'jd-tour-title';
    h.tabIndex = -1;
    const p = el('p', null, s.text);
    p.id = 'jd-tour-text';
    const count = el('p', 'tour-count', `${i + 1} of ${steps.length}`);
    const nav = el('div', 'tour-nav');
    const skip = el('button', 'btn ghost small', 'Skip tour');
    skip.type = 'button';
    skip.onclick = close;
    const prev = el('button', 'btn ghost small', 'Back');
    prev.type = 'button';
    prev.disabled = i === 0;
    prev.onclick = () => show(i - 1);
    const next = el('button', 'btn small', last ? 'Done' : 'Next');
    next.type = 'button';
    next.onclick = () => (last ? close() : show(i + 1));
    nav.append(skip, el('span', 'tour-gap'), prev, next);
    tip.replaceChildren(count, h, p, nav);
    requestAnimationFrame(() => { place(); setTimeout(place, 350); });
    next.focus({ preventScroll: true });
  }

  function key(e) {
    if (e.key === 'Escape') { e.preventDefault(); close(); return; }
    if (e.key === 'Tab') {
      const f = [...tip.querySelectorAll('button:not([disabled])')];
      const at = f.indexOf(document.activeElement);
      if (e.shiftKey && at <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && at === f.length - 1) { e.preventDefault(); f[0].focus(); }
    }
  }

  addEventListener('resize', place);
  addEventListener('scroll', place, true);
  document.addEventListener('keydown', key, true);
  show(0);
}
