# arabic-hook-lab · معمل الهوكات العربي

**أداة عربية أولًا (وبتشتغل بالإنجليزي) بتفكّك أول ٣ ثواني من أي ريل أو تيك توك أو شورت، وتقولك الهوك بتاعه إيه، واللهجة إيه، وتضيفه في بنك هوكات قابل لإعادة الاستخدام كـ prompt library.**

An Arabic-first (and English) analyzer for the first three seconds of short videos: it pulls the hook out of a Reel, TikTok or Short, classifies the hook type and the Arabic dialect, and appends the result to an open hook bank you can use as a prompt library.

المشروع **مجاني ومفتوح بالكامل** تحت ترخيص MIT: الكود والبنك، مفيش نسخة مدفوعة ولا جزء مقفول.

---

## المشكلة اللي بيحلها

كل واحد بيبدأ فيديو من الصفر: "أكتب إيه في أول ٣ ثواني؟". وأدوات الـ AI بتولّد كلام كتير، بس محدش بيقيس إيه اللي بيوقّف الناس فعلاً في اللهجة المصرية أو الخليجية أو الشامية.

الأداة دي بتاخد الفيديو نفسه، تسمع أول ٣ ثواني، تصنّف الهوك، تحدد اللهجة، وتخزّن النتيجة في بنك واحد. البنك بيكبر كل مرة حد يحلل ريل جديد، وبيتحوّل على طول لـ prompts جاهزة تستخدمها مع أي موديل.

## بيطلع إيه بالظبط

لكل فيديو:

- **نص أول ٣ ثواني** (بالكلمة والثانية، من تحويل الكلام لنص)
- **نوع الهوك**: سؤال / رقم / مقارنة / خوف من الخسارة / اعتراض / قطع النمط (أو "خبر" لو مفيش هوك واضح)
- **اللهجة**: مصري / خليجي / شامي / عراقي / مغربي / فصحى — وللإنجليزي: `english`
- **ثقة وسبب**: كل تصنيف بيجي معاه الكلمات اللي خلت التصنيف يتاخد، فتقدر تشوف الأداة غلطت فين
- **الإلقاء**: أول كلمة عند كام ثانية، سرعة الكلام، هل فيه كلام في أول ثانية
- **الصورة**: ٩ فريمات من أول ٣ ثواني + contact sheet، عدد القطعات، الإضاءة، الحركة
- **سجل JSON** كامل + **تقرير Markdown** + **مدخل في البنك**

## التثبيت

محتاج Python 3.9+ و`ffmpeg` على الجهاز.

```bash
git clone https://github.com/ahmedanewer/arabic-hook-lab.git
cd arabic-hook-lab
python -m venv .venv && source .venv/bin/activate   # ويندوز: .venv\Scripts\activate
pip install -e .
```

`ffmpeg`:
- ويندوز: `winget install Gyan.FFmpeg`
- ماك: `brew install ffmpeg`
- لينكس: `sudo apt install ffmpeg`

أول تشغيل بينزّل موديل Whisper (`small`، حوالي ٤٨٠ ميجا) مرة واحدة.

## أول تشغيل

```bash
hooklab analyze "https://www.instagram.com/reel/XXXXXXXX/"
```

أو على ملف موجود عندك:

```bash
hooklab analyze ./my_reel.mp4
```

الناتج في مجلد `out/`: تقرير `.md`، سجل `.json`، ومجلد `frames/` فيه أول ٣ ثواني.

### أوامر

| الأمر | بيعمل إيه |
| --- | --- |
| `hooklab analyze <url\|file>` | تحليل فيديو واحد وإضافته للبنك |
| `hooklab batch urls.txt` | تحليل قائمة فيديوهات |
| `hooklab bank stats` | إحصائيات البنك (نوع/لهجة/لغة) |
| `hooklab bank list` | عرض الموجود في البنك |
| `hooklab bank export` | تصدير البنك كـ prompt library |
| `hooklab contribute` | تجهيز الهوكات اللي ضفتها للرجوع للمشروع |
| `hooklab labels` | كل التصنيفات الممكنة |

خيارات مفيدة: `--lang ar|en|auto` (افتراضي auto)، `--model tiny|base|small|medium|large-v3`، `--prefer-subtitles` (يستخدم ترجمة المنصة لو موجودة قبل تحويل الصوت)، `--no-bank` (من غير إضافة للبنك).

## التصنيفات

### أنواع الهوك

| النوع | إشاراته | مثال |
| --- | --- | --- |
| `question` | أداة استفهام في أول كلمة | "ليه بتدفع ٥٠٠ درهم على عطر؟" |
| `number` | رقم أو نسبة أو عدّ | "٣ أخطاء بتخليك تخسر فلوسك" |
| `comparison` | مقارنة بين حاجتين | "شو الفرق بينه وبين اللي بـ ٢٠٠٠ ليرة؟" |
| `loss_framing` | خسارة أو ندم أو تحذير | "فاتك العرض، وهتندم" |
| `objection` | بيهدّ فكرة منتشرة | "الناس بتقول الغالي بيعيش أكتر، ده مش صح" |
| `pattern_interrupt` | أمر بوقف السكرول | "استنى، قبل ما تكمل" |
| `statement` | مفيش إشارة هوك واضحة | "مرحبا اسمي..." |

