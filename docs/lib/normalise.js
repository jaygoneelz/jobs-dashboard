const str = (v) => (v == null ? '' : String(v));
const safeUrl = (u) => (/^https?:\/\//i.test(u || '') ? u : '');
const levelOf = (s) => (/graduate|junior|intern|apprentice|entry/i.test(s || '') ? 'early' : /senior|lead|head|principal|director/i.test(s || '') ? 'senior' : 'mid');

export function normalise(view, r = {}) {
  if (view === 'transferable' || view === 'ukjobs') {
    return {
      id: str(r.id), view, title: str(r.title), employer: str(r.employer), city: str(r.city), country: 'UK',
      url: safeUrl(r.url), site: str(r.site), posted: str(r.posted), firstSeen: str(r.first_seen),
      salaryText: str(r.salary), family: str(r.family), level: levelOf(r.seniority),
    };
  }
  return {
    id: str(r['Job ID']), view, title: str(r.Title), employer: str(r.Employer), city: str(r.City),
    country: view === 'eu' ? str(r.Country) : 'UK',
    url: safeUrl(r['Apply URL']), site: str(r.ATS || r.Source), posted: str(r['Date Posted']),
    firstSeen: str(r['First Seen']), salaryText: str(view === 'eu' ? r.Salary : r['Salary (GBP)']),
    family: str(r.Family), level: levelOf(r.Seniority),
  };
}
