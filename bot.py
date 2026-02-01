import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, Router
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, BufferedInputFile
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv
from plots import generate_plot

from database import init_db, save_user, get_user, update_water, update_calories_in, update_calories_out, get_log
from calculations import calculate_calorie_goal, calculate_water_goal
from api import search_food

# === ИНИЦИАЛИЗАЦИЯ ===
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("❌ BOT_TOKEN не задан в .env!")

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
router = Router()

# === СОСТОЯНИЯ ===
class ProfileStates(StatesGroup):
    weight = State()
    height = State()
    age = State()
    gender = State()
    activity = State()
    city = State()

class FoodStates(StatesGroup):
    grams = State()

# === КОМАНДЫ ===
@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Привет! 👋 Я помогу отслеживать воду, калории и активность.\n"
        "Используй /set_profile для настройки.\n"
        "Или введите /help чтобы узнать все команды."
    )

@router.message(Command("set_profile"))
async def cmd_set_profile(message: Message, state: FSMContext):
    await state.set_state(ProfileStates.weight)
    await message.answer("Введите ваш вес (в кг):")

@router.message(ProfileStates.weight)
async def process_weight(message: Message, state: FSMContext):
    try:
        weight = float(message.text)
        if weight <= 0: raise ValueError
        await state.update_data(weight=weight)
        await state.set_state(ProfileStates.height)
        await message.answer("Рост (см):")
    except:
        await message.answer("Неверный вес. Попробуйте снова:")

@router.message(ProfileStates.height)
async def process_height(message: Message, state: FSMContext):
    try:
        height = float(message.text)
        if height <= 0: raise ValueError
        await state.update_data(height=height)
        await state.set_state(ProfileStates.age)
        await message.answer("Возраст:")
    except:
        await message.answer("Неверный рост. Попробуйте снова:")

@router.message(ProfileStates.age)
async def process_age(message: Message, state: FSMContext):
    try:
        age = int(message.text)
        if age < 10 or age > 120: raise ValueError
        await state.update_data(age=age)
        await state.set_state(ProfileStates.gender)
        await message.answer("Пол (М/Ж):")
    except:
        await message.answer("Неверный возраст. Попробуйте снова:")

@router.message(ProfileStates.gender)
async def process_gender(message: Message, state: FSMContext):
    g = message.text.strip().upper()
    if g not in ['М', 'Ж']:
        await message.answer("Введите М или Ж:")
        return
    await state.update_data(gender=g)
    await state.set_state(ProfileStates.activity)
    await message.answer("Минут активности в день:")

@router.message(ProfileStates.activity)
async def process_activity(message: Message, state: FSMContext):
    try:
        activity = int(message.text)
        if activity < 0: raise ValueError
        await state.update_data(activity=activity)
        await state.set_state(ProfileStates.city)
        await message.answer("Город:")
    except:
        await message.answer("Неверное число. Попробуйте снова:")

@router.message(ProfileStates.city)
async def process_city(message: Message, state: FSMContext):
    city = message.text.strip()
    data = await state.get_data()
    w, h, a, g, act = data['weight'], data['height'], data['age'], data['gender'], data['activity']
    
    c_goal = calculate_calorie_goal(w, h, a, g, act)
    w_goal = calculate_water_goal(w, act, city)
    
    save_user(message.from_user.id, w, h, a, g, act, city, c_goal, w_goal)
    await state.clear()
    await message.answer(
        f"✅ Профиль сохранён!\n"
        f"💧 Норма воды: {w_goal} мл\n"
        f"🔥 Норма калорий: {c_goal} ккал\n\n"
        f"Команды:\n"
        f"/log_water <мл>\n"
        f"/log_food <продукт>\n"
        f"/log_workout <тип> <мин>\n"
        f"/check_progress"
    )

class WaterStates(StatesGroup):
    enter_amount = State()

