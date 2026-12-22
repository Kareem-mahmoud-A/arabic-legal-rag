// Arabic retrieval engine, a direct port of tools/ar_norm.py and tools/retriever.py.
// Same normalisation, same BM25 weights, so the page reproduces the evaluated numbers.
import { DOCS, LEX } from './data.js';
export type Doc = { i: string; l: string; f: string; n: string; k: string; t: string; g: string; d: string; u: string; s: string };

const TASHKEEL = /[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]/g;
const DIGITS: Record<string, string> = {};
'٠١٢٣٤٥٦٧٨٩'.split('').forEach((c, i) => (DIGITS[c] = String(i)));
'۰۱۲۳۴۵۶۷۸۹'.split('').forEach((c, i) => (DIGITS[c] = String(i)));
const LETTERS: Record<string, string> = { 'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ٲ': 'ا', 'ٳ': 'ا', 'ى': 'ي', 'ئ': 'ي', 'ؤ': 'و', 'ة': 'ه', 'ﻻ': 'لا', 'ﻼ': 'لا' };
const STOP = new Set(LEX.STOP);

export function normalize(text: string): string {
  let t = text.normalize('NFKC').replace(/\u0640/g, '');
  t = t.replace(TASHKEEL, '');
  t = t.replace(/[٠-٩۰-۹]/g, (c) => DIGITS[c] ?? c);
  t = t.replace(/[أإآٱٲٳىئؤةﻻﻼ]/g, (c) => LETTERS[c] ?? c);
  t = t.toLowerCase();
  t = t.replace(/[^\p{L}\p{N}_ ]+/gu, ' ');
  t = t.replace(/_+/g, ' ');
  return t.replace(/\s+/g, ' ').trim();
}

export function stem(tok: string): string {
  if (tok.length <= 3 || !/[\u0621-\u064a]/.test(tok)) return tok;
  for (const p of LEX.PREFIXES) {
    if (tok.startsWith(p) && tok.length - p.length >= 3) {
      tok = tok.slice(p.length);
      break;
    }
  }
  for (let pass = 0; pass < 2; pass++) {
    for (const suf of LEX.SUFFIXES) {
      const need = LEX.SHORT.includes(suf) ? 4 : 3;
      if (tok.endsWith(suf) && tok.length - suf.length >= need) {
        tok = tok.slice(0, tok.length - suf.length);
        break;
      }
    }
  }
  return tok;
}

export function tokenize(text: string): string[] {
  const out: string[] = [];
  for (const tok of normalize(text).split(' ')) {
    if (!tok || STOP.has(tok)) continue;
    const s = stem(tok);
    if (s && !STOP.has(s)) out.push(s);
  }
  return out;
}

function termsOf(text: string, bigrams = true): string[] {
  const uni = tokenize(text);
  if (!bigrams) return uni;
  const out = uni.slice();
  for (let i = 0; i + 1 < uni.length; i++) out.push(uni[i] + '_' + uni[i + 1]);
  return out;
}

export type Hit = { doc: Doc; score: number; cov: number; rare: boolean };
export type Answer = {
  decision: 'answer' | 'tentative' | 'refuse';
  reason: string;
  topic?: string;
  doc?: Doc;
  coverage: number;
  alternates: Doc[];
};

const K1 = 1.2;
const B = 0.75;
const BIGRAM_W = 0.3;
const LEAD_W = 0.9;
const LAW_W = 0.12;
const TAU = 0.5;
const TAU_LOW = 0.28;
const MIN_RATIO = 1.1;

type Index = {
  docs: Doc[];
  toks: string[][];
  tf: Map<string, number>[];
  df: Map<string, number>;
  postings: Map<string, [number, number][]>;
  lead: Set<string>[];
  avgdl: number;
  lawTokens: Record<string, Set<string>>;
  titleTokens: Record<string, Set<string>>;
  N: number;
};

let index: Index | null = null;

