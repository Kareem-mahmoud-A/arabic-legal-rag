# Arabic legal RAG over Egyptian statutes

Ask a question in Egyptian colloquial or formal Arabic about Egyptian law. The system answers
with the verbatim text of the article that governs it, the article number, the law, and where
the text came from, or it says plainly that the corpus does not cover the question.

Built to make one failure mode impossible: inventing a provision. The answering layer is
extractive, so every answer is a real article's text. It never paraphrases, summarises or
generates legal language.

- Live page: https://kareem-mahmoud-a.github.io/arabic-legal-rag/
- Corpus: 1,970 articles from 5 in-force laws, checked 22 Dec 2026

## Corpus and licensing

The statute text itself is not protected by copyright in Egypt. Law 82/2002 (Intellectual
Property Protection Law), Article 141, excludes "official documents ... such as the texts of
laws, regulations, decisions" from protection, whatever their language. The same article
protects *collections* of those documents when the collection is creative, so this project
takes only the raw article text and builds its own selection, ordering and structure.

| Law | Articles | In force from | Official Gazette |
| --- | --- | --- | --- |
| Labour Law 14/2025 | 311 | 2025-09-01 | No. 18 (bis), 3 May 2025 |
| Civil Code 131/1948 | 1,095 | 1949-10-15 | No. 108 bis, 29 Jul 1948 |
| Consumer Protection 181/2018 | 81 | 2018-09-14 | 2018 |
| Penal Code 58/1937 | 540 (62 repealed, excluded) | 1937-10-15 | 1937 |
| Rent Law 4/1996 | 5 | 1996-03-31 | 1996 |

Labour Law 12/2003 was repealed by Law 14/2025. Most "Egyptian labour law" text online is
still the repealed version, which is why the corpus pins 14/2025 and every answer carries the
date the text was checked.

## How it works

1. **Chunking.** One chunk per article, split on the statute's own `مادة (N)` markers, with
   issuing articles (`مواد الإصدار`, numbered in words) kept separate from body articles so
   numbers cannot collide. Articles marked `ملغاة` are excluded.
2. **Arabic normalisation.** NFKC, diacritics and tatweel stripped, alef/hamza/ya/ta-marbuta
   unified, Arabic-Indic digits folded, then light prefix/suffix stemming. The browser and the
   Python harness run the same rules.
3. **Retrieval.** BM25 (k1 1.2, b 0.75) over stems plus adjacent bigrams, with three extras: a
   boost when the query's own phrase appears in the article's opening sentence, a penalty when
   the question's rarest term is absent from that opening, and a soft prior for the law a
   question is about. An Egyptian-colloquial dictionary maps everyday wording onto statutory
   vocabulary ("رفدني" → "فصل، إنهاء عقد العمل").
4. **Answering.** Three outcomes: **answer** (strong match and a clear margin), **nearest
   article** (shown with a warning that it may not be the one), **refuse** (topic outside the
   corpus, or no lexical overlap). Every answered card shows the verbatim article, the law, the
   Official Gazette issue, the check date and a link to the source text.

## Results

Evaluation set: 66 questions with a known article, plus 15 questions whose topic is outside the
corpus. Written from the articles themselves; retrieval weights and thresholds were tuned on
this set, so treat it as a development set rather than a held-out benchmark.

| Metric | Value |
| --- | --- |
| Correct article ranked first | 53% |
| Correct article in top 3 | 62% |
| Correct article in top 5 | 71% |
| MRR | 0.60 |
| Precision when the page says "answer" | 77% |
| Questions answered (answer or nearest article) | 88% |
| Out-of-corpus questions refused | 87% |

`python3 tools/final_eval.py` reproduces these; `eval/results.json` holds every row.

## Known limits

- 56 Civil Code articles (54-80 and 389-417) are missing from the transcription source used.
- Not in the corpus: personal status (marriage, divorce, maintenance, inheritance), tax,
  company law, cheques, traffic, nationality, social insurance.
- Text comes from a published republication of the Official Gazette, cross-checked against
  gazette PDFs on samples; it is a transcription, not a certified copy.
- Amendments after 22 Dec 2026 are not tracked.
- Not legal advice, and not a substitute for a lawyer.

## Layout

```
index.html, index.js   the published page: a static build of the same engine, corpus inlined
tools/ar_norm.py       Arabic normalisation, stemming, dialect dictionary
tools/build_corpus.py  HTML -> article-level corpus (structural checks included)
tools/retriever.py     BM25 + expansion + extractive answering
tools/final_eval.py    evaluation harness
tools/export_web.py    emits the browser bundle (corpus + lexicon + numbers)
corpus/articles.json   1,970 articles with provenance per article
eval/questions.json    the evaluation set
eval/results.json      per-question results and the summary
web/App.tsx, web/retrieval.ts   the page's original sources (React UI, TypeScript engine port)
web/build/             what the published page is built from: retrieval.ts, app.js (plain DOM), gen_data.py
```

## Run it

```bash
python3 tools/final_eval.py       # retrieval and refusal numbers, writes eval/results.json
python3 tools/retriever.py 'كام يوم إجازة سنوية؟'
python3 tools/build_corpus.py     # rebuild corpus/articles.json from the source HTML (see note)
```

`build_corpus.py` expects the source HTML pages the corpus was built from (`raw/has_*.html`).
Those pages are not redistributed here, so the shipped `corpus/articles.json` is the build
output; `raw/` holds the gazette PDFs, the text extractions used for checking, and the two
robots.txt files of the sites that were read. Every script finds `corpus/`, `eval/` and `raw/`
relative to the repository root, so a clone runs where it is put.

The page is a static build of the same engine, not a second implementation:

```bash
cd web/build
python3 gen_data.py               # corpus + Arabic lexicon + eval numbers -> data.js
npx esbuild app.js --bundle --minify --charset=utf8 --format=iife --outfile=../../index.js
```
