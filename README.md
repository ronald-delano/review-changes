# Review Changes | مراجعة التغييرات

A small offline CLI for reviewing a Git change. It groups changed paths into code, tests, docs, and other. When code changes without a matching kind of update, or a test is removed, it asks what to check before merging. A question is not a finding, and a quiet report is not proof of test coverage.

<div dir="rtl" lang="ar">

أداة محلية لمراجعة تغييرات Git قبل الدمج. تصنّف الملفات إلى كود واختبارات وتوثيق وغيرها. إذا تغيّر الكود دون تحديث مناسب في الاختبارات أو التوثيق، أو حُذف اختبار، تعرض سؤالاً يراجعُه المطوّر. هذه الأسئلة ليست إثباتاً لوجود خطأ، وغيابها لا يثبت كفاية الاختبارات.

</div>

## Quick start | تشغيل سريع

Requires Python 3.8+; Git is needed only for a real repository or the Git integration test. No packages, accounts, or network. / تحتاج إلى Python 3.8 أو أحدث. تحتاج إلى Git فقط لفحص مستودع فعلي أو لتشغيل اختبار التكامل. لا إضافات ولا حسابات ولا اتصال.

```sh
# Runnable example / مثال جاهز للتشغيل
python3 -B review_changes.py --demo

# Tests / الاختبارات
python3 -B -m unittest -v test_review_changes.py
```

To review staged changes in your own project, run this from that project with the path to your downloaded script. Unstaged changes and untracked files are not included. / لمراجعة التغييرات المُجهّزة للالتزام، شغّل الأمر من مشروعك وعدّل مسار الأداة. لا يشمل الملفّات غير المتتبعة ولا التغييرات غير المجهّزة.

```sh
git diff --cached --no-ext-diff --no-textconv --name-status -z | python3 -B /path/to/review_changes.py
```

Pass `--format json` for structured output or `--strict` to return status 1 when there are questions for a reviewer. Exit 2 means invalid input or a read failure. Exit 0 means the report ran; it does not mean the change passed review. / استخدم `--format json` لإخراج مهيكل. مع `--strict` تعني الحالة 1 وجود أسئلة للمراجعة، وتعني 2 خطأ في الإدخال، ولا تعني 0 أن التغيير اجتاز المراجعة.

## Where the ideas came from | مصدر الأفكار

[Ahmed Nagdy's Guard Skills episode](https://www.youtube.com/watch?v=mYJGTqNp_Mk) describes separate code, test, and documentation checks after implementation. This project uses original code and turns those ideas into three separate prompts:

| Idea from the episode | What the CLI does | الفكرة وتنفيذها |
| --- | --- | --- |
| Review code separately from tests and docs. | Lists changed paths by category so each area can be reviewed on its own. It does not judge code quality. | يفصل مسارات الملفات حسب نوعها، دون أن يحكم على جودة الكود. |
| Check the tests independently of the code. | Asks what covers a code change when no test content change is visible, and asks what replaces a removed test. | يسأل عن اختبار يغطي التغيير، أو بديل يغطي السلوك نفسه عند حذف اختبار. |
| Review docs against the change. | Asks whether behavior or setup docs need an update when code changes and no docs content change is visible. | يسأل إن كان التغيير يمس طريقة الاستخدام أو الإعداد الموثّق. |

The report uses filename and status hints only. It does not read file contents, run tests from the reviewed project, call an AI provider, change files, send data, or act on GitHub. A pure rename does not count as new test or documentation evidence. / الأداة تعتمد على المسارات وحالة التغيير فقط. لا تقرأ محتوى المشروع ولا تشغّل اختباراته أو ترسل بيانات أو تغيّر ملفات أو تنفّذ إجراءات على GitHub. نقل الملف دون تغيير محتواه لا يُعد دليلاً على تحديث الاختبارات أو التوثيق.
