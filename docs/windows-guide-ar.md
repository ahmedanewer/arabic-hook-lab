# دليل التشغيل على ويندوز — من الصفر لحد التقرير

الدليل ده مكتوب لمستخدم ويندوز عادي، مش مبرمج. لو عمرك ما شغّلت أمر في الطرفية (Terminal)، اتبع الخطوات بالترتيب وهتوصل في حدود ١٥ دقيقة.

**إيه اللي هنعمله:**

1. نجهّز المتطلبات: Python و ffmpeg و Git.
2. ننزّل الأداة ونثبّتها.
3. نحلّل أول فيديو ونقرا التقرير.
4. نكبّر البنك بـ `batch`.
5. نستعلم في البنك: `search` و `stats` و `export` و `compare`.
6. نحلّ المشاكل الشائعة.

الأداة كلها محلية: مفيش API key، مفيش حساب، مفيش رفع للفيديو على أي سيرفر.

---

## ١. المتطلبات

| البرنامج | ليه محتاجينه | الحد الأدنى |
| --- | --- | --- |
| Python | الأداة مكتوبة بايثون | 3.9 أو أحدث |
| ffmpeg | تنزيل الصوت وتقطيع الفريمات | أي نسخة حديثة |
| Git | تنزيل الكود من GitHub | أي نسخة |

### أسرع طريقة (Windows 10/11 — PowerShell)

افتح **PowerShell** من قائمة ابدأ (اكتب `PowerShell` في البحث، وبعدين كليك يمين و**Run as administrator** لو ظهرت لك رسالة صلاحيات)، ونفّذ الأوامر دي واحد ورا التاني:

```powershell
winget install Python.Python.3.12
winget install Gyan.FFmpeg
winget install Git.Git
```

بعد التثبيت **اقفل PowerShell وافتحه من جديد** عشان ويندوز يقرا المسارات الجديدة.

اتأكد إن التلاتة شغالين:

```powershell
python --version
ffmpeg -version
git --version
```