function build(): Index {
  const docs: Doc[] = [];
  const toks: string[][] = [];
  for (const d of DOCS) {
    const t = termsOf(d.t).concat(termsOf(d.l + ' ' + d.l, false));
    if (!t.length) continue;
    docs.push(d);
    toks.push(t);
  }
  const tf: Map<string, number>[] = [];
  const df = new Map<string, number>();
  const postings = new Map<string, [number, number][]>();
  const lead: Set<string>[] = [];
  let total = 0;
  docs.forEach((d, i) => {
    const c = new Map<string, number>();
    for (const t of toks[i]) c.set(t, (c.get(t) ?? 0) + 1);
    tf.push(c);
    c.forEach((_v, k) => df.set(k, (df.get(k) ?? 0) + 1));
    c.forEach((v, k) => {
      const list = postings.get(k) ?? [];
      list.push([i, v]);
      postings.set(k, list);
    });
    lead.push(new Set(termsOf(d.t.slice(0, 120))));
    total += toks[i].length;
  });
  const lawTokens: Record<string, Set<string>> = {};
  Object.entries(LEX.LAW_HINTS).forEach(([k, v]) => (lawTokens[k] = new Set(tokenize(v))));
  const titleTokens: Record<string, Set<string>> = {};
  docs.forEach((d) => {
    if (!titleTokens[d.s]) titleTokens[d.s] = new Set(tokenize(d.f + ' ' + d.l));
  });
  return { docs, toks, tf, df, postings, lead, avgdl: total / Math.max(1, docs.length), lawTokens, titleTokens, N: docs.length };
}

function getIndex(): Index {
  if (!index) index = build();
  return index;
}

function idf(ix: Index, term: string): number {
  const n = ix.df.get(term) ?? 0;
  return Math.log(1 + (ix.N - n + 0.5) / (n + 0.5));
}

function expand(q: string): { base: string[]; extra: string[] } {
  const norm = normalize(q);
  const base = tokenize(q);
  const extra: string[] = [];
  const phrases = Object.keys(LEX.SYNONYMS).sort((a, b) => b.length - a.length);
  for (const p of phrases) {
    if (norm.includes(p)) extra.push(...tokenize(LEX.SYNONYMS[p]));
  }
  return { base, extra };
}

function outOfScope(q: string): string | null {
  const qt = new Set(tokenize(q));
  let best: [number, string] | null = null;
  for (const [phrase, label] of Object.entries(LEX.OUT_OF_SCOPE)) {
    const need = tokenize(phrase);
    if (!need.length) continue;
    if (need.every((t) => qt.has(t))) {
      if (!best || need.length > best[0]) best = [need.length, label];
    }
  }
  return best ? best[1] : null;
}

function articleQuery(q: string): { slug: string; num: number } | null {
  const norm = normalize(q);
  const m = norm.match(/(?:ال)?ماده\s*(\d{1,4})/);
  if (!m) return null;
  const num = parseInt(m[1], 10);
  const ix = getIndex();
  const qt = new Set(tokenize(q));
  let best = '';
  let bestHit = 0;
  for (const [slug, toks] of Object.entries(ix.titleTokens)) {
    let hit = 0;
    toks.forEach((t) => { if (qt.has(t)) hit++; });
    if (hit > bestHit) { best = slug; bestHit = hit; }
  }
  return { slug: best || '*', num };
}

