// Filters, badges and actions every dashboard shares: new since last visit, hidden roles,
// pay below the visa minimum, hide and share.
import { visaPay, visaPayNote } from './salary.js';
import { asList } from './split.js';
import { REASONS, noteFor } from './feedback.js';
import { closingLabel } from './closing.js';

const ISSUES = 'https://github.com/jaygoneelz/jobs-dashboard/issues/new';

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const k of kids.flat()) if (k != null) e.append(k);
  return e;
}

// route(job) -> 'scaleup' | 'skilled' | null; salary(job) -> pay text; id(job) -> tracker id.
export function makeExtras(ctx, { route = () => null, salary = () => '', id, onChange, visa = false }) {
  const st = { fresh: false, hidden: false, visa: false, ...ctx.prefs.get('extras', {}) };
  if (!ctx.fresh.count) st.fresh = false;
  const save = () => ctx.prefs.set('extras', st);
  let box = null;

  const pay = (j) => { const r = route(j); return r ? visaPay(salary(j), r) : null; };

  function mount(container) {
    box = el('div', { class: 'extras', role: 'group', 'aria-label': 'More filters' });
    container.append(box);
    update();
  }

  function check(key, label, count, hint) {
    const input = el('input', { type: 'checkbox', checked: st[key], onchange: (e) => { st[key] = e.target.checked; save(); onChange(); } });
    return el('label', { class: 'check' }, input, ' ', label, count != null ? el('span', { class: 'n' }, ` (${count.toLocaleString('en-GB')})`) : null, hint ? el('span', { class: 'muted small' }, ` ${hint}`) : null);
  }

  function update() {
    if (!box) return;
    const hidden = ctx.hiddenCount();
    box.replaceChildren(...[
      ctx.fresh.ready ? check('fresh', 'New since your last visit', ctx.fresh.count) : null,
      visa ? check('visa', 'Hide roles paying below the visa minimum') : null,
      hidden || st.hidden ? check('hidden', 'Show roles you hid', hidden) : null,
      ctx.feed ? el('a', { class: 'feed', href: `feeds/${ctx.feed}.xml`, title: 'Add this link to a feed reader to get new roles as they appear' }, 'Follow new roles (RSS)') : null,
    ].filter(Boolean));
  }

  function pass(j) {
    const k = id(j);
    if (st.fresh && !ctx.fresh.isNew(k)) return false;
    if (!st.hidden && ctx.isHidden(k)) return false;
    if (st.visa && pay(j)) return false;
    return true;
  }

  function closingBadge(j) {
    const c = closingLabel(j.expires);
    return c ? el('span', { class: c.urgent ? 'badge closes warn' : 'badge closes' }, c.text) : null;
  }

  function badges(j) {
    const k = id(j);
    const v = pay(j);
    return [
      ctx.fresh.isNew(k) ? el('span', { class: 'badge fresh' }, 'New since last visit') : null,
      closingBadge(j),
      v ? el('span', { class: 'badge warn', title: visaPayNote(v) }, 'Below visa salary') : null,
      ctx.isHidden(k) ? el('span', { class: 'badge hidden-badge' }, ctx.notFor(k) ? `Not for me: ${REASONS.find((r) => r.id === ctx.notFor(k).reason)?.label.toLowerCase() || 'hidden'}` : 'Hidden') : null,
    ].filter(Boolean);
  }

  function note(j) {
    const v = pay(j);
    return v ? el('p', { class: 'visa-note' }, visaPayNote(v)) : null;
  }

  // The menu opens from its button; near the right edge of a phone that would run off screen.
  function keepMenuOnScreen(e) {
    const menu = e.currentTarget.querySelector('.notfor-menu');
    menu.style.removeProperty('--nudge');
    if (!e.currentTarget.open) return;
    const over = menu.getBoundingClientRect().right - (document.documentElement.clientWidth - 8);
    if (over > 0) menu.style.setProperty('--nudge', `${-Math.ceil(over)}px`);
  }

  function actions(job) {
    const hidden = ctx.isHidden(job.id);
    const share = el('button', { type: 'button', class: 'btn ghost small share', onclick: (e) => ctx.share(job, e.currentTarget) }, 'Share');
    const hide = el('button', { type: 'button', class: 'btn ghost small hide', 'aria-pressed': String(hidden), onclick: () => ctx.setTrack(job, hidden ? { hidden: false, notFor: null } : { hidden: true }) }, hidden ? 'Unhide' : 'Hide');
    const notFor = hidden ? null : el('details', { class: 'notfor', ontoggle: keepMenuOnScreen },
      el('summary', { class: 'btn ghost small' }, 'Not for me'),
      el('div', { class: 'notfor-menu', role: 'group', 'aria-label': 'Why is this role not for you?' },
        el('p', { class: 'small muted' }, 'Why? Similar roles move down your list.'),
        ...REASONS.map((r) => el('button', { type: 'button', class: 'chip', onclick: () => ctx.setTrack(job, { hidden: true, notFor: noteFor(job, r.id) }) }, r.label))));
    const q = new URLSearchParams({ template: 'listing.yml', title: `Listing: ${job.title || 'role'} at ${job.employer || 'employer'}`, listing: job.url || '', dashboard: ctx.label || '' });
    const report = el('a', { class: 'btn ghost small report', href: `${ISSUES}?${q}`, target: '_blank', rel: 'noopener', 'aria-label': `Report a problem with ${job.title || 'this listing'}` }, 'Report');
    return [notFor, hide, share, report].filter(Boolean);
  }

  return { mount, update, pass, badges, note, actions, state: st };
}

// The role someone opened from a shared link, shown above the list whatever the filters.
export function makeShared(ctx, box, { find, render, pick }) {
  let done = false, closed = false;
  return function update() {
    const id = ctx.shared;
    if (!id || closed) return;
    const j = find(id);
    const close = el('button', { type: 'button', class: 'btn ghost small', onclick: () => { closed = true; box.hidden = true; ctx.closeShared(); } }, 'Close');
    box.replaceChildren(el('div', { class: 'shared-head' }, el('h2', {}, j ? 'Role shared with you' : 'That shared role is no longer listed'), close));
    if (j) {
      box.append(asList(render(j)));
      if (!done) pick(id);
    }
    box.hidden = false;
    if (!done) box.scrollIntoView({ block: 'start' });
    done = true;
  };
}
