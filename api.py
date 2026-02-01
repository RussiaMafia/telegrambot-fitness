# api.py
import requests
from urllib.parse import quote
import time
import os
from dotenv import load_dotenv
import httpx

load_dotenv()
OPENWEATHER_KEY = os.getenv("OPENWEATHER_API_KEY")

def get_temperature(city: str) -> float | None:
    try:
        url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={OPENWEATHER_KEY}&units=metric"
        r = requests.get(url, timeout=5)
        if r.status_code == 200:
            return r.json()['main']['temp']
    except Exception as e:
        print(f"OpenWeather error: {e}")
    return None

def search_food(product: str) -> dict | None:
    encoded_product = quote(product, encoding='utf-8')
    url = f"https://world.openfoodfacts.org/cgi/search.pl?search_terms={encoded_product}&json=1&page_size=1"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    # Используем httpx с явным TLS и таймаутом
    for attempt in range(3):
        try:
            with httpx.Client(
                timeout=httpx.Timeout(15.0),  # ⬅️ 15 секунд
                verify=True,
                http2=False,  # OpenFoodFacts не требует HTTP/2
                follow_redirects=True
            ) as client:
                r = client.get(url, headers=headers)
                if r.status_code == 200:
                    data = r.json()
                    if data.get('products'):
                        p = data['products'][0]
                        name = p.get('product_name', '').strip() or product
                        kcal = p.get('nutriments', {}).get('energy-kcal_100g')
                        if not kcal:
                            kj = p.get('nutriments', {}).get('energy_100g')
                            kcal = round(kj / 4.184) if kj else 0
                        return {"name": name, "kcal_per_100g": int(kcal) if kcal else 0}
                else:
                    print(f"HTTP {r.status_code} for '{product}'")
        except Exception as e:
            print(f"Attempt {attempt+1} failed for '{product}': {e}")
        time.sleep(1)

    # === Fallback для локального теста ===
    fallbacks = {
        "банан": {"name": "Банан", "kcal_per_100g": 89},
        "яблоко": {"name": "Яблоко", "kcal_per_100g": 52},
        "огурец": {"name": "Огурец", "kcal_per_100g": 15},
        "помидор": {"name": "Помидор", "kcal_per_100g": 18},
        "капуста": {"name": "Капуста", "kcal_per_100g": 25},
    }
    return fallbacks.get(product.lower(), None)

def get_low_calorie_recommendations(limit: int = 3) -> list[dict]:
    """Получить список низкокалорийных продуктов из OpenFoodFacts"""
    try:
        # Фильтр: энергия < 100 ккал/100г, сортировка по популярности
        url = (
            "https://world.openfoodfacts.org/cgi/search.pl?"
            "json=1&"
            "page_size={limit}&"
            "sort_by=unique_scans_n&"
            "energy_100g=0,100&"
            "nutrition_grade=а,b&"
            "fields=product_name,energy-kcal_100g"
        ).format(limit=limit)
        
        r = requests.get(url, timeout=5)
        if r.status_code == 200:
            data = r.json()
            products = []
            for p in data.get('products', []):
                name = p.get('product_name', '').strip()
                kcal = p.get('nutriments', {}).get('energy-kcal_100g')
                if name and kcal and kcal > 0:
                    products.append({"name": name, "kcal_per_100g": int(kcal)})
                    if len(products) >= limit:
                        break
            return products
    except Exception as e:
        print(f"OpenFoodFacts recommendations error: {e}")
    return [
        {"name": "огурец", "kcal_per_100g": 15},
        {"name": "помидор", "kcal_per_100g": 18},
        {"name": "капуста", "kcal_per_100g": 25}
    ]  # fallback