### اللهجات

`egyptian` · `gulf` · `levantine` · `iraqi` · `maghrebi` · `msa` — وللإنجليزي `english`، ولما الإشارات متعادلة `unclear`.

التصنيف مبني على علامات لغوية موزونة (lexicon) في `data/hook_patterns.json`، مع معالجة للسوابق العربية (`ومش` = `مش`). مفيش موديل أسود صندوق: كل قرار بيتحسب من كلمات موجودة في الملف، وكل نتيجة بتقولك الكلمات دي.

## البنك

`data/hook-bank.json` ملف JSON واحد، append-only:

- كل هوك ليه `id` ثابت مشتق من نص الهوك نفسه (`hk-xxxxxxxxxx`)، فلو حللت نفس الريل مرتين بيتسجل مرة واحدة.
- كل مدخل فيه: اللغة، المصدر (منصة/رابط/مدة)، الهوك ونصه وتصنيفه وثقته ودليله، اللهجة، الإلقاء، الصورة، النص الكامل.
- مفيش تعديل على مدخل قديم؛ الإضافة بس. و`merge` بتضم الأجزاء الجديدة.

تحويله لـ prompt library:

```bash
hooklab bank export > prompts.md
hooklab bank export --dialect egyptian --limit 20
```

## المساهمة

البنك بيكبر من الناس اللي بتستخدمه، ومش محتاج إذن:

1. حلّل فيديوهات: `hooklab batch urls.txt`
2. جهّز الجديد: `hooklab contribute` — بيكتب `hooks-patch.json` فيه الهوكات اللي ضفتها بس
3. افتح PR بالملف ده في `contributions/`

التفاصيل والقواعد في [CONTRIBUTING.md](CONTRIBUTING.md).

## حدود معروفة

- التصنيف قائم على علامات لغوية، مش موديل مدرّب. على جملة قصيرة أو كلام مخلوط (عربي + إنجليزي) الثقة بتنزل، والأداة بتقولك كده بدل ما تخمّن بثقة زايدة.
- محتاج مسار صوت؛ الفيديو اللي مفيش فيه كلام بيترفض برسالة واضحة.
- تحميل بعض المنصات ممكن يطلب تسجيل دخول أو cookies من الشبكة اللي إنت عليها (يوتيوب على سيرفرات الاستضافة مشهور بكده). الحل: `--prefer-subtitles` أو تنزّل الفيديو بنفسك وتحلله كملف محلي.
- اللهجة بتتصنّف من النص، فلو الفيديو موسيقى بس مفيش تصنيف.
- النص المولّد من الصوت ممكن يغلط في الأسماء والأرقام.

## الترخيص

MIT — استخدمه، عدّل فيه، ووزّعه. شوف [LICENSE](LICENSE).

---

## English

**What it does.** Give it a Reel / TikTok / Shorts URL (or a local file). It downloads the video, transcribes the speech, cuts the first three seconds, classifies the hook, detects the Arabic dialect (or labels English), pulls nine frames plus a contact sheet, writes a Markdown report and a JSON record, and appends everything to an open hook bank that doubles as a prompt library.

**Free and open.** MIT for the code and the bank. There is no paid tier and nothing held back.

**Install**

```bash
git clone https://github.com/ahmedanewer/arabic-hook-lab.git
cd arabic-hook-lab
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

You need `ffmpeg` on PATH. The first run downloads the Whisper `small` model (~480 MB).

**Use**

```bash
hooklab analyze "https://www.tiktok.com/@user/video/123"
hooklab analyze ./clip.mp4 --lang en
hooklab batch urls.txt --model base
hooklab bank stats
hooklab bank export --dialect gulf
hooklab contribute
```

**Output per video**

- hook text spoken in the first three seconds, with word timing
- hook type: `question`, `number`, `comparison`, `loss_framing`, `objection`, `pattern_interrupt`, or `statement`
- dialect: `egyptian`, `gulf`, `levantine`, `iraqi`, `maghrebi`, `msa`, `english`, `unclear`
- confidence plus the exact markers behind every call
- delivery: first word time, words per minute, whether speech starts in the first second
- visuals: nine frames, contact sheet, cuts, brightness, motion
- a Markdown report, a JSON record, and one bank entry with a stable id

**Why the bank matters.** Analysis tools hand you one video and forget it. This one keeps the hooks. Ids are derived from the hook text, so duplicates collapse; entries are append-only; `hooklab contribute` packages your additions as a patch you can send back with a pull request.

**Known limits.** Classification is lexicon-based and transparent rather than a trained model, so short or code-switched clips come back with lower confidence (and say so). Videos without speech are rejected with a clear message. Some platforms refuse downloads from some networks; use `--prefer-subtitles` or download the file yourself and analyze it locally.

**License.** MIT.
