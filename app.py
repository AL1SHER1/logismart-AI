import math
import plotly.graph_objects as go
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date, timedelta
from database import init_db, add_order, get_orders, update_order_status, delete_order
from database import get_vehicles, add_vehicle, manage_vehicle, assign_vehicle
import sqlite3
from risk_module import assess
from optimizer import optimize_route

st.set_page_config(page_title="LogiSmart AI", page_icon="🚚", layout="wide")

init_db()

st.markdown("""
<style>
    .block-container {padding-top: 1.7rem; padding-bottom: 2rem;}
    div[data-testid="stMetric"] {
        background: rgba(100, 130, 160, 0.09); border: 1px solid rgba(100, 130, 160, 0.25);
        padding: 15px; border-radius: 12px;
    }
    .hero {
        padding: 22px 24px; border-radius: 16px;
        background: linear-gradient(115deg, #102b46, #176b87);
        color: white; margin-bottom: 18px;
    }
    .hero h1 {color: white; margin: 0;}
    .hero p {color: #e3f2f8; margin: 6px 0 0 0;}
</style>
""", unsafe_allow_html=True)

st.sidebar.title("🚚 LogiSmart AI")
st.sidebar.caption("Интеллектуальная логистическая система")
page = st.sidebar.radio(
    "Навигация",
    ["Главная", "Заказы", "Транспорт", "ИИ-анализ", "Оптимизация маршрута", "Прогноз задержек", "Аналитика"]
)
st.sidebar.divider()
st.sidebar.caption("Учебный прототип • SQLite + Gemini API")

orders = get_orders()
df = pd.DataFrame(orders)

if page == "Главная":
    st.markdown('<div class="hero"><h1>LogiSmart AI</h1><p>Управление заказами, интеллектуальный анализ и оптимизация доставки</p></div>', unsafe_allow_html=True)
    total = len(df)
    delivered = int((df["status"] == "Доставлен").sum()) if total else 0
    in_progress = int((df["status"] == "В пути").sum()) if total else 0
    delayed = int((df["status"] == "Задерживается").sum()) if total else 0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Всего заказов", total)
    c2.metric("Доставлено", delivered)
    c3.metric("В пути", in_progress)
    c4.metric("Задерживается", delayed)

    vehicles = get_vehicles()
    st.subheader("Оперативные показатели")
    a, b, c = st.columns(3)
    a.metric("Доля доставленных", f"{delivered / total * 100:.1f}%" if total else "—")
    b.metric("Свободные автомобили", sum(v['status'] == 'Свободен' for v in vehicles))
    c.metric("Стоимость всех заказов", f"{df['cost_kzt'].sum():,.0f} ₸" if total else "0 ₸")
    if total:
        counts = df['status'].value_counts().rename_axis('Статус').reset_index(name='Количество')
        st.plotly_chart(px.bar(counts, x='Статус', y='Количество', color='Статус', title='Состояние заказов'), use_container_width=True)
    st.subheader("Последние заказы")
    if total:
        st.dataframe(df.sort_values("id", ascending=False).head(8), use_container_width=True, hide_index=True)
    else:
        st.info("Заказов пока нет. Откройте раздел «Заказы» и добавьте первый заказ.")
    st.subheader("Как работает система")
    st.write("1. Добавьте заказ.  2. Попросите ИИ проанализировать риски и дать рекомендации.  3. Рассчитайте порядок посещения городов.  4. Изучите статистику.")