export function search(q: string, k = 5): Hit[] {
  const ix = getIndex();
  const { base, extra } = expand(q);
  if (!base.length && !extra.length) return [];
  const qw = new Map<string, number>();
  const bump = (t: string, w: number) => qw.set(t, (qw.get(t) ?? 0) + w);
  base.forEach((t) => bump(t, 1));
  termsOf(base.join(' ')).forEach((t) => { if (t.includes('_')) bump(t, BIGRAM_W); });
  extra.forEach((t) => bump(t, 0.55));

  const scores = new Map<number, number>();
  qw.forEach((w, t) => {
    const list = ix.postings.get(t);
    if (!list) return;
    const idfT = idf(ix, t);
    for (const [i, f] of list) {
      const dl = ix.toks[i].length;
      const denom = f + K1 * (1 - B + (B * dl) / ix.avgdl);
      scores.set(i, (scores.get(i) ?? 0) + (w * idfT * f * (K1 + 1)) / denom);
      if (ix.lead[i].has(t)) {
        const mult = t.includes('_') ? 3 : 1;
        scores.set(i, (scores.get(i) ?? 0) + LEAD_W * mult * w * idfT);
      }
    }
  });

  const uniq = [...new Set(base.concat(extra))].filter((t) => !t.includes('_') && (ix.df.get(t) ?? 0) > 0);
  let key: string | null = null;
  let keyIdf = -1;
  for (const t of uniq) {
    const v = idf(ix, t);
    if (v > keyIdf) { key = t; keyIdf = v; }
  }
  if (key) {
    scores.forEach((v, i) => {
      if (!ix.lead[i].has(key as string)) scores.set(i, v * 0.85);
    });
  }

  const qt = new Set(base.concat(extra));
  scores.forEach((v, i) => {
    const aff = [...(ix.lawTokens[ix.docs[i].s] ?? [])].filter((t) => qt.has(t)).length;
    if (aff) scores.set(i, v * (1 + LAW_W * Math.min(aff, 4)));
  });

  const ranked = [...scores.entries()].sort((a, b) => b[1] - a[1]).slice(0, k);
  return ranked.map(([i, score]) => {
    const c = ix.tf[i];
    const coreSet = new Set(base.concat(extra).filter((t) => (ix.df.get(t) ?? 0) > 0));
    const core = [...coreSet];
    let total = 0;
    let got = 0;
    let rare = false;
    let rareIdf = -1;
    for (const t of core) {
      const w = idf(ix, t);
      total += w;
      if (c.has(t)) got += w;
      if (w > rareIdf) { rareIdf = w; rare = c.has(t); }
    }
    return { doc: ix.docs[i], score, cov: total ? got / total : 0, rare };
  });
}

export function answer(q: string): Answer {
  const direct = articleQuery(q);
  if (direct) {
    const ix = getIndex();
    const hit = ix.docs.find((d) => d.k === 'body' && d.n === String(direct.num) && (direct.slug === '*' || d.s === direct.slug));
    if (hit) return { decision: 'answer', reason: 'explicit article reference', doc: hit, coverage: 1, alternates: [] };
  }
  const topic = outOfScope(q);
  const hits = search(q, 4);
  if (topic) return { decision: 'refuse', reason: 'out_of_scope', topic, coverage: hits[0]?.cov ?? 0, alternates: [] };
  if (!hits.length) return { decision: 'refuse', reason: 'no term matched', coverage: 0, alternates: [] };
  const [top, second] = hits;
  const ratio = top.score / Math.max(second ? second.score : 1e-9, 1e-9);
  const alts = hits.slice(1, 3).map((h) => h.doc);
  if (top.cov >= TAU && ratio >= MIN_RATIO && top.rare) {
    return { decision: 'answer', reason: 'retrieved', doc: top.doc, coverage: top.cov, alternates: alts };
  }
  if (top.cov >= TAU_LOW) {
    return { decision: 'tentative', reason: top.cov >= TAU ? 'close call' : 'weak match', doc: top.doc, coverage: top.cov, alternates: alts };
  }
  return { decision: 'refuse', reason: 'weak match', coverage: top.cov, alternates: alts };
}

export function citation(d: Doc): string {
  if (d.k === 'issuing') return `${d.n} من ${d.f}`;
  return `المادة ${d.n} من ${d.f}`;
}

export const ENGINE = { docs: DOCS.length, tau: TAU, tauLow: TAU_LOW, minRatio: MIN_RATIO };
