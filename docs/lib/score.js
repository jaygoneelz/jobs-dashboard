export const EARLY = ['Graduate / Junior', 'Intern'];

export function suScore(j, su) {
  if (!su) return null;
  const fam = su.families.includes(j.Family);
  const jobSkills = j.Skills || [];
  const matched = jobSkills.filter((s) => su.skills.includes(s));
  let s;
  if (!jobSkills.length) s = fam ? 0.6 : 0.05;
  else s = (fam ? 0.55 : 0) + 0.45 * Math.min(1, matched.length / Math.min(jobSkills.length, 5));
  const lvl = su.level;
  if (lvl) {
    const jl = EARLY.includes(j.Seniority) ? 'early' : j.Seniority === 'Senior / Lead' ? 'senior' : 'mid';
    if (jl !== lvl) s *= (lvl === 'early' && jl === 'mid') || (lvl === 'mid' && jl !== 'mid') ? 0.8 : 0.55;
  }
  const tier = s >= 0.7 ? 'Strong' : s >= 0.5 ? 'Good' : s >= 0.3 ? 'Some' : 'Low';
  return { score: Math.round(s * 100), tier, matched };
}

export const trRank = (j, scores) => scores?.[j.family]?.score ?? 0;
