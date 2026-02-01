# calculations.py
from api import get_temperature

def calculate_calorie_goal(weight, height, age, gender, activity_min):
    # Mifflin-St Jeor (точная формула с учётом пола)
    if gender == 'М':
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161
    
    # Коэффициент активности (более гибкий)
    if activity_min < 10:
        mult = 1.2      # сидячий образ жизни
    elif activity_min < 30:
        mult = 1.375    # лёгкие тренировки 1-3 дня/неделю
    elif activity_min < 60:
        mult = 1.55     # умеренные тренировки 3-5 дней/неделю
    elif activity_min < 90:
        mult = 1.725    # тяжёлые тренировки 6-7 дней/неделю
    else:
        mult = 1.9      # очень тяжёлые тренировки + физработа

    return round(bmr * mult)

def calculate_water_goal(weight, activity_min, city):
    base = weight * 30  # мл
    # Активность: 0.5 л за каждые 30 мин
    activity_add = (activity_min // 30) * 500
    # Погода: +750 мл если >25°C
    temp = get_temperature(city)
    weather_add = 750 if temp and temp > 25 else 0
    return round(base + activity_add + weather_add)

def estimate_calories_burned(workout_type, minutes, weight):
    # MET-значения (научный подход)
    MET_VALUES = {
        'бег': 8.0,
        'ходьба': 3.5,
        'велосипед': 7.0,
        'плавание': 6.0,
        'йога': 3.0,
        'тренажёрный зал': 6.0,
        'футбол': 7.0,
        'баскетбол': 6.5,
    }
    met = MET_VALUES.get(workout_type.lower(), 5.0)  # default: moderate activity
    return round(met * weight * minutes / 60)

def estimate_water_loss(minutes, intensity='moderate'):
    # Потеря воды: зависит от интенсивности
    rates = {'light': 5, 'moderate': 8.5, 'intense': 12}  # мл/мин
    rate = rates.get(intensity, 8.5)
    return round(minutes * rate)