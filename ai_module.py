import os
import json
from datetime import date

MODELS = ('gemini-3.8-flash', 'gemini-3.5-flash', 'gemini-2.5-flash-lite')

def local_analysis(order):
    notes = []
    try:
        days = (date.fromisoformat(str(order.get('due_date'))[:10]) - date.today()).days
        if days < 0:
            notes.append('Срок доставки истек. Уточните причину задержки.')
        elif days <= 1:
            notes.append('До срока доставки осталось не более суток. Проверьте маршрут и готовность транспорта.')
        else:
            notes.append(f'До срока доставки осталось {days} дн.')
    except (ValueError, TypeError):
        notes.append('Необходимо уточнить срок доставки.')
    if not order.get('vehicle_plate'):
        notes.append('Проверьте назначение подходящего автомобиля.')
    if order.get('status') == 'Задерживается':
        notes.append('Свяжитесь с водителем и уведомите клиента.')
    if order.get('status') == 'Доставлен':
        notes = ['Заказ доставлен. Проверьте закрывающие документы.']
    else:
        notes.append('Проверьте грузоподъемность, дорожные условия и возможность объединения совместимых доставок.')
    return '\n'.join('- ' + n for n in notes)

def analyze_order(order):
    errors = []
    key = os.getenv('GEMINI_API_KEY')
    if key:
        try:
            from google import genai
            client = genai.Client(api_key=key)
            fields = ('cargo', 'city_from', 'city_to', 'weight_kg', 'cost_kzt', 'due_date', 'status')
            payload = {k: order.get(k) for k in fields}
            prompt = ('Ты помощник логиста. Проанализируй заказ на русском языке: риски задержки, транспорт, маршрут, расходы и конкретные рекомендации. Не выдумывай расстояния, цены и дорожные условия. Укажи недостающие данные. Данные заказа: ' + json.dumps(payload, ensure_ascii=False, default=str))
            for model in MODELS:
                try:
                    response = client.models.generate_content(model=model, contents=prompt)
                    if response.text and response.text.strip():
                        return f'**Источник: Gemini ({model})**\n\n' + response.text
                    errors.append(model + ': пустой ответ')
                except Exception as exc:
                    errors.append(f'{model}: {getattr(exc, "code", type(exc).__name__)}')
                    if str(getattr(exc, 'code', '')) in ('401', '403'):
                        break
        except Exception as exc:
            errors.append(type(exc).__name__)
    else:
        errors.append('GEMINI_API_KEY не задан')
    return '**Локальный анализ (Gemini недоступен)**\n\nПричина: ' + '; '.join(errors) + '\n\n' + local_analysis(order)
