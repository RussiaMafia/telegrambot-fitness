# database.py
import sqlite3
from datetime import date, timedelta

def init_db():
    conn = sqlite3.connect('fitness.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        weight REAL,
        height REAL,
        age INTEGER,
        gender TEXT,
        activity_minutes INTEGER,
        city TEXT,
        calorie_goal REAL,
        water_goal REAL
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS daily_log (
        user_id INTEGER,
        date TEXT,
        water REAL DEFAULT 0,
        calories_in REAL DEFAULT 0,
        calories_out REAL DEFAULT 0,
        PRIMARY KEY (user_id, date)
    )''')
    conn.commit()
    conn.close()

def save_user(user_id, weight, height, age, gender, activity, city, c_goal, w_goal):
    conn = sqlite3.connect('fitness.db')
    c = conn.cursor()
    c.execute('''INSERT OR REPLACE INTO users VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
              (user_id, weight, height, age, gender, activity, city, c_goal, w_goal))
    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect('fitness.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row

def ensure_log(user_id):
    today = date.today().isoformat()
    conn = sqlite3.connect('fitness.db')
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO daily_log (user_id, date) VALUES (?, ?)", (user_id, today))
    conn.commit()
    conn.close()

def update_water(user_id, amount):
    ensure_log(user_id)
    conn = sqlite3.connect('fitness.db')
    c = conn.cursor()
    c.execute("UPDATE daily_log SET water = water + ? WHERE user_id = ? AND date = ?", 
              (amount, user_id, date.today().isoformat()))
    conn.commit()
    conn.close()

def update_calories_in(user_id, kcal):
    ensure_log(user_id)
    conn = sqlite3.connect('fitness.db')
    c = conn.cursor()
    c.execute("UPDATE daily_log SET calories_in = calories_in + ? WHERE user_id = ? AND date = ?", 
              (kcal, user_id, date.today().isoformat()))
    conn.commit()
    conn.close()

def update_calories_out(user_id, kcal):
    ensure_log(user_id)
    conn = sqlite3.connect('fitness.db')
    c = conn.cursor()
    c.execute("UPDATE daily_log SET calories_out = calories_out + ? WHERE user_id = ? AND date = ?", 
              (kcal, user_id, date.today().isoformat()))
    conn.commit()
    conn.close()

def get_log(user_id):
    today = date.today().isoformat()
    conn = sqlite3.connect('fitness.db')
    c = conn.cursor()
    c.execute("SELECT * FROM daily_log WHERE user_id = ? AND date = ?", (user_id, today))
    row = c.fetchone()
    conn.close()
    return row if row else (user_id, today, 0.0, 0.0, 0.0)

def get_weekly_data(user_id):
    """Возвращает данные за последние 7 дней: [(date, water, cal_in, cal_out), ...]"""
    conn = sqlite3.connect('fitness.db')
    c = conn.cursor()
    dates = []
    for i in range(6, -1, -1):
        d = (date.today() - timedelta(days=i)).isoformat()
        c.execute("SELECT water, calories_in, calories_out FROM daily_log WHERE user_id = ? AND date = ?", (user_id, d))
        row = c.fetchone()
        if row:
            water, cal_in, cal_out = row
        else:
            water, cal_in, cal_out = 0, 0, 0
        dates.append((d[5:], water, cal_in, cal_out))  # MM-DD
    conn.close()
    return dates