لو `ffmpeg` طلّع `command not found`، شوف قسم [المشاكل الشائعة](#٧-المشاكل-الشائعة) في الآخر.

### الطريقة اليدوية (لو `winget` مش موجود)

- **Python:** من [python.org/downloads](https://www.python.org/downloads/) — ونزّل النسخة 3.12. **مهم جدًا:** في أول شاشة في المثبّت علّم على **Add python.exe to PATH** قبل ما تدوس Install.
- **ffmpeg:** من [gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/) نزّل `ffmpeg-release-essentials.zip`، فكّ الضغط في `C:\ffmpeg`، وبعدين ضيف `C:\ffmpeg\bin` في `Path` من: Settings ← System ← About ← Advanced system settings ← Environment Variables ← User variables ← Path ← Edit ← New.
- **Git:** من [git-scm.com/download/win](https://git-scm.com/download/win).

---

## ٢. تثبيت الأداة

افتح PowerShell في المكان اللي عايز تحتفظ فيه بالمشروع (مثلًا `cd C:\Users\<اسمك>\Projects`)، وبعدين:

```powershell
git clone https://github.com/ahmedanewer/arabic-hook-lab.git
cd arabic-hook-lab
```

**١) اعمل بيئة بايثون خاصة بالمشروع** (ده بيخلي كل حاجة معزولة عن باقي الجهاز):

```powershell
python -m venv .venv
```

**٢) فعّلها:**

```powershell
.venv\Scripts\activate
```

هتلاقي `(.venv)` ظهرت في أول السطر — ده معناه إنها شغالة. لو ظهرت رسالة حمرا عن `Execution Policy`، شوف [المشاكل الشائعة](#٧-المشاكل-الشائعة).

**٣) ثبّت الأداة:**

```powershell
pip install -e .
```

التثبيت بينزّل المكتبات اللي الأداة محتاجاها (منها `faster-whisper` و`yt-dlp`) وبعدها بتلاقي أمر `hooklab` جاهز:

```powershell
hooklab --version
# arabic-hook-lab 0.4.0
```

> **ملحوظة:** كل مرة تفتح فيها نافذة PowerShell جديدة، محتاج تدخل مجلد المشروع وتفعّل البيئة تاني:
> ```powershell
> cd C:\Users\<اسمك>\Projects\arabic-hook-lab
> .venv\Scripts\activate
> ```

---

## ٣. أول تحليل

### من لينك

```powershell
hooklab analyze "https://www.instagram.com/reel/XXXXXXXX/"
```

الأداة بتفهم روابط إنستجرام وتيك توك ويوتيوب (Shorts) وفيسبوك وإكس ولينكدإن وبينترست، وأي رابط مباشر لملف فيديو.

### من ملف على جهازك

```powershell
hooklab analyze "C:\Users\<اسمك>\Videos\reel.mp4"
```

### مع متابعة المراحل

```powershell
hooklab analyze reel.mp4 --progress
```

هتلاقي الخطوات بتظهر واحدة واحدة:

```
  · fetching video: reel.mp4
  · video ready: local reel · 7.3s · 720x1280
  · extracting audio (16 kHz mono)
  · transcribing with whisper-small (language: auto)
  · transcript ready: 11 words, language ar
  · hook window (0-3s): إزاي تخل الناس تكمل الفيديو
  · classified: question (0.41) · dialect egyptian (0.55)
  · pulling the first 3 seconds of frames
  · bank entry hk-5ddd683a2d ready
```

أول تشغيل بياخد وقت أطول، لأن الأداة بتنزّل موديل Whisper (`small`، حوالي ٤٨٠ ميجا) مرة واحدة بس، وبعد كده بيبقى محفوظ على الجهاز.

### خيارات مفيدة

| الخيار | بيعمل إيه |
| --- | --- |
| `--lang ar` | اجبر اللغة العربية (أسرع وأدق لو متأكد) |
| `--model base` | أسرع وأخف (دقة أقل) — `small` هو الافتراضي |
| `--model medium` | أدق في اللهجات الصعبة (أبطأ وأثقل) |
| `--prefer-subtitles` | يستخدم ترجمة المنصة لو موجودة قبل ما يحوّل الصوت |
| `--no-bank` | تحليل من غير ما تضيف النتيجة للبنك |
| `--out DIR` | مجلد المخرجات (افتراضي `out`) |

---

## ٤. التقرير — إيه اللي بيطلعلك

كل تحليل بيطلّع في مجلد `out/`:

```
out/
├── hk-5ddd683a2d.md          التقرير اللي بتقراه
├── hk-5ddd683a2d.json        نفس البيانات كاملة، للبرامج
└── frames/
    └── reel/
        ├── frame_01.jpg … frame_09.jpg   أول ٣ ثواني
        └── sheet.jpg                     صورتهم مجمّعة في صورة واحدة
```

افتح ملف `.md` بأي برنامج بيقرا Markdown (أو بـ VS Code)، وهتلاقي:

- **الهوك**: نص أول ٣ ثواني، نوعه (سؤال / رقم / مقارنة / خوف من الخسارة / اعتراض / قطع النمط / خبر)، ونسبة الثقة، و**الكلمات اللي خلت التصنيف يتاخد**.
- **اللهجة**: مصري / خليجي / شامي / عراقي / مغربي / فصحى / إنجليزي، مع العلامات اللي طلّعتها.
- **الإلقاء**: أول كلمة عند كام ثانية، سرعة الكلام، وفيه كلام في أول ثانية ولا لأ.
- **الصورة**: عدد الفريمات، عدد القطعات، الإضاءة، والحركة.
- **النص الكامل** للفيديو، مش أول ٣ ثواني بس.

الثقة مش زينة: هي محسوبة من مجموع أوزان الإشارات اللي اتطابقت. لو الثقة واطية، بص على «كلمات الدليل» — غالبًا الكلام اللي اتفرّغ مش واضح، أو الفيديو مبدوء بكلام عادي مش هوك.

> التصنيف مبني على ملف إشارات مفتوح في `data/hook_patterns.json`. لو لقيت كلمة مصرية بتتغابى عنها الأداة، ضيفها في الملف ده واشتغل على طول — مفيش موديل مقفول.

---

## ٥. تكبير البنك بـ batch

البنك ملف JSON واحد في `data/hook-bank.json`، وكل تحليل بيضيف فيه مدخل جديد. عشان تحلّل مجموعة روابط مرة واحدة:

**١) اعمل ملف `reels.txt`** — كل رابط أو مسار في سطر، وسطر بيبدأ بـ `#` بيتجاهله:

```text
# هوكات عربية
https://www.instagram.com/reel/AAAAAAA/
https://www.tiktok.com/@user/video/1234567890
# إنجليزي
https://www.youtube.com/shorts/BBBBBBB
```

**٢) شغّل:**

```powershell
hooklab batch reels.txt --progress
```

في الآخر بيقولك النتيجة:

```
done: 3 ok, 0 failed, bank now 7 hooks
```

لو رابط فشل، الباقي بيكمّل، والملخص بيوريك عدد اللي فشل. الفشل مش بيوقف الشغل.

**التكرار مش بيعدّي:** لكل هوك `id` ثابت مشتق من نص الهوك نفسه، فلو حللت نفس الفيديو مرتين بيتسجل مرة واحدة.

---

## ٦. الاستعلام في البنك

```powershell
hooklab stats
hooklab stats --recent 10
hooklab search "بتدفع كتير"
hooklab search "ازاي" --type question --dialect egyptian
hooklab export
hooklab export --format md --dialect gulf --limit 20
hooklab compare hk-5ddd hk-42cb
```

