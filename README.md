# Arabic legal RAG over Egyptian statutes

Ask a question about Egyptian law in Egyptian colloquial or formal Arabic. The system answers
with the **verbatim text of the article** that governs it, the article number, the law, and where
the text came from. When no article covers the question it says so instead of guessing.

The design constraint is the failure mode that matters in law: **inventing a provision**. The
answering layer is extractive and cannot paraphrase, summarise or generate legal language, so
every answer is a real article's text.

- Live demo: <https://files.instinct.com/9g0ezvnwz6bp>
- Corpus: 378 in-force laws, 22,998 articles, checked 23 December 2026

## Results

81 evaluation questions: 66 whose answer is a known article, 15 whose topic is outside the
corpus. Same set throughout, so the numbers are comparable across changes.

| Metric | BM25 only | + semantic layer (shipped) |
| --- | --- | --- |
| Correct article ranked first | 36% | **41%** |
| Correct article in top 3 | 50% | **56%** |
| Correct article in top 5 | 62% | **65%** |
| MRR | 0.455 | **0.499** |
| Out-of-corpus questions refused | 87% | 87% |

Read them honestly: the questions were written from the articles themselves and the weights were
tuned on this set, so it is a development set, not a held-out benchmark. The page states this in
its own numbers section.

What did **not** work, and is recorded here so nobody repeats it: semantic-only candidate
selection followed by BM25 rescoring dropped R@1 to 32%, because exact-match articles fall
outside the semantic top 400. The shipped pipeline scores BM25 over the full inverted index and
fuses it with the semantic score.

## How it works

1. **Ingest.** The source site publishes 382 law pages; its sitemap lists them all. Each law is
   fetched once, parsed to article level on the statute's own `مادة (N)` markers, validated, and
   recorded in `corpus/manifest.json`, so a later run resumes instead of restarting. Repeal
   clauses ("يلغى القانون رقم X لسنة Y") are mined to build a supersession map: a repealed law
   stays out of the index, and a question about it can be pointed at its replacement.
2. **Normalise.** NFKC, diacritics and tatweel stripped, alef/hamza/ya/ta-marbuta unified,
   Arabic-Indic digits folded, then light prefix/suffix stemming. The browser and the Python
   harness run identical rules.
3. **Retrieve.** BM25 (k1 1.2, b 0.75) over stems and adjacent bigrams, plus a lead-sentence
   boost, a soft law prior from each law's own title, and an Egyptian-colloquial dictionary that
   maps everyday wording onto statutory vocabulary ("رفدني" → "فصل، إنهاء عقد العمل").
4. **Semantic layer.** TF-IDF → truncated SVD (LSA, 160 components) over the article stems. The
   query vector is the IDF-weighted mean of its terms' vectors; the final score is normalised
   BM25 plus cosine similarity (α = 1.0).
5. **Answer.** Three outcomes: **answer** (BM25 hit and a clear margin), **nearest article**
   (shown with a warning), **refuse** (topic outside the corpus, or no lexical overlap). Every
   answered card shows the verbatim article, the law, the gazette line, the check date and a link
   to the source.

### Why the index is prebuilt

22 MB of Arabic text is too much to tokenise in a browser. `tools/export_payload.py` and
`tools/export_postings.py` precompute everything the page needs:

| Blob | Contents | Size |
| --- | --- | --- |
| `TEXT_GZ` | all article texts, gzip + base64 | 8.5 MB |
| `VEC_DOCS`, `VEC_TERMS` | int8 LSA vectors, 128 dims kept | 6.9 MB |
| `postings.ts` | varint delta-encoded BM25 postings | 3.6 MB |
| `DF`, `DLEN`, `VOCAB` | global statistics | 0.3 MB |

The page decodes typed arrays and decompresses the text; it never builds an index at startup.
Measured: interactive in under 6 seconds on the preview, payload included.

## Corpus and licensing

The statute text itself is not protected by copyright in Egypt. Law 82/2002 (Intellectual
Property Protection Law), Article 141, excludes "official documents ... such as the texts of
laws, regulations, decisions" from protection, whatever their language. The same article protects
*collections* of those documents when the collection is creative, so this project takes only the
raw article text and builds its own selection, structure and index. Access respects robots.txt:
one otherwise useful Arabic legal site ("Google Search only") was not crawled.

Included: labour, civil code, civil and criminal procedure, penal code, commercial code
(including cheques), companies, income tax, VAT, social insurance, personal status, inheritance,
consumer protection, rent, traffic, nationality, data protection, and the rest of the published
set. Each law carries its number, article count, the source link and the last-amendment line the
source states.

Supersession detected from explicit repeal clauses: 12/2003 → 14/2025 (labour), 53/1973 → 6/2022,
136/2014 → 3/2024, 17/2019 → 187/2023.

## Known limits

- **Retrieval ceiling.** R@1 of 41% means roughly three in five questions show a real but not the
  best article. The next real gain is a multilingual embedding model, which needs a server: it
  cannot run in a sandboxed page without a model download or an API key.
- **In-force status.** Only explicit repeal clauses are detected. The source does not flag
  repealed laws at law level, so "in force" for the other 378 rests on the source's claim.
- **Transcription.** Text comes from a published republication of the Official Gazette,
  cross-checked against gazette PDFs on samples. It is not a certified copy. 56 Civil Code
  articles (54-80, 389-417) are missing from the source.
- **Amendments after 23 December 2026 are not tracked.**
- **No computation.** The tool never calculates shares, dues or amounts. Inheritance questions
  return article text with a standing warning that a court or Dar al-Ifta settles shares.
- **Not legal advice**, and not a substitute for a lawyer.

## Layout

```
tools/ingest.py          sitemap -> fetch -> parse -> manifest (resumable)
tools/build_all.py       merge laws, mine repeal clauses, build the supersession map
tools/ar_norm.py         Arabic normalisation, stemming, dialect dictionary
tools/retriever.py       BM25 + expansion + extractive answering
tools/build_semantic.py  TF-IDF -> LSA vectors
tools/export_*.py        payload, postings and lexicon for the page
tools/final_eval.py      evaluation harness (writes eval/results.json)
web/retrieval.ts         the page's engine: same rules, prebuilt statistics
web/App.tsx              the page
corpus/manifest.json     every law: status, article count, last amendment
corpus/law_rows.json     the coverage table data
corpus/supersession.json old law -> replacement
eval/questions.json      the evaluation set
eval/results.json       per-question results and the summary
```

Generated data (`corpus/laws/`, `corpus/articles_all.json`, `corpus/semantic.npz`, `raw/`) is not
committed; rebuild it with the commands below.

## Run it

```bash
pip install numpy scipy scikit-learn
python3 tools/ingest.py            # fetch every law from the sitemap (~2 min, resumable)
python3 tools/build_all.py         # merge + supersession map
python3 tools/build_semantic.py    # LSA vectors
python3 tools/final_eval.py        # retrieval numbers
python3 tools/retriever.py 'كام يوم إجازة سنوية؟'
```

`tools/retriever.py` takes any question and prints the article it would answer with, or that it
would refuse.
