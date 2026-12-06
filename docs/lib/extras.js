// Filters, badges and actions every dashboard shares: new since last visit, hidden roles,
// pay below the visa minimum, hide and share.
import { visaPay, visaPayNote } from './salary.js';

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
    ].filter(Boolean));
  }

  function pass(j) {
    const k = id(j);
    if (st.fresh && !ctx.fresh.isNew(k)) return false;
    if (!st.hidden && ctx.isHidden(k)) return false;
    if (st.visa && pay(j)) return false;
    return true;
  }

  function badges(j) {
    const k = id(j);
    const v = pay(j);
    return [
      ctx.fresh.isNew(k) ? el('span', { class: 'badge fresh' }, 'New since last visit') : null,
      v ? el('span', { class: 'badge warn', title: visaPayNote(v) }, 'Below visa salary') : null,
      ctx.isHidden(k) ? el('span', { class: 'badge' }, 'Hidden') : null,
    ].filter(Boolean);
  }

  function note(j) {
    const v = pay(j);
    return v ? el('p', { class: 'visa-note' }, visaPayNote(v)) : null;
  }

  function actions(job) {
    const hidden = ctx.isHidden(job.id);
    const share = el('button', { type: 'button', class: 'btn ghost small share', onclick: (e) => ctx.share(job, e.currentTarget) }, 'Share');
    const hide = el('button', { type: 'button', class: 'btn ghost small hide', 'aria-pressed': String(hidden), onclick: () => ctx.setTrack(job, { hidden: !hidden }) }, hidden ? 'Unhide' : 'Hide');
    return [hide, share];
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
      box.append(render(j));
      if (!done) pick(id);
    }
    box.hidden = false;
    if (!done) box.scrollIntoView({ block: 'start' });
    done = true;
  };
}