- **`stats`** — العدد الكلي، وتوزيع الأنواع واللهجات واللغات، وآخر الإضافات بالتاريخ.
- **`search`** — بيدوّر في نص الهوك وفي النص الكامل. البحث عربي-واعي: بيتجاهل التشكيل والتطويل، ويوحّد الهمزات (أ/إ/آ → ا) والياء (ى → ي) والتاء المربوطة (ة → ه)، ويحوّل الأرقام العربية (٣ → 3)، ويشيل السوابق المُلزقة (ومش = مش). كل نتيجة بتوريك النوع واللهجة والثقة والمصدر والكلمة اللي اتطابقت.
- **`export`** — بيكتب `out/hook-bank.csv` (يفتح في Excel أو Google Sheets) و`out/hook-bank.md` (جدول جاهز للنشر) بنفس الأعمدة.
- **`compare`** — بيحط هوكين جنب بعض: النوع، اللهجة، الثقة، الدليل، وعلامات اللهجة المشتركة. بيقبل أول حروف الـ id.

كل الأوامر دي بتقبل `--bank <ملف>` لو عايز تشتغل على بنك تاني غير الافتراضي.

---

## ٧. المشاكل الشائعة

**`ffmpeg is not installed or not on PATH`**
الأداة شايفة Python بس مش شايفة ffmpeg. اقفل PowerShell وافتحه تاني بعد التثبيت. لو المشكلة لسه موجودة، اتأكد إن `C:\ffmpeg\bin` مضاف في `Path`، واكتب `where.exe ffmpeg` — لازم يرجّع مسار.

**`... cannot be loaded because running scripts is disabled on this system`**
دي حماية PowerShell من تشغيل سكربتات. حلّها مرة واحدة لكل نافذة:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

وبعدها `.venv\Scripts\activate` هتشتغل عادي. (لو مش عايز تغيّرها خالص، استخدم `.venv\Scripts\activate.bat` من موجه الأوامر `cmd` بدل PowerShell.)

**`'hooklab' is not recognized`**
البيئة مش مفعّلة. اتأكد إنك في مجلد المشروع وإن `(.venv)` ظاهرة في أول السطر، وبعدين `pip install -e .` تاني.

**يوتيوب بيقول `Sign in to confirm you're not a bot`**
يوتيوب بيطلب تحقق من الأجهزة/الشبكات المشبوهة. الحل: خلّي الأداة تستخدم كوكيز المتصفح اللي إنت مسجّل بيه دخول:

```powershell
hooklab analyze "https://youtube.com/shorts/XXXX" --progress
```

ولو لسه، نزّل الكوكيز بـ `yt-dlp` واستخدمها كملف (شوف [yt-dlp FAQ](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp)). البديل الأسهل: نزّل الفيديو من أي أداة عندك وحلّل الملف المحلي.

**إنستجرام بيرفض التحميل**
الحساب خاص، أو إنستجرام بيقفل التحميل من غير تسجيل دخول. نزّل الريل من تطبيق الإنستجرام على جهازك (Save) وحلّل الملف.

**`this video has no audio track`**
الفيديو من غير صوت أصلًا، فمفيش كلام يتصنّف.

**`no speech detected in this video`**
فيه صوت بس مفيش كلام مفهوم في أول ٣ ثواني (موسيقى أو ضوضاء). جرّب `--model medium` أو `--lang ar` لو الكلام عربي بلهجة ثقيلة.

**أول تشغيل بطيء / بينزّل ٤٨٠ ميجا**
ده موديل Whisper، بيتنزّل مرة واحدة وبيتخزن في `C:\Users\<اسمك>\.cache\huggingface`. لو النت بطيء، استخدم `--model base` (أصغر بكتير) أو استنى التحميل يخلص مرة واحدة.

**فيديو طويل بياخد وقت**
الأداة بتاخد أول ٣ ثواني للتحليل، بس بتنزّل الفيديو كله الأول. للفيديوهات الطويلة، نزّل الجزء اللي إنت عايزه وحلّل الملف.

---

## ٨. اللي بعد كده

- **زوّد البنك**: كل ما تحلّل أكتر، البنك بيبقى مرجع أحسن لهوكات شغالة في لهجتك.
- **صدّر البنك** بـ `hooklab export` وحطه في Google Sheets لو بتشتغل مع فريق.
- **ارجّع الجديد للمشروع**: `hooklab contribute` بيجهّز ملف فيه الهوكات اللي ضفتها بس، وتفتح بيه PR في مجلد `contributions/`.
- **الملفات المهمة**: `data/hook_patterns.json` (إشارات التصنيف واللهجات) و`data/hook-bank.json` (البنك).

---

## مرجع سريع

```powershell
hooklab analyze <url|file> --progress     # تحليل واحد
hooklab batch reels.txt --progress        # قائمة كاملة
hooklab stats --recent 10                 # إحصاءات
hooklab search "نص" --dialect egyptian    # بحث
hooklab export                            # CSV + Markdown
hooklab compare <id1> <id2>               # مقارنة هوكين
hooklab labels                            # كل التصنيفات الممكنة
```

الترخيص MIT — الكود والبنك مفتوحين بالكامل.
