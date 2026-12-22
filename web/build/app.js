// Arabic legal RAG page: search box, extractive answer card, the numbers, the corpus, the limits.
import { answer, citation, ENGINE } from './retrieval.js';
import { LAWS, EVAL } from './data.js';

const EXAMPLES = [
  'المادة 147 من القانون المدني',
  'الضمان على السلع المعمرة كام سنة؟',
  'المادة 90 من قانون العمل',
  'الطفل يشتغل كام ساعة في اليوم؟',
  'نصيب البنت في الميراث',
];

const fmt = (x) => Math.round(x * 100) + '%';
const arNum = (n) => n.toLocaleString('ar-EG');
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
};

function sourceLine(doc) {
  const p = el('p', 'src');
  p.append(el('span', null, doc.g), el('span', 'dot', '·'), el('span', null, 'اتشيكت ' + doc.d), el('span', 'dot', '·'));
  const a = el('a', null, 'النص عند المصدر');
  a.href = doc.u;
  a.target = '_blank';
  a.rel = 'noopener';
  p.append(a);
  return p;
}

function articleCard(doc, alternates) {
  const wrap = el('div', 'article');
  wrap.append(el('p', 'cite', citation(doc)), el('blockquote', 'quote', doc.t), sourceLine(doc));
  if (alternates && alternates.length) {
    const box = el('div', 'alts');
    box.append(el('p', 'alts-label', 'مواد تانية قريبة من السؤال'));
    const ul = el('ul');
    alternates.forEach((a) => {
      const li = el('li');
      const link = el('a', null, citation(a));
      link.href = a.u;
      link.target = '_blank';
      link.rel = 'noopener';
      li.append(link, el('span', 'alt-text', a.t.slice(0, 110) + '…'));
      ul.append(li);
    });
    box.append(ul);
    wrap.append(box);
  }
  return wrap;
}

function renderResult(res, query) {
  if (res.decision === 'refuse') {
    const box = el('div', 'result result-refuse');
    box.append(el('p', 'badge', 'مش في النصوص اللي عندي'));
    box.append(el('p', null, res.topic
      ? 'الموضوع ده (' + res.topic + ') مش موجود في القوانين اللي في الصفحة، فمش هخمّن.'
      : 'مفيش مادة في القوانين اللي عندي قريبة من السؤال ده بالدرجة اللي تخليني أجاوب من غير تخمين.'));
    box.append(el('p', 'hint', 'اللي موجود: العمل، المدني، حماية المستهلك، العقوبات، الإيجار. جرّب تعيد صياغة السؤال بكلمات قانونية، أو اكتب رقم المادة زي «المادة 147 من القانون المدني».'));
    return box;
  }
  const unsure = res.decision === 'tentative';
  const box = el('div', unsure ? 'result result-unsure' : 'result');
  box.append(el('p', 'badge', unsure ? 'أقرب مادة لقيتها، راجعها بنفسك' : 'المادة اللي بتجاوب على سؤالك'));
  if (unsure) {
    box.append(el('p', 'hint', res.reason === 'close call'
      ? 'فيه أكتر من مادة قريبة من صياغة السؤال، فمش متأكد إن دي بالظبط اللي بتقصدها. النص اللي تحت هو نص المادة زي ما هو.'
      : 'الجزء اللي فهمته من السؤال مالوش مقابل مباشر في نص المادة. اقرا النص اللي تحت وشوف.'));
  }
  box.append(articleCard(res.doc, res.alternates));
  box.append(el('p', 'asked', 'سؤالك: «' + query + '»'));
  return box;
}

function fact(label, value) {
  const d = el('div', 'fact');
  d.append(el('b', null, value), el('span', null, label));
  return d;
}

