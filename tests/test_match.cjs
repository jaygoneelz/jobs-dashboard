// node tests/test_match.cjs samples/cv_game_developer.txt
const fs = require('fs');
const M = require('../docs/match.js');
const tax = JSON.parse(fs.readFileSync(__dirname + '/../docs/taxonomy/taxonomy.json'));
const p = M.analyse(fs.readFileSync(process.argv[2], 'utf8'), tax);
console.log(`groups ${Object.keys(p.clusters).length} | ~${p.years} yrs | ${p.level}`);
for (const r of M.score(p, tax).filter((r) => r.band)) console.log(`[${r.band.padEnd(8)}] ${r.score.toFixed(2)} ${r.id}${r.field ? ' (your field)' : ''}`);
