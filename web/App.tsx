import React, { useEffect, useMemo, useState } from 'react';
import { Bullets, Callout, Caption, Closing, Facts, FileCard, FileButton, Group, Header, Paragraph, Row, Rows, TextField, TextLink } from '@instinct/files';
import { LAWS, N } from './data/payload';
import { answer, citation, loadEngine, STATS, type Answer, type Doc } from './lib/retrieval';

const EXAMPLES = [
    'المادة 147 من القانون المدني',
    'الضمان على السلع المعمرة كام سنة؟',
    'صاحب الشغل رفدني من غير سبب، ليا تعويض؟',
    'نصيب البنت في الميراث',
    'عقوبة السرقة بالليل',
];

const NUM = (n: number) => n.toLocaleString('ar-EG');

function SourceLine({ doc }: { doc: Doc }) {
    return <p className="lg-src">
        <span>{doc.law.gaz || 'الجريدة الرسمية'}</span>
        <span className="lg-dot">·</span>
        <span>اتشيكت {doc.law.asOf}</span>
        {doc.law.url && <><span className="lg-dot">·</span><TextLink href={doc.law.url}>النص عند المصدر</TextLink></>}
    </p>;
}

function ArticleCard({ doc, alternates }: { doc: Doc; alternates: Doc[] }) {
    return <div className="lg-article">
        <p className="lg-cite">{citation(doc)}</p>
        <blockquote className="lg-quote">{doc.text}</blockquote>
        <SourceLine doc={doc} />
        {alternates.length > 0 && <div className="lg-alts">
            <p className="lg-alts-label">مواد تانية قريبة من السؤال</p>
            <ul>
                {alternates.map((a) => <li key={a.id}>
                    <span className="lg-alt-cite">{citation(a)}</span>
                    <span className="lg-alt-text">{a.text.slice(0, 120)}…</span>
                </li>)}
            </ul>
        </div>}
    </div>;
}

const INHERITANCE_NOTE = 'الصفحة دي بتوريك نص المادة بس، ومش بتحسب أنصبة ومش بتوزّع تركة. تحديد الأنصبة في حالة معينة بيتعمل عن طريق المحكمة أو دار الإفتاء، لأن المسألة بتتوقف على كل الورثة وعلى الوصية والديون.';

function Result({ res, query }: { res: Answer; query: string }) {
    const notice = res.notice === 'inheritance'
        ? <Callout title="الميراث: نص المادة، مش حساب" tone="warning">{INHERITANCE_NOTE}</Callout>
        : null;
    if (res.decision === 'refuse') {
        return <div className="lg-result lg-result-refuse">
            <p className="lg-badge">مش في النصوص اللي عندي</p>
            {notice}
            <Paragraph>
                {res.topic
                    ? `الموضوع ده (${res.topic}) مش موجود في القوانين اللي في الصفحة، فمش هخمّن.`
                    : 'مفيش مادة قريبة من السؤال ده بالدرجة اللي تخليني أجاوب من غير تخمين.'}
            </Paragraph>
            <p className="lg-hint">اللي موجود: {NUM(STATS.laws)} قانون، {NUM(STATS.docs)} مادة. جرّب كلمات قانونية، أو اكتب رقم المادة زي «المادة 147 من القانون المدني».</p>
        </div>;
    }
    const doc = res.doc!;
    const unsure = res.decision === 'tentative';
    return <div className={unsure ? 'lg-result lg-result-unsure' : 'lg-result'}>
        <p className="lg-badge">{unsure ? 'أقرب مادة لقيتها، راجعها بنفسك' : 'المادة اللي بتجاوب على سؤالك'}</p>
        {notice}
        {unsure && <p className="lg-hint">{res.reason === 'close call'
            ? 'فيه أكتر من مادة قريبة من صياغة السؤال. النص اللي تحت هو نص المادة زي ما هو.'
            : 'الصياغة مش مطابقة لنص المادة بالظبط. اقرا النص اللي تحت وشوف.'}</p>}
        <ArticleCard doc={doc} alternates={res.alternates} />
        <p className="lg-q">سؤالك: «{query}»</p>
    </div>;
}

function Coverage() {
    const rows = useMemo(() => LAWS.slice().sort((a, b) => a.slug.localeCompare(b.slug)), []);
    return <Group label="التغطية" heading="كل القوانين اللي في الصفحة">
        <Paragraph>
            {NUM(LAWS.length)} قانون، {NUM(N)} مادة، كلها من نصوص منشورة. الجدول بيقول لكل قانون عدد المواد وتاريخ التشييك.
        </Paragraph>
        <div className="lg-table-wrap">
            <table className="lg-table">
                <thead>
                    <tr><th>القانون</th><th>المواد</th><th>اتشيك في</th></tr>
                </thead>
                <tbody>
                    {rows.map((l) => <tr key={l.slug}>
                        <td>{l.full}</td>
                        <td className="lg-num">{NUM((l as unknown as { count?: number }).count ?? 0)}</td>
                        <td className="lg-num">{l.asOf}</td>
                    </tr>)}
                </tbody>
            </table>
        </div>
        <Caption>القوانين اللي اتلغت مش في الفهرس؛ السؤال عنها بيوجّه للقانون اللي حلّ محلها.</Caption>
    </Group>;
}

