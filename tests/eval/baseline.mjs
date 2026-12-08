// Today's matching, run with the site's own code: Scale-up/Europe skill score and Transferable family fit.
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { suScore } from '../../docs/lib/score.js';
import { buildProfile } from '../../docs/lib/cv.js';

const require = createRequire(import.meta.url);
const Matcher = require('../../docs/match.js');
const root = new URL('../../', import.meta.url);
const vocab = JSON.parse(readFileSync(new URL('docs/skills.json', root)));
const tax = JSON.parse(readFileSync(new URL('docs/taxonomy/taxonomy.json', root)));
const [jobsPath, ...cvPaths] = process.argv.slice(2);
const jobs = JSON.parse(readFileSync(jobsPath));

const out = {};
for (const p of cvPaths) {
  const prof = buildProfile(readFileSync(p, 'utf8'), { vocab, tax, Matcher });
  const fam = Object.fromEntries(Matcher.score(prof.tr, tax).map((f) => [f.id, f.score]));
  out[p] = jobs.map((j) => {
    const jp = buildProfile(`${j.title}\n${j.text}`, { vocab, tax, Matcher }).su;
    const a = suScore({ Family: j.su_family || jp.families[0], Skills: jp.skills, Seniority: j.seniority }, prof.su).score;
    return { id: j.id, skills: a, family: Math.round(100 * (fam[j.fam_id] ?? 0)) };
  });
}
console.log(JSON.stringify(out));
