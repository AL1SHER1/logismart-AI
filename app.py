import math
import plotly.graph_objects as go
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date, timedelta
from database import add_order, get_orders, update_order_status, delete_order
from database import get_vehicles, add_vehicle, manage_vehicle, assign_vehicle
import sqlite3
from risk_module import assess
from optimizer import optimize_route

st.set_page_config(page_title="LogiSmart AI", page_icon="🚚", layout="wide")

from auth import require_login, logout
from database import is_admin


import plotly.io as pio
pio.templates.default = "plotly_dark"

pio.templates.default = "plotly_dark"
px.defaults.color_discrete_sequence = ["#46df79", "#76a991", "#e4b65c", "#879ba1"]

st.markdown("""
<style>
.stApp {background: #101719;}
.stApp::before {content:''; position:fixed; inset:-35px; pointer-events:none; background:linear-gradient(110deg,#101719aa,#10171955), repeating-linear-gradient(145deg,transparent 0 105px,#293638 110px 145px,#11191c 150px 205px), radial-gradient(ellipse at 85% 5%,#247342 0%,transparent 32%); filter:blur(17px); opacity:.65;}
[data-testid="stAppViewContainer"] {background:transparent;}
[data-testid="stHeader"] {background:transparent;}
[data-testid="stSidebar"] {background:#101719d9; border-right:1px solid #ffffff0b;}
.block-container {padding-top:2rem; padding-bottom:2rem; max-width:1600px;}
[data-testid="stMetric"], [data-testid="stVerticalBlockBorderWrapper"] {background:#192225e8; border:1px solid #ffffff0b; border-radius:13px; padding:15px; box-shadow:0 5px 18px #0002; backdrop-filter:blur(12px);}
[data-testid="stMetricValue"] {color:#f4f7f5;}
[data-testid="stMetric"] {transition:transform .2s,border-color .2s;}
[data-testid="stMetric"]:hover {transform:translateY(-2px);border-color:#46df7966;}
.stButton button,.stDownloadButton button,.stFormSubmitButton button {border-radius:8px;}
button[kind="primary"] {background:#39dc65;color:#08180d;border:0;font-weight:700;}
[data-testid="stSidebar"] [role="radiogroup"] label {padding:9px;border-radius:8px;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:#18572e;}
[data-testid="stSidebar"] [role="radiogroup"] label:hover {background:#214631;}
[data-testid="stDataFrame"] {border-radius:8px;overflow:hidden;}
@media(prefers-reduced-motion:reduce){*{transition:none!important;}}
</style>
""", unsafe_allow_html=True)

require_login()
admin = is_admin()

pages = ["Главная", "Заказы", "Транспорт", "Оптимизация маршрута", "ИИ-анализ", "Прогноз задержек", "Аналитика"]
labels = dict(zip(pages, ["⌂  Главная", "▣  Заказы", "▱  Автопарк", "♧  Маршруты", "✧  ИИ-анализ", "△  Прогноз задержек", "▥  Аналитика"]))
if admin:
    pages.append("Все данные")
    labels["Все данные"] = "Все данные пользователей"
st.sidebar.markdown("### :green[▰] LogiSmart AI")
st.sidebar.caption("Интеллектуальная логистика")
page = st.sidebar.radio("Навигация", pages, format_func=lambda p: labels[p], key="navigation", label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.caption(st.session_state["auth_session"]["user"]["email"])
st.sidebar.caption("Администратор" if admin else "Личный кабинет")
if st.sidebar.button("Выйти"):
    logout()

def navigate(target):
    st.session_state.navigation = target

def chart_style(fig, height=260):
    fig.update_layout(height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=12,r=12,t=12,b=12), font_color="#dce5df")
    fig.update_xaxes(gridcolor="rgba(255,255,255,0.04)")
    fig.update_yaxes(gridcolor="rgba(255,255,255,0.07)")
    return fig

orders = get_orders()
df = pd.DataFrame(orders)

