# SmartExtract — دليل الاستخدام بالعربية

**SmartExtract** أداة سطر أوامر لنظام Windows لفحص واستخراج أرشيفات RAR العادية ومتعددة الأجزاء، مع مراقبة مساحة القرص.

> الأداة تفك محتويات RAR فقط. لا تدعم ZIP أو 7z أو ISO حاليًا، ولا تجعل ملفات الألعاب المخصصة لـ Xbox أو منصات أخرى قابلة للتشغيل على Windows.

## المتطلبات

- Windows بنواة 64-bit.
- Python بنواة 64-bit، الإصدار 3.10 أو أحدث.
- مكتبة `UnRAR64.dll` الرسمية، بإصدار API 11.
- الأرشيفات المحمية بكلمة مرور غير مدعومة حاليًا.

المكتبة غير مرفقة بالمشروع. حمّلها من صفحة [RARLAB الرسمية](https://www.rarlab.com/rar_add.htm)، وراجع شروطها الخاصة.

## التشغيل

افتح PowerShell داخل مجلد المشروع.

استخراج أرشيف واحد:

```powershell
py .\smartextract.py "D:\Archives\backup.rar"
```

استخراج أرشيف متعدد الأجزاء:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar"
```

اختر الجزء الأول فقط؛ الأداة تبحث عن بقية الأجزاء تلقائيًا وتتحقق من تسلسلها.

تحديد مجلد الإخراج:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --output "E:\Extracted\Movie"
```

تحديد مكان المكتبة:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --dll "C:\Tools\UnRAR64.dll"
```

تغيير الحد الأدنى للمساحة الحرة إلى 12 GiB:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --reserve-gib 12
```

## وضع توفير المساحة — خطير

يمكن تفعيل حذف أجزاء RAR بعد استهلاكها:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --delete-consumed-parts
```

هذا الوضع:

- يعمل فقط مع أرشيف متعدد الأجزاء وغير Solid.
- يشترط أن يكون الأرشيف ومجلد الإخراج على القرص نفسه.
- يجري فحص سلامة قبل الاستخراج.
- يطلب كتابة العبارة `DELETE-CONSUMED-RAR-PARTS` حرفيًا.
- يحذف الأجزاء نهائيًا؛ وقد يصبح الأرشيف غير قابل للاستعادة عند انقطاع الكهرباء أو تعطل القرص أو فشل الاستخراج.

**لا تستخدمه مع ملفات مهمة ما لم تكن تملك نسخة احتياطية أخرى.** الوضع الافتراضي لا يحذف الأرشيف.

## الاختبارات

```powershell
py -m unittest discover -s tests -v
```

اختبارات الوحدات تتحقق من اكتشاف الأجزاء وحماية المسارات، ولا تختبر مكتبة UnRAR نفسها. مسار الاستخراج الفعلي يحتاج إلى Windows ومكتبة DLL الرسمية.