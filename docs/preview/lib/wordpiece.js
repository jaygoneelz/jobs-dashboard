// BERT uncased WordPiece, matching the Hugging Face tokenizer the sweep uses for job fingerprints.

const isPunct = (c) => {
  const n = c.codePointAt(0);
  return (n >= 33 && n <= 47) || (n >= 58 && n <= 64) || (n >= 91 && n <= 96) || (n >= 123 && n <= 126) || /\p{P}/u.test(c);
};
const isCJK = (n) =>
  (n >= 0x4e00 && n <= 0x9fff) || (n >= 0x3400 && n <= 0x4dbf) || (n >= 0x20000 && n <= 0x2a6df) || (n >= 0x2a700 && n <= 0x2b73f) ||
  (n >= 0x2b740 && n <= 0x2b81f) || (n >= 0x2b820 && n <= 0x2ceaf) || (n >= 0xf900 && n <= 0xfaff) || (n >= 0x2f800 && n <= 0x2fa1f);

export function normalise(text) {
  let out = '';
  for (const c of text) {
    const n = c.codePointAt(0);
    if (n === 0 || n === 0xfffd || (/\p{C}/u.test(c) && !'\t\n\r'.includes(c))) continue;
    if (/\s/u.test(c)) out += ' ';
    else if (isCJK(n)) out += ` ${c} `;
    else out += c;
  }
  return out.toLowerCase().normalize('NFD').replace(/\p{Mn}/gu, '');
}

export function pretokenise(text) {
  const words = [];
  for (const chunk of text.split(/\s+/)) {
    let cur = '';
    for (const c of chunk) {
      if (isPunct(c)) {
        if (cur) words.push(cur);
        words.push(c);
        cur = '';
      } else cur += c;
    }
    if (cur) words.push(cur);
  }
  return words;
}

export function makeTokenizer(vocab, maxLen = 256) {
  const id = (t) => vocab[t];
  const [CLS, SEP, UNK] = [id('[CLS]'), id('[SEP]'), id('[UNK]')];
  const piece = (word) => {
    if ([...word].length > 100) return [UNK];
    const out = [];
    let start = 0;
    while (start < word.length) {
      let end = word.length, found;
      while (start < end) {
        const sub = (start > 0 ? '##' : '') + word.slice(start, end);
        if (sub in vocab) { found = vocab[sub]; break; }
        end--;
      }
      if (found === undefined) return [UNK];
      out.push(found);
      start = end;
    }
    return out;
  };
  return (text) => {
    const ids = pretokenise(normalise(text)).flatMap(piece).slice(0, maxLen - 2);
    return [CLS, ...ids, SEP];
  };
}