export function App() {
    const [query, setQuery] = useState('');
    const [asked, setAsked] = useState('');
    const [result, setResult] = useState<Answer | null>(null);
    const [ready, setReady] = useState(false);
    const [err, setErr] = useState('');

    useEffect(() => {
        let alive = true;
        loadEngine().then(() => { if (alive) setReady(true); }).catch((e) => { if (alive) setErr(String(e)); });
        return () => { alive = false; };
    }, []);

    const run = async (text: string) => {
        const q = text.trim();
        if (!q || !ready) return;
        const ix = await loadEngine();
        setAsked(q);
        setResult(answer(ix, q));
    };

    return <FileCard lang="ar" dir="rtl">
        <Header
            title="اسأل في القانون المصري"
            fact={`${NUM(STATS.laws)} قانون · ${NUM(STATS.docs)} مادة`}
            intro="اكتب سؤالك بالمصري أو بالفصحى، والصفحة ترجّع نص المادة ورقمها والقانون اللي فيه. لو مفيش نص بيجاوب، بتقولك كده بدل ما تخترع مادة."
        />

        <Group label="السؤال" heading="اسأل">
            <div className="lg-search" onKeyDown={(e) => { if (e.key === 'Enter') run(query); }}>
                <TextField label="سؤالك" value={query} onChange={setQuery} />
                <FileButton variant="primary" onClick={() => run(query)}>{ready ? 'اسأل' : 'بجهّز…'}</FileButton>
            </div>
            <div className="lg-chips">
                {EXAMPLES.map((q) => <button key={q} type="button" className="lg-chip" onClick={() => { setQuery(q); run(q); }}>{q}</button>)}
            </div>
            {err && <Callout title="الصفحة مش قادرة تجهّز النصوص" tone="danger">{err}</Callout>}
            {result && asked ? <Result res={result} query={asked} />
                : <p className="lg-hint">{ready ? 'لسه مفيش سؤال. جرّب واحد من الأمثلة اللي فوق.' : 'بجهّز النصوص…'}</p>}
        </Group>

        <Group label="الأرقام" heading="النتايج على أسئلة معروفة إجابتها">
            <Facts items={[
                { label: 'أسئلة اتقاست', value: '66 سؤال جوابهم مادة معروفة، و15 سؤال برّه النصوص' },
                { label: 'المادة الصح في المركز الأول', value: '41%' },
                { label: 'المادة الصح في أول ٣', value: '56%' },
                { label: 'المادة الصح في أول ٥', value: '65%' },
                { label: 'متوسط الترتيب (MRR)', value: '0.50' },
                { label: 'الرفض لأسئلة برّه النصوص', value: '87%' },
            ]} />
            <Callout title="الطبقة الدلالية" tone="note">
                البحث مش كلمات بس: كل مادة اتحولت لمتجه معنى (LSA على 160 بعد)، والبحث بيجمع درجة الكلمات مع درجة التقارب في المعنى. على نفس الأسئلة، ده رفع المادة الصح في المركز الأول من 36% لـ41%، والـMRR من 0.455 لـ0.499.
            </Callout>
            <Callout title="اقرا الرقم ده صح" tone="note">
                الأسئلة دي مكتوبة من نص المواد، والأوزان اتظبطت عليها، فاعتبرها مجموعة تطوير مش اختبار محايد. المادة الصح مش دايمًا في المركز الأول، وده سبب إن الصفحة بتوريك النص والمصدر بدل ما تكتفي بجملة.
            </Callout>
        </Group>

        <Coverage />

        <Group label="الحدود" heading="حاجات لازم تعرفها قبل ما تعتمد على إجابة">
            <Bullets items={[
                'الصفحة بترجّع نص مادة حقيقية بس، ومش بتعيد صياغة القانون بكلماتها، عشان كده مش ممكن تختلق مادة.',
                'الأنصبة والمبالغ وحساب الميراث مش من شغل الصفحة. راجع محامي أو المحكمة أو دار الإفتاء.',
                'القوانين اللي اتلغت مش في الفهرس. سؤال عن قانون ملغي بيوجّهك للقانون اللي حلّ محله.',
                'النص منسوخ من نسخة منشورة على الإنترنت، ومتشيك عليه ضد الجريدة الرسمية في عيّنات. لو الحكم بيتوقف على رقم أو مبلغ، راجع الجريدة الرسمية.',
                'التعديلات اللي حصلت بعد 23 ديسمبر 2026 مش في الصفحة.',
                'الصفحة مش بديل عن محامي، ومش بتدي رأي قانوني في حالة معينة.',
            ]} />
        </Group>

        <Closing>
            الإجابة دايمًا نص مادة حقيقية مع رقمها والقانون اللي فيه. الأرقام والحدود جزء من التسليم، مش حاشية.
        </Closing>
    </FileCard>;
}
