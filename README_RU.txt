LogiSmart AI — учебный прототип системы логистики

1. Откройте папку проекта в VS Code.
2. Активируйте виртуальное окружение:
   PowerShell: .venv\Scripts\Activate.ps1
   CMD: .venv\Scripts\activate.bat
3. Установите зависимости:
   python -m pip install -r requirements.txt
4. Запустите:
   python -m streamlit run app.py

Подключение Gemini:
PowerShell (только для текущего окна):
   $env:GEMINI_API_KEY="ВАШ_API_КЛЮЧ"
CMD:
   set GEMINI_API_KEY=ВАШ_API_КЛЮЧ

Затем запустите приложение в том же терминале.
Получить ключ: https://aistudio.google.com/apikey

Важно:
- Не публикуйте API-ключ и не вставляйте его в открытый код.
- ИИ даёт рекомендации, а не гарантированные прогнозы.
- Оптимизатор использует примерные координаты городов и расстояния по прямой,
  а не данные о пробках или реальных дорогах.