@router.message(Command("log_water"))
async def cmd_log_water_start(message: Message, state: FSMContext):
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="200"), KeyboardButton(text="300")],
            [KeyboardButton(text="500"), KeyboardButton(text="1000")],
            [KeyboardButton(text="Отмена")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    await message.answer("💧 Сколько миллилитров воды вы выпили?\n(Можно выбрать или ввести число)", reply_markup=kb)
    await state.set_state(WaterStates.enter_amount)

@router.message(WaterStates.enter_amount)
async def process_water_amount(message: Message, state: FSMContext):
    if message.text == "Отмена":
        await state.clear()
        await message.answer("Отменено.", reply_markup=ReplyKeyboardRemove())
        return

    try:
        amount = float(message.text)
        if amount <= 0 or amount > 5000:
            raise ValueError
        user = get_user(message.from_user.id)
        if not user:
            await message.answer("Сначала настройте профиль: /set_profile")
            return
        update_water(message.from_user.id, amount)
        log = get_log(message.from_user.id)
        water_goal = user[8]
        consumed = log[2]
        remaining = max(0, water_goal - consumed)
        await state.clear()
        await message.answer(
            f"✅ Записано: {amount} мл\nОсталось: {remaining} мл",
            reply_markup=ReplyKeyboardRemove()
        )
    except:
        await message.answer("Введите число (например: 300)")

class FoodStates(StatesGroup):
    choose_product = State()
    enter_grams = State()

# Список популярных продуктов (можно расширить)
POPULAR_FOODS = [
    "Банан", "Яблоко", "Огурец", "Помидор",
    "Куриная грудка", "Рис", "Молоко", "Хлеб"
]

@router.message(Command("log_food"))
async def cmd_log_food_start(message: Message, state: FSMContext):
    # Кнопки популярных продуктов
    buttons = [[KeyboardButton(text=food) for food in POPULAR_FOODS[i:i+2]] for i in range(0, len(POPULAR_FOODS), 2)]
    buttons.append([KeyboardButton(text="Отмена")])
    kb = ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True, one_time_keyboard=True)
    
    await message.answer(
        "Введите название продукта (например: банан, курица, йогурт)\n"
        "Или выберите из списка:",
        reply_markup=kb
    )
    await state.set_state(FoodStates.choose_product)

@router.message(FoodStates.choose_product)
async def process_choose_product(message: Message, state: FSMContext):
    if message.text == "Отмена":
        await state.clear()
        await message.answer("Отменено.", reply_markup=ReplyKeyboardRemove())
        return

    product_name = message.text.strip()
    food = search_food(product_name)
    
    if not food or food['kcal_per_100g'] <= 0:
        await message.answer(
            f"Не найден продукт: {product_name}.\n"
            "Попробуйте другое название или выберите из списка.",
            reply_markup=ReplyKeyboardRemove()
        )
        await state.clear()
        return

    await state.update_data(food=food)
    await state.set_state(FoodStates.enter_grams)
    await message.answer(
        f"🍌 {food['name']} — {food['kcal_per_100g']} ккал/100г.\nСколько грамм?",
        reply_markup=ReplyKeyboardRemove()
    )

@router.message(FoodStates.enter_grams)
async def process_enter_grams(message: Message, state: FSMContext):
    try:
        grams_str = message.text.strip()
        if not grams_str.replace('.', '', 1).replace('-', '', 1).isdigit():
            raise ValueError("Не число")
        grams = float(grams_str)
        if grams <= 0 or grams > 5000:
            raise ValueError("Слишком мало/много")

        data = await state.get_data()
        food = data.get('food')
        if not food:
            await message.answer("❌ Ошибка: продукт утерян. Начните заново: /log_food")
            await state.clear()
            return

        kcal = round(food['kcal_per_100g'] * grams / 100, 1)
        update_calories_in(message.from_user.id, kcal)

        user = get_user(message.from_user.id)
        if user and kcal > user[7] * 0.3:
            low_cal_list = [
                "огурец (15 ккал/100г)",
                "помидор (18 ккал/100г)",
                "капуста (25 ккал/100г)",
                "яблоко (52 ккал/100г)"
            ]
            import random
            rec = random.choice(low_cal_list)
            await message.answer(f"💡 Вы много съели! Попробуйте: {rec}")

        await state.clear()
        await message.answer(
            f"✅ Записано: {food['name']} ({grams} г) = {kcal} ккал",
            reply_markup=ReplyKeyboardRemove()
        )

    except ValueError:
        await message.answer("Введите число (например: 150 или 200.5)")
    except Exception as e:
        print(f"Ошибка в enter_grams: {e}")
        await message.answer("Произошла ошибка. Попробуйте ещё раз.")

