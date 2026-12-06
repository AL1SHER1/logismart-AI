from math import radians, sin, cos, sqrt, atan2

# Примерные координаты крупных городов Казахстана.
# Для незнакомых городов алгоритм использует порядок из списка без оценки расстояния.
CITY_COORDS = {
    "алматы": (43.2383, 76.9455),
    "астана": (51.1694, 71.4491),
    "нур-султан": (51.1694, 71.4491),
    "караганда": (49.8060, 73.0850),
    "шымкент": (42.3417, 69.5901),
    "атырау": (47.0945, 51.9238),
    "актау": (43.6532, 51.1975),
    "актобе": (50.2839, 57.1670),
    "костанай": (53.2144, 63.6246),
    "павлодар": (52.2873, 76.9674),
    "уральск": (51.2278, 51.3865),
    "орал": (51.2278, 51.3865),
    "кызылорда": (44.8488, 65.4823),
    "петропавловск": (54.8728, 69.1430),
    "семей": (50.4111, 80.2275),
    "усть-каменогорск": (49.9483, 82.6278),
}

def haversine(a, b):
    lat1, lon1 = map(radians, a)
    lat2, lon2 = map(radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371 * 2 * atan2(sqrt(h), sqrt(1 - h))

def optimize_route(start_city, destinations):
    destinations = list(dict.fromkeys(destinations))
    start_key = start_city.strip().lower()
    if start_key not in CITY_COORDS:
        return [start_city] + destinations, "Для начального города нет координат в демонстрационной базе. Порядок не оптимизировался."

    known = [c for c in destinations if c.strip().lower() in CITY_COORDS and c.strip().lower() != start_key]
    unknown = [c for c in destinations if c not in known and c.strip().lower() != start_key]
    current = start_city
    remaining = known[:]
    route = [start_city]
    while remaining:
        next_city = min(remaining, key=lambda c: haversine(
            CITY_COORDS[current.strip().lower()], CITY_COORDS[c.strip().lower()]
        ))
        route.append(next_city)
        remaining.remove(next_city)
        current = next_city
    route.extend(unknown)
    note = "Порядок рассчитан жадным алгоритмом ближайшего соседа по примерным координатам. Это приближённая оценка расстояния по прямой, не дорожный маршрут."
    if unknown:
        note += " Для городов без координат точный расчёт не выполнялся."
    return route, note
