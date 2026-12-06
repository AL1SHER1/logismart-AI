import math
from datetime import date, datetime, time, timedelta

coords = {"алматы": (43.24, 76.95), "астана": (51.17, 71.43),
          "шымкент": (42.32, 69.59), "уральск": (51.23, 51.37),
          "орал": (51.23, 51.37), "актобе": (50.28, 57.21),
          "атырау": (47.10, 51.92), "актау": (43.65, 51.16),
          "караганда": (49.80, 73.10), "костанай": (53.21, 63.62),
          "павлодар": (52.29, 76.97), "семей": (50.41, 80.25),
          "усть-каменогорск": (49.95, 82.61), "тараз": (42.90, 71.37),
          "кызылорда": (44.85, 65.51), "петропавловск": (54.87, 69.15),
          "кокшетау": (53.28, 69.39), "туркестан": (43.30, 68.25),
          "талдыкорган": (45.02, 78.38), "жезказган": (47.80, 67.71)}

def assess(order, vehicles, now=None):
    now = now or datetime.now()
    score = 0
    notes = []
    if order['status'] == 'Доставлен':
        return 0, 'Завершен', None, ['Заказ доставлен.']
    points = [coords.get(str(order[k]).strip().lower()) for k in ('city_from','city_to')]
    km = None
    if all(p is not None for p in points):
        (a,x),(b,y) = [tuple(map(math.radians,p)) for p in points]
        h = math.sin((b-a)/2)**2 + math.cos(a)*math.cos(b)*math.sin((y-x)/2)**2
        km = 12742*math.asin(math.sqrt(min(1,max(0,h))))
    else:
        notes.append('Уточнить координаты городов; оценка неполная.')
    try:
        deadline = datetime.combine(date.fromisoformat(str(order['due_date'])), time.max)
        hours = (deadline-now).total_seconds()/3600
        if hours < 0:
            score += 70; notes.append('Срок истек: срочно связаться с клиентом.')
        elif km is not None and hours < km/60+4:
            score += 50; notes.append('Мало времени: проверить реальный маршрут и график.')
        elif hours < 24:
            score += 20; notes.append('До срока менее суток.')
    except (ValueError, TypeError):
        notes.append('Уточнить дату доставки; оценка неполная.')
    vehicle = next((v for v in vehicles if v['id']==order.get('vehicle_id')), None)
    if vehicle is None:
        score += 30; notes.append('Назначить свободный транспорт.')
        if not any(v['status']=='Свободен' and v['capacity_kg']>=order['weight_kg'] for v in vehicles):
            score += 20; notes.append('Нет подходящей свободной машины.')
    elif vehicle['capacity_kg'] < order['weight_kg']:
        score += 40; notes.append('Проверить грузоподъемность автомобиля.')
    if order['status']=='Задерживается':
        score += 40; notes.append('Уточнить причину задержки у водителя.')
    score = min(100,score)
    level = 'Высокий' if score>=60 else 'Средний' if score>=30 else 'Низкий'
    if any('неполная' in n for n in notes):
        level += ' (неполные данные)'
    return score, level, km, notes or ['Продолжать контроль доставки.']