elif page == "Заказы":
    st.title("📦 Управление заказами")
    with st.expander("➕ Добавить новый заказ", expanded=True):
        with st.form("new_order", clear_on_submit=True):
            a, b = st.columns(2)
            client = a.text_input("Клиент / компания")
            cargo = b.text_input("Тип груза", placeholder="Например: бытовая техника")
            c, d = st.columns(2)
            city_from = c.text_input("Город отправления", placeholder="Алматы")
            city_to = d.text_input("Город доставки", placeholder="Астана")
            e, f, g = st.columns(3)
            weight = e.number_input("Вес, кг", min_value=0.1, value=100.0, step=10.0)
            cost = f.number_input("Стоимость доставки, ₸", min_value=0.0, value=15000.0, step=1000.0)
            due_date = g.date_input("Желаемая дата доставки", value=date.today() + timedelta(days=3))
            submitted = st.form_submit_button("Сохранить заказ", type="primary")
            if submitted:
                if not all([client.strip(), cargo.strip(), city_from.strip(), city_to.strip()]):
                    st.error("Заполните все текстовые поля.")
                elif city_from.strip().lower() == city_to.strip().lower():
                    st.error("Город отправления и доставки должны отличаться.")
                else:
                    add_order(client.strip(), cargo.strip(), city_from.strip(), city_to.strip(),
                              float(weight), float(cost), due_date.isoformat())
                    st.success("Заказ сохранён в базе данных.")
                    st.rerun()

    st.subheader("Список заказов")
    orders = get_orders()
    df = pd.DataFrame(orders)
    if df.empty:
        st.info("Пока нет заказов.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.markdown("**Изменить статус или удалить заказ**")
        ids = df["id"].tolist()
        selected_id = st.selectbox("Номер заказа", ids, format_func=lambda x: f"Заказ №{x}")
        selected = df[df["id"] == selected_id].iloc[0]
        x, y, z = st.columns([2, 1, 1])
        new_status = x.selectbox("Статус", ["Новый", "В пути", "Доставлен", "Задерживается"],
                                 index=["Новый", "В пути", "Доставлен", "Задерживается"].index(selected["status"]))
        if y.button("Обновить статус"):
            update_order_status(selected_id, new_status)
            st.success("Статус обновлён.")
            st.rerun()
        if z.button("Удалить заказ"):
            delete_order(selected_id)
            st.warning("Заказ удалён.")
            st.rerun()

elif page == "Транспорт":
    st.title("🚚 Управление транспортом")
    vehicles = get_vehicles()
    a,b,c,d = st.columns(4)
    a.metric("Всего", len(vehicles))
    b.metric("Свободно", sum(v['status']=='Свободен' for v in vehicles))
    c.metric("Занято", sum(v['status']=='Занят' for v in vehicles))
    d.metric("На обслуживании", sum(v['status']=='На обслуживании' for v in vehicles))
    with st.form('new_vehicle', clear_on_submit=True):
        plate = st.text_input('Государственный номер')
        driver = st.text_input('Имя водителя')
        kind = st.selectbox('Тип транспорта', ['ГАЗель','Фургон','Грузовик','Фура','Другой'])
        capacity = st.number_input('Грузоподъемность, кг', min_value=1.0, value=1500.0)
        if st.form_submit_button('Добавить автомобиль'):
            if not plate.strip() or not driver.strip():
                st.error('Заполните номер и имя водителя.')
            else:
                try:
                    add_vehicle(plate,driver,kind,capacity)
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error('Автомобиль с таким номером уже существует.')
    if vehicles:
        st.dataframe(pd.DataFrame(vehicles).rename(columns={'plate':'Номер','driver':'Водитель','vehicle_type':'Тип','capacity_kg':'Грузоподъемность, кг','status':'Статус'}), hide_index=True, use_container_width=True)
        vid = st.selectbox('Автомобиль', [v['id'] for v in vehicles], format_func=lambda x: next(v['plate'] for v in vehicles if v['id']==x))
        action = st.selectbox('Действие', ['Свободен','На обслуживании','Удалить'])
        if st.button('Применить'):
            try:
                manage_vehicle(vid,action)
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    st.subheader('Автоматический подбор транспорта')
    pending = [o for o in get_orders() if o['vehicle_id'] is None and o['status']!='Доставлен']
    if pending:
        oid = st.selectbox('Заказ для назначения', [o['id'] for o in pending], format_func=lambda x: next(f"№{o['id']} — {o['client']} — {o['weight_kg']} кг" for o in pending if o['id']==x))
        if st.button('Подобрать и назначить автомобиль', type='primary'):
            try:
                plate = assign_vehicle(oid)
                st.session_state['fleet_message'] = f'Назначен автомобиль {plate}'
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    else:
        st.info('Нет заказов без транспорта.')
    if 'fleet_message' in st.session_state:
        st.success(st.session_state.pop('fleet_message'))

elif page == "ИИ-анализ":
    st.title("🧠 Интеллектуальный анализ заказа")
    orders = get_orders()
    df = pd.DataFrame(orders)
    if df.empty:
        st.info("Сначала добавьте заказ в разделе «Заказы».")
    else:
        selected_id = st.selectbox("Выберите заказ", df["id"].tolist(),
                                   format_func=lambda x: f"Заказ №{x} — {df[df.id == x].iloc[0]['client']}")
        order = df[df["id"] == selected_id].iloc[0].to_dict()
        st.write({k: order[k] for k in ["client", "cargo", "city_from", "city_to", "weight_kg", "cost_kzt", "due_date", "status"]})
        if st.button("Проанализировать с помощью ИИ", type="primary"):
            with st.spinner("ИИ анализирует заказ..."):
                try:
                    from ai_module import analyze_order
                    result = analyze_order(order)
                except Exception as exc:
                    result = f"ИИ-анализ недоступен: {exc}"
            st.markdown("### Результат анализа")
            st.markdown(result)

elif page == "Оптимизация маршрута":
    st.title("🗺️ Оптимизация маршрута")
    st.write("Демо-алгоритм упорядочивает города доставки по приближённому кратчайшему маршруту. Для точной навигации нужны координаты или картографический API.")
    orders = get_orders()
    df = pd.DataFrame(orders)
    if df.empty:
        st.info("Добавьте заказы, чтобы построить маршрут.")
    else:
        cities = sorted(set(df["city_to"].dropna().tolist()))
        start = st.selectbox("Город начала маршрута", sorted(set(df["city_from"].dropna().tolist() + cities)))
        if st.button("Рассчитать порядок доставки", type="primary"):
            route, note = optimize_route(start, cities)
            st.subheader("Предлагаемый порядок")
            st.write(" → ".join(route))
            st.info(note)
            st.caption("Это учебная демонстрация: расстояния между городами рассчитаны по встроенным примерным координатам, а неизвестные города не могут быть точно оценены.")

    st.subheader("Карта доставки")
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
    if not df.empty:
        order_id = st.selectbox("Заказ для карты", df["id"].tolist(), key="map_order")
        order = df[df["id"] == order_id].iloc[0]
        names = [str(order["city_from"]), str(order["city_to"])]
        points = [coords.get(n.strip().lower()) for n in names]
        if any(pt is None for pt in points):
            st.warning("Нет координат для: " + ", ".join(n for n, pt in zip(names, points) if pt is None))
        else:
            lat, lon = zip(*points)
            a, b = map(math.radians, lat)
            dlat = b - a
            dlon = math.radians(lon[1] - lon[0])
            h = math.sin(dlat/2)**2 + math.cos(a)*math.cos(b)*math.sin(dlon/2)**2
            km = 6371 * 2 * math.asin(math.sqrt(min(1, max(0, h))))
            speed = st.slider("Условная средняя скорость, км/ч", 40, 100, 70)
            c1, c2 = st.columns(2)
            c1.metric("Расстояние по прямой", f"{km:.0f} км")
            c2.metric("Условное время движения", f"{km/speed:.1f} ч")
            fig = go.Figure(go.Scattergeo(lat=lat, lon=lon, text=names,
                            mode="lines+markers+text", textposition="top center",
                            line=dict(width=3, color="#176b87"), marker=dict(size=10)))
            fig.update_geos(projection_type="mercator", showland=True,
                            showcountries=True, lataxis_range=[39, 57], lonaxis_range=[45, 90])
            fig.update_layout(height=480, margin=dict(l=0,r=0,t=0,b=0))
            st.plotly_chart(fig, use_container_width=True)
            st.caption("Учебная оценка по прямой, не автомобильный маршрут. Время не учитывает дороги, остановки и пробки.")

elif page == "Прогноз задержек":
    st.title("Прогноз задержек доставки")
    st.caption("Экспертная балльная оценка, не обученная ML-модель и не вероятность. Расстояние по прямой, условная скорость 60 км/ч и резерв 4 часа. Срок — конец выбранного дня. Текущее положение машины неизвестно.")
    vehicles = get_vehicles()
    results = []
    for order in orders:
        if order['status'] == 'Доставлен':
            continue
        score, level, km, notes = assess(order, vehicles)
        results.append({"Заказ": order['id'], "Маршрут": f"{order['city_from']} → {order['city_to']}", "Баллы": score, "Риск": level, "Км по прямой": round(km) if km is not None else None, "Рекомендации": "; ".join(notes)})
    if not results:
        st.info("Нет активных заказов.")
    else:
        risks = pd.DataFrame(results).sort_values("Баллы", ascending=False)
        st.metric("Высокий риск", int((risks['Баллы'] >= 60).sum()))
        st.dataframe(risks, hide_index=True, use_container_width=True)
        st.plotly_chart(px.bar(risks, x="Заказ", y="Баллы", color="Риск", range_y=[0,100]), use_container_width=True)
        st.download_button("Скачать отчет CSV", risks.to_csv(index=False).encode("utf-8-sig"), "risk_report.csv", "text/csv")

elif page == "Аналитика":
    st.title("📊 Аналитика и отчеты")
    vehicles = get_vehicles()
    st.subheader("Использование автопарка")
    busy = sum(v['status'] == 'Занят' for v in vehicles)
    a, b, c = st.columns(3)
    a.metric("Автомобили", len(vehicles))
    b.metric("Занято", busy)
    c.metric("Доля занятых", f"{100 * busy / len(vehicles):.1f}%" if vehicles else "—")
    if vehicles:
        fleet = pd.DataFrame(vehicles)
        counts = fleet['status'].value_counts().rename_axis('Статус').reset_index(name='Количество')
        st.plotly_chart(px.pie(counts, names='Статус', values='Количество', hole=.4), use_container_width=True)
        st.download_button("Скачать отчет по транспорту", fleet.to_csv(index=False).encode('utf-8-sig'), 'fleet_report.csv', 'text/csv')
    st.subheader("Отчет по заказам")
    if df.empty:
        st.info("Добавьте заказы, чтобы увидеть аналитику.")
    else:
        a, b = st.columns(2)
        statuses = a.multiselect("Статусы", sorted(df['status'].dropna().unique()), default=sorted(df['status'].dropna().unique()))
        cities = b.multiselect("Города доставки", sorted(df['city_to'].dropna().unique()), default=sorted(df['city_to'].dropna().unique()))
        filtered = df[df['status'].isin(statuses) & df['city_to'].isin(cities)].copy()
        if filtered.empty:
            st.info("Нет заказов по выбранным фильтрам.")
        else:
            a, b, c = st.columns(3)
            a.metric("Заказы", len(filtered))
            b.metric("Общий вес, кг", f"{filtered['weight_kg'].sum():,.1f}")
            c.metric("Стоимость, ₸", f"{filtered['cost_kzt'].sum():,.0f}")
            counts = filtered['status'].value_counts().rename_axis('Статус').reset_index(name='Количество')
            by_city = filtered.groupby('city_to', as_index=False).agg(Количество=('id','count'), Стоимость=('cost_kzt','sum'))
            a, b = st.columns(2)
            a.plotly_chart(px.pie(counts, names='Статус', values='Количество', hole=.35, title='Заказы по статусам'), use_container_width=True)
            b.plotly_chart(px.bar(by_city, x='city_to', y='Количество', title='Заказы по городам'), use_container_width=True)
            st.plotly_chart(px.bar(by_city, x='city_to', y='Стоимость', title='Стоимость заказов по городам, ₸'), use_container_width=True)
            st.caption("Стоимость заказов не является прибылью: расходы не учитываются.")
            st.dataframe(filtered, hide_index=True, use_container_width=True)
            st.download_button("Скачать отчет по выбранным заказам", filtered.to_csv(index=False).encode('utf-8-sig'), 'orders_report.csv', 'text/csv')
