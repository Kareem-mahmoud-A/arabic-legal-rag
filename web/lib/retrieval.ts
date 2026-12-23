// Arabic legal retrieval engine for the page.
// Mirrors tools/ar_norm.py + tools/retriever.py, but every corpus statistic is
// prebuilt: BM25 postings, LSA vectors and token counts ship as binary blobs, so
// the page decodes arrays instead of tokenising 22 MB of Arabic at startup.
import { DF, DLEN, DOCS, K, LAWS, N, TEXT_GZ, VEC_DOCS, VEC_TERMS, VOCAB } from '../data/payload';
import { POSTINGS_B64 } from '../data/postings';
import { LEX } from '../data/lexicon';

const K1 = 1.2;
const B = 0.75;
const BIGRAM_W = 0.3;
const LEAD_W = 0.9;
const LAW_W = 0.12;
const ALPHA = 1.0;      // weight of the semantic score against normalised BM25
const TAU = 0.5;
const TAU_LOW = 0.28;
const MIN_RATIO = 1.1;

// ---------------------------------------------------------------- normalisation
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
  t = t.toLowerCase().replace(/[^\p{L}\p{N}_ ]+/gu, ' ');
  return t.replace(/_+/g, ' ').replace(/\s+/g, ' ').trim();
}

export function stem(tok: string): string {
  if (tok.length <= 3 || !/[\u0621-\u064a]/.test(tok)) return tok;
  for (const p of LEX.PREFIXES) {
    if (tok.startsWith(p) && tok.length - p.length >= 3) { tok = tok.slice(p.length); break; }
  }
  for (let pass = 0; pass < 2; pass++) {
    for (const suf of LEX.SUFFIXES) {
      const need = LEX.SHORT.includes(suf) ? 4 : 3;
      if (tok.endsWith(suf) && tok.length - suf.length >= need) { tok = tok.slice(0, tok.length - suf.length); break; }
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

// ------------------------------------------------------------------- decoding
function fromB64(b64: string): Uint8Array {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

async function gunzip(b64: string): Promise<string> {
  const bytes = fromB64(b64);
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).text();
}

export type Law = { slug: string; short: string; full: string; gaz: string; asOf: string; url: string };
export type Doc = { law: Law; label: string; kind: string; text: string; id: string };

type Engine = {
  texts: string[];
  docVec: Int8Array;
  termVec: Int8Array;
  vocab: Map<string, number>;
  df: Int32Array;
  dlen: Int16Array;
  avgdl: number;
  postings: Map<number, { docs: Int32Array; tf: Uint16Array }>;
  lawTokens: Set<string>[];
  titleTokens: Map<number, Set<string>>;
};

let enginePromise: Promise<Engine> | null = null;

function decodePostings(): Map<number, { docs: Int32Array; tf: Uint16Array }> {
  const buf = fromB64(POSTINGS_B64);
  const out = new Map<number, { docs: Int32Array; tf: Uint16Array }>();
  let p = 0;
  const readVarint = () => {
    let shift = 0;
    let val = 0;
    for (;;) {
      const b = buf[p++];
      val |= (b & 0x7f) << shift;
      if (!(b & 0x80)) break;
      shift += 7;
    }
    return val;
  };
  for (let t = 0; t < VOCAB.split(' ').length; t++) {
    const n = readVarint();
    const docs = new Int32Array(n);
    const tf = new Uint16Array(n);
    let prev = 0;
    for (let i = 0; i < n; i++) {
      prev += readVarint();
      docs[i] = prev;
      tf[i] = readVarint();
    }
    out.set(t, { docs, tf });
  }
  return out;
}

export function loadEngine(): Promise<Engine> {
  if (enginePromise) return enginePromise;
  enginePromise = (async () => {
    const text = await gunzip(TEXT_GZ);
    const texts = text.split('\u0001');
    const docVec = new Int8Array(fromB64(VEC_DOCS).buffer);
    const termVec = new Int8Array(fromB64(VEC_TERMS).buffer);
    const df = new Int32Array(fromB64(DF).buffer);
    const dlen = new Int16Array(fromB64(DLEN).buffer);
    const vocab = new Map<string, number>();
    VOCAB.split(' ').forEach((t, i) => vocab.set(t, i));
    let total = 0;
    for (let i = 0; i < dlen.length; i++) total += dlen[i];
    const lawTokens: Set<string>[] = LAWS.map((l) => new Set(tokenize(l.full + ' ' + l.short)));
    const titleTokens = new Map<number, Set<string>>();
    LAWS.forEach((l, i) => titleTokens.set(i, new Set(tokenize(l.full + ' ' + l.short))));
    return {
      texts, docVec, termVec, vocab, df, dlen, avgdl: total / dlen.length,
      postings: decodePostings(), lawTokens, titleTokens,
    };
  })();
  return enginePromise;
}

// ------------------------------------------------------------------- scoring
function idf(ix: Engine, term: string): number {
  const j = ix.vocab.get(term);
  const n = j === undefined ? 0 : ix.df[j];
  return Math.log(1 + (N - n + 0.5) / (n + 0.5));
}

function expand(q: string): { base: string[]; extra: string[] } {
  const norm = normalize(q);
  const base = tokenize(q);
  const extra: string[] = [];
  for (const p of Object.keys(LEX.SYNONYMS).sort((a, b) => b.length - a.length)) {
    if (norm.includes(p)) extra.push(...tokenize(LEX.SYNONYMS[p]));
  }
  return { base, extra };
}

export function outOfScope(q: string): string | null {
  const qt = new Set(tokenize(q));
  let best: [number, string] | null = null;
  for (const [phrase, label] of Object.entries(LEX.OUT_OF_SCOPE)) {
    const need = tokenize(phrase);
    if (need.length && need.every((t) => qt.has(t))) {
      if (!best || need.length > best[0]) best = [need.length, label];
    }
  }
  return best ? best[1] : null;
}

export function inheritanceIntent(q: string): boolean {
  const n = normalize(q);
  return LEX.INHERITANCE_TERMS.some((t) => n.includes(t));
}

export type Hit = { doc: Doc; bm25: number; sem: number; score: number };

export function docAt(ix: Engine, i: number): Doc {
  const [lawIdx, label, kind] = DOCS[i];
  return { law: LAWS[lawIdx], label, kind, text: ix.texts[i], id: `${LAWS[lawIdx].slug}:${label}` };
}

export function search(ix: Engine, q: string, k = 5): Hit[] {
  const { base, extra } = expand(q);
  const qw = new Map<string, number>();
  const bump = (t: string, w: number) => qw.set(t, (qw.get(t) ?? 0) + w);
  base.forEach((t) => bump(t, 1));
  termsOf(base.join(' ')).forEach((t) => { if (t.includes('_')) bump(t, BIGRAM_W); });
  extra.forEach((t) => bump(t, 0.55));

  const bm25 = new Float32Array(N);
  qw.forEach((w, t) => {
    const j = ix.vocab.get(t);
    if (j === undefined) return;
    const pl = ix.postings.get(j);
    if (!pl) return;
    const idfT = idf(ix, t);
    for (let p = 0; p < pl.docs.length; p++) {
      const d = pl.docs[p];
      const f = pl.tf[p];
      const dl = ix.dlen[d] || 1;
      bm25[d] += (w * idfT * f * (K1 + 1)) / (f + K1 * (1 - B + (B * dl) / ix.avgdl));
    }
  });

  // law prior from the law's own title words
  const qt = new Set(base.concat(extra));
  let maxBm = 0;
  for (let d = 0; d < N; d++) if (bm25[d] > maxBm) maxBm = bm25[d];
  if (maxBm === 0) maxBm = 1;

  // semantic score: IDF-weighted mean of the query terms' LSA vectors
  const idx: number[] = [];
  const wts: number[] = [];
  let wsum = 0;
  for (const t of new Set(base.concat(extra))) {
    const j = ix.vocab.get(t);
    if (j === undefined) continue;
    const w = idf(ix, t);
    idx.push(j);
    wts.push(w);
    wsum += w;
  }
  const qv = new Float32Array(K);
  if (wsum > 0) {
    for (let a = 0; a < idx.length; a++) {
      const j = idx[a];
      const w = wts[a] / wsum;
      const off = j * K;
      for (let d = 0; d < K; d++) qv[d] += ix.termVec[off + d] * w;
    }
    let n = 0;
    for (let d = 0; d < K; d++) n += qv[d] * qv[d];
    n = Math.sqrt(n) || 1;
    for (let d = 0; d < K; d++) qv[d] /= n;
  }
  const sem = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    const off = i * K;
    let s = 0;
    for (let d = 0; d < K; d++) s += ix.docVec[off + d] * qv[d];
    sem[i] = s / 127;
  }

  const scored: Hit[] = [];
  for (let d = 0; d < N; d++) {
    const b = bm25[d];
    const s = sem[d];
    if (b <= 0 && s <= 0) continue;
    const aff = countAffinity(ix, d, qt);
    const prior = aff ? 1 + LAW_W * Math.min(aff, 4) : 1;
    scored.push({ doc: docAt(ix, d), bm25: b, sem: s, score: (b / maxBm) * prior + ALPHA * s });
  }
  scored.sort((a, b) => b.score - a.score);
  return scored.slice(0, k);
}

function countAffinity(ix: Engine, d: number, qt: Set<string>): number {
  const toks = ix.lawTokens[DOCS[d][0]];
  let n = 0;
  for (const t of qt) if (toks.has(t)) n++;
  return n;
}

// -------------------------------------------------------------------- answer
export type Answer = {
  decision: 'answer' | 'tentative' | 'refuse';
  reason: string;
  topic?: string;
  notice?: 'inheritance';
  doc?: Doc;
  coverage: number;
  alternates: Doc[];
};

export function answer(ix: Engine, q: string): Answer {
  const topic = outOfScope(q);
  const inh = inheritanceIntent(q);
  const hits = search(ix, q, 4);
  const notice = inh ? ('inheritance' as const) : undefined;
  if (topic) return { decision: 'refuse', reason: 'out_of_scope', topic, notice, coverage: 0, alternates: [] };
  if (!hits.length) return { decision: 'refuse', reason: 'no term matched', notice, coverage: 0, alternates: [] };
  const [top, second] = hits;
  const ratio = top.score / Math.max(second ? second.score : 1e-9, 1e-9);
  const alts = hits.slice(1, 3).map((h) => h.doc);
  if (top.bm25 > 0 && ratio >= MIN_RATIO) {
    return { decision: 'answer', reason: 'retrieved', notice, doc: top.doc, coverage: 1, alternates: alts };
  }
  if (top.score > 0.02) {
    return { decision: 'tentative', reason: ratio >= MIN_RATIO ? 'weak match' : 'close call', notice, doc: top.doc, coverage: 1, alternates: alts };
  }
  return { decision: 'refuse', reason: 'weak match', notice, coverage: 0, alternates: alts };
}

export function citation(d: Doc): string {
  return d.kind === 'i' ? `${d.label} من ${d.law.full}` : `المادة ${d.label} من ${d.law.full}`;
}

export const STATS = { docs: N, laws: LAWS.length, dims: K, alpha: ALPHA };
