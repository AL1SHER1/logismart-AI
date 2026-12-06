1. Создайте проект на supabase.com. В SQL Editor выполните setup_supabase.sql.
2. В настройках API проекта скопируйте Project URL и publishable key (или anon key). Не используйте service_role / secret key.
3. В Streamlit Cloud откройте Settings > Secrets и добавьте:
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_KEY = "YOUR_PUBLISHABLE_OR_ANON_KEY"
GEMINI_API_KEY = "YOUR_EXISTING_KEY"
Для локального запуска эти же строки поместите в .streamlit/secrets.toml, не публикуйте файл.
4. Замените файлы в существующем GitHub репозитории, сохранив .streamlit/config.toml. Перезапустите приложение.
5. Зарегистрируйте свой аккаунт и подтвердите почту. В SQL Editor выполните отдельно:
insert into public.logi_admins(user_id) select id from auth.users where email='YOUR_EMAIL' on conflict do nothing;
Замените YOUR_EMAIL на свою подтвержденную почту. Войдите снова.
6. Проверьте два разных аккаунта: создайте заказ и автомобиль в первом; второй не должен их видеть. Администратор видит все в разделе «Все данные».
Старые SQLite данные автоматически не переносятся. Сохраните резервную копию. Администратор просматривает чужие данные, но не меняет их. Вход повторяется после потери сессии Streamlit. Восстановление пароля и квоты Gemini не реализованы. Перед публичным использованием проверьте настройки почты, лимиты и политики доступа.
