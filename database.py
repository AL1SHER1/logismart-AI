import sqlite3
from pathlib import Path
from datetime import date

DB_PATH = Path(__file__).parent / "data" / "orders.db"

def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='orders'"
        ).fetchone()

        required = {
            "id", "client", "cargo", "city_from", "city_to",
            "weight_kg", "cost_kzt", "due_date", "status"
        }

        if existing:
            columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(orders)").fetchall()
            }
            if not required.issubset(columns):
                # Сохраняем старую таблицу и переносим доступные данные.
                conn.execute("ALTER TABLE orders RENAME TO orders_legacy")
                conn.execute("""
                    CREATE TABLE orders (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        client TEXT NOT NULL,
                        cargo TEXT NOT NULL,
                        city_from TEXT NOT NULL,
                        city_to TEXT NOT NULL,
                        weight_kg REAL NOT NULL,
                        cost_kzt REAL NOT NULL,
                        due_date TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'Новый',
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                legacy_cols = {
                    row["name"] for row in conn.execute(
                        "PRAGMA table_info(orders_legacy)"
                    ).fetchall()
                }
                if {"client", "city_from", "city_to"}.issubset(legacy_cols):
                    client_expr = "client"
                    from_expr = "city_from"
                    to_expr = "city_to"
                    weight_expr = "weight" if "weight" in legacy_cols else "0"
                    status_expr = "status" if "status" in legacy_cols else "'Новый'"
                    id_expr = "id" if "id" in legacy_cols else "NULL"
                    conn.execute(f"""
                        INSERT INTO orders
                        (id, client, cargo, city_from, city_to, weight_kg,
                         cost_kzt, due_date, status)
                        SELECT {id_expr}, {client_expr}, 'Не указан',
                               {from_expr}, {to_expr}, {weight_expr},
                               0, '{date.today().isoformat()}', {status_expr}
                        FROM orders_legacy
                    """)
        else:
            conn.execute("""
                CREATE TABLE orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client TEXT NOT NULL,
                    cargo TEXT NOT NULL,
                    city_from TEXT NOT NULL,
                    city_to TEXT NOT NULL,
                    weight_kg REAL NOT NULL,
                    cost_kzt REAL NOT NULL,
                    due_date TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Новый',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

        conn.execute("""CREATE TABLE IF NOT EXISTS vehicles (
            id INTEGER PRIMARY KEY AUTOINCREMENT, plate TEXT NOT NULL UNIQUE,
            driver TEXT NOT NULL, vehicle_type TEXT NOT NULL,
            capacity_kg REAL NOT NULL CHECK(capacity_kg > 0),
            status TEXT NOT NULL DEFAULT 'Свободен')""")
        if 'vehicle_id' not in {r['name'] for r in conn.execute('PRAGMA table_info(orders)')}:
            conn.execute('ALTER TABLE orders ADD COLUMN vehicle_id INTEGER')

def add_order(client, cargo, city_from, city_to, weight_kg, cost_kzt, due_date):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO orders
            (client, cargo, city_from, city_to, weight_kg, cost_kzt, due_date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (client, cargo, city_from, city_to, weight_kg, cost_kzt, due_date))

def get_orders():
    with get_connection() as conn:
        rows = conn.execute("SELECT orders.*, vehicles.plate AS vehicle_plate, vehicles.driver AS vehicle_driver FROM orders LEFT JOIN vehicles ON orders.vehicle_id = vehicles.id ORDER BY orders.id DESC").fetchall()
        return [dict(row) for row in rows]

def release_vehicle(conn, order_id):
    conn.execute("UPDATE vehicles SET status='Свободен' WHERE id=(SELECT vehicle_id FROM orders WHERE id=?)", (order_id,))
    conn.execute('UPDATE orders SET vehicle_id=NULL WHERE id=?', (order_id,))

def update_order_status(order_id, status):
    with get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if status == 'Доставлен':
            release_vehicle(conn, order_id)
        conn.execute('UPDATE orders SET status=? WHERE id=?', (status, order_id))

def delete_order(order_id):
    with get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        release_vehicle(conn, order_id)
        conn.execute('DELETE FROM orders WHERE id=?', (order_id,))

def get_vehicles():
    with get_connection() as conn:
        return [dict(r) for r in conn.execute('SELECT * FROM vehicles ORDER BY id')]

def add_vehicle(plate, driver, vehicle_type, capacity):
    with get_connection() as conn:
        conn.execute('INSERT INTO vehicles(plate,driver,vehicle_type,capacity_kg) VALUES(?,?,?,?)', (plate.strip().upper(),driver.strip(),vehicle_type,capacity))

def manage_vehicle(vehicle_id, action):
    with get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if conn.execute('SELECT 1 FROM orders WHERE vehicle_id=?', (vehicle_id,)).fetchone():
            raise ValueError('Автомобиль назначен на заказ.')
        if action == 'Удалить':
            conn.execute('DELETE FROM vehicles WHERE id=?', (vehicle_id,))
        elif action in ('Свободен', 'На обслуживании'):
            conn.execute('UPDATE vehicles SET status=? WHERE id=?', (action,vehicle_id))

def assign_vehicle(order_id):
    with get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        order=conn.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone()
        if not order or order['vehicle_id'] is not None or order['status']=='Доставлен':
            raise ValueError('Заказ недоступен для назначения.')
        vehicle=conn.execute("SELECT * FROM vehicles WHERE status='Свободен' AND capacity_kg>=? ORDER BY capacity_kg,id LIMIT 1", (order['weight_kg'],)).fetchone()
        if not vehicle:
            raise ValueError('Нет подходящего свободного транспорта.')
        conn.execute('UPDATE orders SET vehicle_id=? WHERE id=?', (vehicle['id'],order_id))
        conn.execute("UPDATE vehicles SET status='Занят' WHERE id=?", (vehicle['id'],))
        return vehicle['plate']