class WorkoutStates(StatesGroup):
    choose_type = State()
    enter_minutes = State()

WORKOUT_TYPES = ["Бег", "Ходьба", "Велосипед", "Плавание", "Йога", "Тренажёрный зал"]

@router.message(Command("log_workout"))
async def cmd_log_workout_start(message: Message, state: FSMContext):
    buttons = [[KeyboardButton(text=t) for t in WORKOUT_TYPES[i:i+2]] for i in range(0, len(WORKOUT_TYPES), 2)]
    buttons.append([KeyboardButton(text="Отмена")])
    kb = ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True, one_time_keyboard=True)
    await message.answer("Выберите тип тренировки или введите свой:", reply_markup=kb)
    await state.set_state(WorkoutStates.choose_type)

@router.message(WorkoutStates.choose_type)
async def process_workout_type(message: Message, state: FSMContext):
    if message.text == "Отмена":
        await state.clear()
        await message.answer("Отменено.", reply_markup=ReplyKeyboardRemove())
        return
    workout_type = message.text.strip()
    await state.update_data(workout_type=workout_type)
    await state.set_state(WorkoutStates.enter_minutes)
    await message.answer(f"⏱️ Сколько минут длилась тренировка «{workout_type}»?", reply_markup=ReplyKeyboardRemove())

@router.message(WorkoutStates.enter_minutes)
async def process_workout_minutes(message: Message, state: FSMContext):
    try:
        minutes = int(message.text)
        if minutes <= 0 or minutes > 240:
            raise ValueError
        data = await state.get_data()
        workout_type = data['workout_type']
        user = get_user(message.from_user.id)
        if not user:
            await message.answer("Сначала /set_profile")
            return
        weight = user[1]
        MET = {'бег': 8.0, 'ходьба': 3.5, 'велосипед': 7.0, 'плавание': 6.0, 'йога': 3.0, 'тренажёрный зал': 6.0}
        burned = round(MET.get(workout_type.lower(), 5.0) * weight * minutes / 60)
        update_calories_out(message.from_user.id, burned)
        water_loss = round(minutes * 8.5)
        await state.clear()
        await message.answer(
            f"🏃‍♂️ {burned} ккал сожжено.\n💧 Выпейте дополнительно {water_loss} мл воды."
        )
    except:
        await message.answer("Введите целое число (например: 30)")

@router.message(Command("check_progress"))
async def cmd_check_progress(message: Message):
    user = get_user(message.from_user.id)
    if not user:
        await message.answer("Сначала /set_profile")
        return
    log = get_log(message.from_user.id)
    water_consumed = log[2]
    calories_in = log[3]
    calories_out = log[4]
    water_goal = user[8]
    calorie_goal = user[7]

    water_remaining = max(0, water_goal - water_consumed)
    balance = calories_in - calories_out

    text = (
        f"📊 Прогресс:\n"
        f"💧 Вода: {water_consumed}/{water_goal} мл (осталось {water_remaining})\n"
        f"🔥 Калории: {calories_in} потреблено, {calories_out} сожжено\n"
        f"⚖️ Баланс: {balance} ккал"
    )
    await message.answer(text)

@router.message(Command("plot_progress"))
async def cmd_plot_progress(message: Message):
    user = get_user(message.from_user.id)
    if not user:
        await message.answer("Сначала /set_profile")
        return
    try:
        # Передаём цели для подписи
        buf = generate_plot(
            user_id=message.from_user.id,
            water_goal=user[8],
            calorie_goal=user[7]
        )
        photo = BufferedInputFile(buf.getvalue(), filename="progress.png")
        await message.answer_photo(
            photo=photo,
            caption="📈 Ваш недельный прогресс\n*Данные обновляются ежедневно*"
        )
    except Exception as e:
        print(f"Plot error: {e}")
        await message.answer("Ошибка при создании графика.")

@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "📋 Доступные команды:\n\n"
        "/set_profile — настроить профиль\n"
        "/log_water <мл> — записать воду\n"
        "/log_food <продукт> — найти и записать еду\n"
        "/log_workout <тип> <мин> — тренировка\n"
        "/check_progress — текущий прогресс\n"
        "/plot_progress — график за неделю\n\n"
    )

# === ЗАПУСК ===
async def main():
    init_db()
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())