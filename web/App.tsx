import React, { useMemo, useState } from 'react';
import { Bullets, Callout, Caption, Closing, Facts, FileCard, FileButton, Group, Header, Paragraph, Rows, Row, TextField, TextLink } from '@instinct/files';
import { EVAL, LAWS } from './data/corpus';
import { answer, citation, search, type Answer, type Hit } from './lib/retrieval';

const EXAMPLES = [
    'المادة 147 من القانون المدني',
    'الضمان على السلع المعمرة كام سنة؟',
    'المادة 90 من قانون العمل',
    'الطفل يشتغل كام ساعة في اليوم؟',
    'نصيب البنت في الميراث',
];

const fmt = (x: number) => `${Math.round(x * 100)}%`;

function SourceLine({ doc }: { doc: Hit['doc'] }) {
    return <p className="lg-src">
        <span>{doc.g}</span>
        <span className="lg-dot">·</span>
        <span>اتشيكت {doc.d}</span>
        <span className="lg-dot">·</span>
        <TextLink href={doc.u}>النص عند المصدر</TextLink>
    </p>;
}

function ArticleCard({ doc, alternates }: { doc: Hit['doc']; alternates: Hit['doc'][] }) {
    return <div className="lg-article">
        <p className="lg-cite">{citation(doc)}</p>
        <blockquote className="lg-quote">{doc.t}</blockquote>
        <SourceLine doc={doc} />
        {alternates.length > 0 && <div className="lg-alts">
            <p className="lg-alts-label">مواد تانية قريبة من السؤال</p>
            <ul>
                {alternates.map((a) => <li key={a.i}>
                    <TextLink href={a.u}>{citation(a)}</TextLink>
                    <span className="lg-alt-text">{a.t.slice(0, 110)}…</span>
                </li>)}
            </ul>
        </div>}
    </div>;
}

function Result({ res, query }: { res: Answer; query: string }) {
    if (res.decision === 'refuse') {
        return <div className="lg-result lg-result-refuse">
            <p className="lg-badge">مش في النصوص اللي عندي</p>
            <Paragraph>
                {res.topic
                    ? `الموضوع ده (${res.topic}) مش موجود في القوانين اللي في الصفحة، فمش هخمّن.`
                    : 'مفيش مادة في القوانين اللي عندي قريبة من السؤال ده بالدرجة اللي تخليني أجاوب من غير تخمين.'}
            </Paragraph>
            <p className="lg-hint">اللي موجود: العمل، المدني، حماية المستهلك، العقوبات، الإيجار. جرّب تعيد صياغة السؤال بكلمات قانونية، أو اكتب رقم المادة زي «المادة 147 من القانون المدني».</p>
        </div>;
    }
    const doc = res.doc!;
    const unsure = res.decision === 'tentative';
    return <div className={unsure ? 'lg-result lg-result-unsure' : 'lg-result'}>
        <p className="lg-badge">{unsure ? 'أقرب مادة لقيتها، راجعها بنفسك' : 'المادة اللي بتجاوب على سؤالك'}</p>
        {unsure && <p className="lg-hint">
            {res.reason === 'close call'
                ? 'فيه أكتر من مادة قريبة من صياغة السؤال، فمش متأكد إن دي بالظبط اللي بتقصده. النص اللي تحت هو نص المادة زي ما هو.'
                : 'الجزء اللي فهمته من السؤال مالوش مقابل مباشر في نص المادة. اقرا النص اللي تحت وشوف.'}
        </p>}
        <ArticleCard doc={doc} alternates={res.alternates} />
        <p className="lg-q">سؤالك: «{query}»</p>
    </div>;
}

