const DAY = 86400000;
const SOON = 14;

// "Closes tomorrow" for roles that carry a closing date (NHS Jobs, jobs.ac.uk); nothing for dates more than two weeks out.
export function closingLabel(expires, now = new Date()) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(expires || '');
  if (!m) return null;
  const end = new Date(+m[1], +m[2] - 1, +m[3]);
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const days = Math.round((end - today) / DAY);
  if (days < 0) return { text: 'Closing date passed', urgent: true };
  if (days >= SOON) return null;
  const text = days === 0 ? 'Closes today'
    : days === 1 ? 'Closes tomorrow'
    : days < 7 ? `Closes in ${days} days`
    : `Closes ${end.getDate()} ${end.toLocaleString('en-GB', { month: 'short' })}`;
  return { text, urgent: days <= 3 };
}