function build() {
  const main = document.getElementById('app');

  const head = el('header');
  head.append(el('h1', null, 'اسأل في القانون المصري'));
  head.append(el('p', 'fact-line', arNum(EVAL.corpus_articles) + ' مادة من ' + LAWS.length + ' قوانين سارية'));
  head.append(el('p', 'intro', 'اكتب سؤالك بالمصري أو بالفصحى، والصفحة ترجّع نص المادة ورقمها والمصدر. لو الموضوع مش في النصوص اللي عندها، بتقولك كده بدل ما تخترع مادة.'));
  main.append(head);

  const search = el('section');
  search.append(el('h2', null, 'اسأل'));
  const row = el('div', 'search');
  const input = el('input');
  input.type = 'text';
  input.id = 'q';
  input.placeholder = 'سؤالك';
  input.setAttribute('aria-label', 'سؤالك');
  const btn = el('button', 'primary', 'اسأل');
  row.append(input, btn);
  search.append(row);

  const chips = el('div', 'chips');
  EXAMPLES.forEach((q) => {
    const c = el('button', 'chip', q);
    c.type = 'button';
    c.addEventListener('click', () => { input.value = q; run(q); });
    chips.append(c);
  });
  search.append(chips);

  const out = el('div', 'out');
  out.append(el('p', 'hint', 'لسه مفيش سؤال. ابدأ بواحد من الأمثلة اللي فوق، أو اكتب سؤالك.'));
  search.append(out);

  const run = (text) => {
    const q = (text || '').trim();
    if (!q) return;
    const res = answer(q);
    out.replaceChildren(renderResult(res, q));
  };
  btn.addEventListener('click', () => run(input.value));
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') run(input.value); });
  main.append(search);

  const nums = el('section');
  nums.append(el('h2', null, 'النتايج على أسئلة معروفة إجابتها'));
  const facts = el('div', 'facts');
  facts.append(
    fact('أسئلة اتقاست', EVAL.in_corpus + ' سؤال جوابهم مادة معروفة، و' + EVAL.out_of_corpus + ' سؤال برّه النصوص'),
    fact('المادة الصح في المركز الأول', fmt(EVAL.recall_at_1)),
    fact('المادة الصح في أول ٣', fmt(EVAL.recall_at_3)),
    fact('المادة الصح في أول ٥', fmt(EVAL.recall_at_5)),
    fact('متوسط الترتيب (MRR)', EVAL.mrr.toFixed(2)),
    fact('دقة الإجابات اللي اتقال عليها «إجابة»', fmt(EVAL.confident_precision)),
  );
  nums.append(facts);
  nums.append(el('p', null, 'من الأسئلة اللي برّه النصوص، الصفحة رفضت ' + fmt(EVAL.refuse_rate_out_of_corpus) + ' منها. الباقي بيظهر كـ«أقرب مادة» مع تحذير، مش كإجابة.'));
  const note = el('div', 'callout');
  note.append(el('b', null, 'اقرا الرقم ده صح'), el('p', null, 'الأرقام دي على ' + EVAL.eval_questions + ' سؤال اتكتبوا من نص المواد نفسها، وأوزان البحث اتظبطت عليهم. مجموعة بالحجم ده بتديك اتجاه، مش ضمان. المادة الصح مش دايمًا في المركز الأول، وده سبب إن الصفحة بتوريك النص كامل والمصدر بدل ما تكتفي بجملة.'));
  nums.append(note);
  main.append(nums);

  const corpus = el('section');
  corpus.append(el('h2', null, 'القوانين اللي في الصفحة'));
  const table = el('table', 'laws');
  const thead = el('thead');
  const hr = el('tr');
  ['القانون', 'المواد', 'العمل من', 'الجريدة الرسمية'].forEach((h) => hr.append(el('th', null, h)));
  thead.append(hr);
  table.append(thead);
  const tbody = el('tbody');
  LAWS.forEach((l) => {
    const tr = el('tr');
    const first = el('td');
    first.append(el('b', null, l.short), el('span', 'law-full', l.full));
    tr.append(first, el('td', null, arNum(l.count) + (l.repealed ? ' (' + l.repealed + ' ملغاة مستبعدة)' : '')), el('td', null, l.inForce), el('td', null, l.gazette));
    tbody.append(tr);
  });
  table.append(tbody);
  corpus.append(table);
  corpus.append(el('p', 'caption', 'التواريخ دي تاريخ العمل بالقانون. النصوص اتشيكت ٢٢ ديسمبر ٢٠٢٦.'));
  main.append(corpus);

  const limits = el('section');
  limits.append(el('h2', null, 'حاجات لازم تعرفها قبل ما تعتمد على إجابة'));
  const ul = el('ul', 'limits');
  [
    'قانون العمل هنا هو ١٤ لسنة ٢٠٢٥، اللي ألغى ١٢ لسنة ٢٠٠٣ من أول سبتمبر ٢٠٢٥. أي نص قديم بيقول غير كده بقى ملغي.',
    'مش في الكوربس: الأحوال الشخصية (جواز، طلاق، نفقة، ميراث)، الضرايب، الشركات، الشيكات، المرور، الجنسية، التأمينات. لو سألت فيهم الصفحة بترفض.',
    '٥٦ مادة من القانون المدني (من ٥٤ لـ ٨٠، ومن ٣٨٩ لـ ٤١٧) ناقصة من النسخة اللي اتبنى عليها الكوربس.',
    'النص هنا منسوخ من نسخة منشورة على الإنترنت ومتشيك عليه ضد الجريدة الرسمية في عيّنات. لو الحكم بيتوقف على رقم أو مبلغ، راجع الجريدة الرسمية أو محامي.',
    'التعديلات اللي حصلت بعد ٢٢ ديسمبر ٢٠٢٦ مش في الصفحة.',
    'الصفحة دي مش بديل عن محامي، ومش بتدي رأي قانوني في حالة معينة.',
  ].forEach((t) => ul.append(el('li', null, t)));
  limits.append(ul);
  main.append(limits);

  const close = el('footer');
  close.append(el('p', null, 'الإجابة دايمًا نص مادة حقيقية مع رقمها ومصدرها. الصفحة مش بتعيد صياغة القانون بكلماتها، عشان كده مش ممكن تختلق مادة. الأرقام والحدود اللي فوق جزء من التسليم، مش حاشية.'));
  main.append(close);
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build);
else build();
