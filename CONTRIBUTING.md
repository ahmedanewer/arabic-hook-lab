# المساهمة / Contributing

البنك بيقوى بعدد الهوكات الحقيقية اللي جواه، وأي حد بيستخدم الأداة بيقدر يضيف.

## إضافة هوكات للبنك

```bash
hooklab batch urls.txt          # حلّل الفيديوهات اللي عندك
hooklab contribute              # يكتب hooks-patch.json فيه الجديد بس
```

بعدها:

1. اعمل fork للريبو.
2. اعمل branch جديد: `git checkout -b hooks-my-batch`.
3. حط الملف في `contributions/hooks-patch.json` واعمل commit.
4. افتح Pull Request بعنوان `hooks: add N hooks` واكتب في الوصف عدد الهوكات ولغاتها.

`hooklab contribute --pr` بيحاول يعمل الـ fork لو `gh` متسطّب عندك.

### قواعد المدخلات

- الهوك لازم يكون **نص كلام حقيقي** اتقال في الفيديو، مش صياغة من عندك.
- سيب `source.url` زي ما هو؛ من غيره المدخل مش مقبول.
- مفيش أسماء أشخاص أو أرقام تليفونات أو بيانات خاصة في `notes`.
- المدخل اللي نصه مكرر بيتم رفضه تلقائيًا (الـ fingerprint واحد).
- تقدر تضيف `tags` زي `["perfume", "egypt"]` — دي بتخلي التصدير أدق.

## تحسين التصنيف

كل العلامات اللغوية في `data/hook_patterns.json`:

- `hooks.<type>.patterns` — العبارة (مكتوبة بعد التطبيع: من غير همزات ولا تشكيل) والوزن.
- `dialects.<dialect>.patterns` — نفس الفكرة للهجات.

قواعد سريعة:

- العبارة اللي بتفرّق لهجة عن التانية وزنها ٣، واللي مشتركة بين لهجتين وزنها ١.
- جملة من كلمتين أقوى من كلمة واحدة؛ اديها وزن أعلى.
- ضيف العبارة **بعد التطبيع** (`أ` → `ا`، `ة` → `ه`، `ى` → `ي`).
- شغّل الاختبارات: `python -m unittest discover -s tests` — ولو ضفت علامة جديدة ضيف معاها حالة اختبار.

## الكود

- بايثون ٣.٩+، من غير تبعيات تقيلة في التصنيف نفسه (`yt-dlp` و`faster-whisper` بيتحملوا وقت الحاجة بس).
- أي تغيير في السلوك لازم ييجي معاه اختبار.
- الـ PRs اللي بتعدّل التصنيف من غير أمثلة قبل/بعد مش هتتقبل.

## English (short version)

Analyze videos with `hooklab`, then `hooklab contribute` to produce a patch of the hooks you added, drop it under `contributions/` and open a pull request. Hook text must be what was actually said; keep the source URL; no personal data. Pattern changes live in `data/hook_patterns.json` and need a test.