if page == "Главная":
    from risk_module import coords
    st.title("Центр управления")
    st.caption("Обзор логистической системы")
    total = len(df)
    vehicles = get_vehicles()
    active = [o for o in orders if o['status'] != 'Доставлен']
    risks = [(o, assess(o, vehicles)) for o in active]
    high = sum(r[0] >= 60 for _, r in risks)
    delivered = sum(o['status'] == 'Доставлен' for o in orders)
    in_progress = sum(o['status'] == 'В пути' for o in orders)
    for col, (label, value) in zip(st.columns(4), [("Всего заказов", total), ("Доставлено", delivered), ("В пути", in_progress), ("Высокий риск задержки", high)]):
        col.metric(label, value)
    left, right = st.columns([1,1.15])
    with left:
        with st.container(border=True):
            st.markdown("**Динамика заказов**")
            days = pd.date_range(end=pd.Timestamp(date.today()), periods=7)
            counts = pd.Series(0, index=days)
            if total and 'created_at' in df:
                dates = pd.to_datetime(df['created_at'], errors='coerce').dt.normalize()
                counts = dates.value_counts().reindex(days, fill_value=0).sort_index()
            fig = go.Figure(go.Scatter(x=days, y=counts.values, mode='lines+markers', line=dict(color='#46df79',width=3), fill='tozeroy', fillcolor='rgba(70,223,121,.12)'))
            fig.update_yaxes(rangemode='tozero', dtick=1 if max(counts)<=10 else None)
            fig.update_xaxes(tickformat='%d.%m')
            st.plotly_chart(chart_style(fig), use_container_width=True, config={'displayModeBar':False})
            st.caption("Созданные заказы за последние 7 дней")
    with right:
        with st.container(border=True):
            st.markdown("**Маршруты по Казахстану**")
            fig = go.Figure()
            mapped = 0
            distance = 0
            for o, r in risks:
                names = [str(o[k]) for k in ('city_from','city_to')]
                pts = [coords.get(n.strip().lower()) for n in names]
                if any(pt is None for pt in pts): continue
                lat, lon = zip(*pts)
                mapped += 1
                distance += r[2] or 0
                fig.add_trace(go.Scattergeo(lat=lat,lon=lon,text=names,mode='lines+markers',line=dict(color='#46df79',width=2),marker=dict(size=7,color='#46df79'),showlegend=False))
            if not mapped:
                fig.add_trace(go.Scattergeo(lat=[51.17],lon=[71.43],text=['Астана'],mode='markers',marker=dict(size=5,color='#758980'),showlegend=False))
            fig.update_geos(projection_type='mercator',showland=True,landcolor='#202b2e',showcountries=True,countrycolor='#64756d',showcoastlines=True,coastlinecolor='#465751',bgcolor='rgba(0,0,0,0)',showocean=True,oceancolor='#142023',lataxis_range=[39,57],lonaxis_range=[45,90])
            st.plotly_chart(chart_style(fig),use_container_width=True,config={'displayModeBar':False})
            st.caption(f"На карте: {mapped} из {len(active)} активных заказов · {distance:,.0f} км по прямой")
    left, right = st.columns([1.15,1])
    with left:
        with st.container(border=True):
            st.markdown("**Последние заказы**")
            if total:
                recent = df.sort_values('id',ascending=False).head(5)
                view = pd.DataFrame({'№ заказа':recent.id.map(lambda x:f'#{x:04d}'),'Маршрут':recent.city_from+' → '+recent.city_to,'Статус':recent.status})
                st.dataframe(view,hide_index=True,use_container_width=True)
            else: st.info("Пока нет заказов.")
            st.button("Все заказы →",on_click=navigate,args=('Заказы',))
    with right:
        with st.container(border=True):
            st.markdown("### :green[✦] Gemini AI")
            st.write(f"Заказов с высоким риском задержки: **{high}**.")
            st.caption("Предварительная локальная оценка. Для рекомендаций Gemini выберите заказ в разделе ИИ-анализа.")
            st.button("▶ Запустить ИИ-анализ",type='primary',use_container_width=True,on_click=navigate,args=('ИИ-анализ',))
    with st.expander("Дополнительные показатели"):
        a,b,c = st.columns(3)
        a.metric("Доля доставленных", f"{delivered / total * 100:.1f}%" if total else "—")
        b.metric("Свободные автомобили",sum(v['status']=='Свободен' for v in vehicles))
        c.metric("Стоимость заказов",f"{df['cost_kzt'].sum():,.0f} ₸" if total else "0 ₸")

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
                            line=dict(width=3, color="#46df79"), marker=dict(size=10)))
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


elif page == "Все данные" and admin:
    st.title("Все данные пользователей")
    all_orders = get_orders(True)
    all_vehicles = get_vehicles(True)
    st.metric("Все заказы", len(all_orders))
    st.metric("Весь транспорт", len(all_vehicles))
    st.caption("Просмотр всех аккаунтов. Изменение данных доступно только в собственном кабинете.")
    st.subheader("Заказы")
    st.dataframe(pd.DataFrame(all_orders), hide_index=True)
    st.subheader("Транспорт")
    st.dataframe(pd.DataFrame(all_vehicles), hide_index=True)
