# Nardbon Proxy & Config Publisher

ربات خودکار گیت‌هابی که هر ۳۰ دقیقه کانال‌های تلگرامی پروکسی و کانفیگ را بررسی کرده و موارد جدید را در `@freevpnforirano` منتشر می‌کند.

## راه‌اندازی
1. ربات خود را در `@freevpnforirano` به‌عنوان **Admin** (با دسترسی ارسال پیام) اضافه کنید.
2. در گیت‌هاب به مسیر `Settings → Secrets and variables → Actions → New repository secret` بروید و توکن ربات را با نام `TELEGRAM_BOT_TOKEN` ثبت کنید.
3. از تب **Actions** روی **Publish Proxies & Configs → Run workflow** کلیک کنید تا اولین اجرا تست شود.
