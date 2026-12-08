const WORDS = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10 };
const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const termRe = (t) => new RegExp('(?<![a-z0-9+#])' + escapeRe(t.toLowerCase()) + '(?![a-z0-9+#])', 'g');

function skillsProfile(text, vocab) {
  const t = text.toLowerCase().replace(/\s+/g, ' ');
  const skills = Object.entries(vocab.skills)
    .filter(([, aliases]) => aliases.some((a) => termRe(a).test(t)))
    .map(([k]) => k);
  const counts = {};
  for (const [fam, terms] of Object.entries(vocab.families)) {
    counts[fam] = terms.reduce((n, term) => n + (t.match(termRe(term)) || []).length, 0);
  }
  const max = Math.max(1, ...Object.values(counts));
  const families = Object.entries(counts)
    .filter(([, n]) => n > 0 && n / max >= 0.34)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 4)
    .map(([f]) => f);
  const years = [...t.matchAll(/\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\+?\s*(?:years|yrs)/g)]
    .map((m) => Number(WORDS[m[1]] ?? m[1])).filter((n) => n < 40);
  const level = !years.length ? '' : Math.max(...years) >= 6 ? 'senior' : Math.max(...years) >= 3 ? 'mid' : 'early';
  return { skills, families, level };
}

export function buildProfile(text, { vocab, tax, Matcher }, label = '') {
  return { label, savedAt: new Date().toISOString(), su: skillsProfile(text, vocab), tr: Matcher.analyse(text, tax) };
}

function loadScript(src) {
  return new Promise((res, rej) => {
    const s = document.createElement('script');
    s.src = src; s.onload = res; s.onerror = () => rej(new Error('Could not load ' + src));
    document.head.append(s);
  });
}

let pdfjs;
const MAX_BYTES = 10 * 1024 * 1024;
const MAX_PAGES = 20;

async function loadPdf() {
  pdfjs ??= import('../vendor/pdf.min.mjs').then((m) => {
    m.GlobalWorkerOptions.workerSrc = new URL('../vendor/pdf.worker.min.mjs', import.meta.url).href;
    return m;
  });
  return pdfjs;
}

export async function readCvFile(file) {
  if (file.size > MAX_BYTES) throw new Error('That file is over 10 MB. A CV is usually much smaller: try exporting it again as PDF.');
  const name = file.name.toLowerCase();
  if (name.endsWith('.pdf') || file.type === 'application/pdf') {
    const lib = await loadPdf();
    // isEvalSupported off: fonts are never compiled to code, whatever the PDF contains.
    const doc = await lib.getDocument({ data: await file.arrayBuffer(), isEvalSupported: false, enableXfa: false }).promise;
    const pages = [];
    for (let i = 1; i <= Math.min(doc.numPages, MAX_PAGES); i++) {
      const items = (await (await doc.getPage(i)).getTextContent()).items;
      let line = '', lastY = null;
      const lines = [];
      // Rebuild lines from y positions: the transferable matcher reads date ranges line by line.
      for (const it of items) {
        const y = it.transform ? Math.round(it.transform[5]) : null;
        if (lastY !== null && y !== lastY && line.trim()) { lines.push(line); line = ''; }
        line += it.str + (it.hasEOL ? '\n' : ' ');
        lastY = y;
      }
      lines.push(line);
      pages.push(lines.join('\n'));
    }
    return pages.join('\n');
  }
  if (name.endsWith('.docx')) {
    if (!window.mammoth) await loadScript('vendor/mammoth.browser.min.js');
    return (await window.mammoth.extractRawText({ arrayBuffer: await file.arrayBuffer() })).value;
  }
  if (name.endsWith('.doc')) throw new Error('Old .doc files can’t be read. Save it as .docx or PDF and try again.');
  return file.text();
}
