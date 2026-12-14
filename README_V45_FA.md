# سبزیار نسخه ۴۵

این بسته شامل سورس Flutter، بک‌اند FastAPI، پنل مدیریت و گردش‌کارهای GitHub Actions است.

## قابلیت‌های جدید
1. مرکز اعلان‌ها در اپلیکیشن؛ دریافت اعلان‌های منتشرشده از `/announcements`.
2. ثبت اعلان توسط مدیر از طریق `POST /admin/announcements` با فیلدهای `title`, `body`, `published`.
3. حذف اعلان توسط مدیر از طریق `DELETE /admin/announcements/{announcement_id}`.
4. ادامه آزمون نیمه‌تمام از طریق `GET /attempts/{attempt_id}/resume`؛ پاسخ‌ها و زمان باقی‌مانده از سرور بازیابی می‌شوند.

## ساخت APK متصل
از GitHub Actions و گردش‌کار ساخت نسخه متصل استفاده کنید و آدرس HTTPS سرور را وارد کنید.

## محدودیت آزمون
در محیط فعلی Flutter SDK در دسترس نیست؛ بنابراین APK ساخته یا روی دستگاه واقعی آزمایش نشده است. پیش از انتشار، `flutter pub get`, `flutter analyze` و تست API با پایگاه داده آزمایشی اجرا شود.