export function App() {
    const [query, setQuery] = useState('');
    const [asked, setAsked] = useState('');
    const [result, setResult] = useState<Answer | null>(null);

    const run = (text: string) => {
        const q = text.trim();
        if (!q) return;
        setAsked(q);
        setResult(answer(q));
    };

    const lawRows = useMemo(() => LAWS.map((l, i) => ({
        n: i + 1,
        name: l.short,
        detail: `${l.full} — ${l.count.toLocaleString('ar-EG')} مادة${l.repealed ? `، و${l.repealed} مادة ملغاة مستبعدة` : ''}`,
        value: l.inForce,
    })), []);

    return <FileCard lang="ar" dir="rtl">
        <Header
            title="اسأل في القانون المصري"
            fact={`${EVAL.corpus_articles.toLocaleString('ar-EG')} مادة من ${LAWS.length} قوانين سارية`}
            intro="اكتب سؤالك بالمصري أو بالفصحى، والصفحة ترجّع نص المادة ورقمها والمصدر. لو الموضوع مش في النصوص اللي عندها، بتقولك كده بدل ما تخترع مادة."
        />

        <Group label="السؤال" heading="اسأل">
            <div className="lg-search" onKeyDown={(e) => { if (e.key === 'Enter') run(query); }}>
                <TextField label="سؤالك" value={query} onChange={setQuery} />
                <FileButton variant="primary" onClick={() => run(query)}>اسأل</FileButton>
            </div>
            <div className="lg-chips">
                {EXAMPLES.map((q) => <button key={q} type="button" className="lg-chip" onClick={() => { setQuery(q); run(q); }}>{q}</button>)}
            </div>
            {result && asked ? <Result res={result} query={asked} /> : <p className="lg-hint">لسه مفيش سؤال. ابدأ بواحد من الأمثلة اللي فوق، أو اكتب سؤالك.</p>}
        </Group>

        <Group label="الأرقام" heading="النتايج على أسئلة معروفة إجابتها">
            <Facts items={[
                { label: 'أسئلة اتقاست', value: `${EVAL.in_corpus} سؤال جوابهم مادة معروفة، و${EVAL.out_of_corpus} سؤال برّه النصوص` },
                { label: 'المادة الصح في المركز الأول', value: fmt(EVAL.recall_at_1) },
                { label: 'المادة الصح في أول ٣', value: fmt(EVAL.recall_at_3) },
                { label: 'المادة الصح في أول ٥', value: fmt(EVAL.recall_at_5) },
                { label: 'متوسط الترتيب (MRR)', value: EVAL.mrr.toFixed(2) },
                { label: 'دقة الإجابات اللي اتقال عليها «إجابة»', value: fmt(EVAL.confident_precision) },
            ]} />
            <Paragraph>
                من الأسئلة اللي برّه النصوص، الصفحة رفضت {fmt(EVAL.refuse_rate_out_of_corpus)} منها. الباقي بيظهر كـ«أقرب مادة» مع تحذير، مش كإجابة.
            </Paragraph>
            <Callout title="اقرا الرقم ده صح" tone="note">
                الأرقام دي على {EVAL.eval_questions} سؤال أنا كتبتهم من نص المواد نفسها، وأوزان البحث اتظبطت عليهم. مجموعة بالحجم ده بتديك اتجاه، مش ضمان. المادة الصح مش دايمًا في المركز الأول، وده سبب إن الصفحة بتوريك النص كامل والمصدر بدل ما تكتفي بجملة.
            </Callout>
        </Group>

        <Group label="الكوربس" heading="القوانين اللي في الصفحة">
            <Rows>
                {lawRows.map((r) => <Row key={r.n} number={r.n} name={r.name} detail={r.detail} value={r.value} valueKnown />)}
            </Rows>
            <Caption>التواريخ دي تاريخ العمل بالقانون. النصوص اتشيكت ٢٢ ديسمبر ٢٠٢٦.</Caption>
        </Group>

        <Group label="الحدود" heading="حاجات لازم تعرفها قبل ما تعتمد على إجابة">
            <Bullets items={[
                'قانون العمل هنا هو ١٤ لسنة ٢٠٢٥، اللي ألغى ١٢ لسنة ٢٠٠٣ من أول سبتمبر ٢٠٢٥. أي نص قديم بيقول غير كده بقى ملغي.',
                'مش في الكوربس: الأحوال الشخصية (جواز، طلاق، نفقة، ميراث)، الضرايب، الشركات، الشيكات، المرور، الجنسية، التأمينات. لو سألت فيهم الصفحة بترفض.',
                '٥٦ مادة من القانون المدني (من ٥٤ لـ ٨٠، ومن ٣٨٩ لـ ٤١٧) ناقصة من النسخة اللي اتبنى عليها الكوربس.',
                'النص هنا منسوخ من نسخة منشورة على الإنترنت ومتشيك عليه ضد الجريدة الرسمية في عيّنات. لو الحكم بيتوقف على رقم أو مبلغ، راجع الجريدة الرسمية أو محامي.',
                'التعديلات اللي حصلت بعد ٢٢ ديسمبر ٢٠٢٦ مش في الصفحة.',
                'الصفحة دي مش بديل عن محامي، ومش بتدي رأي قانوني في حالة معينة.',
            ]} />
        </Group>

        <Closing>
            الإجابة دايمًا نص مادة حقيقية مع رقمها ومصدرها. الصفحة مش بتعيد صياغة القانون بكلماتها، عشان كده مش ممكن تختلق مادة. الأرقام والحدود اللي فوق جزء من التسليم، مش حاشية.
        </Closing>
    </FileCard>;
}
