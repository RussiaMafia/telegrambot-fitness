# plots.py
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io
from database import get_weekly_data

def generate_plot(user_id, water_goal=None, calorie_goal=None):
    data = get_weekly_data(user_id)
    dates = [d[0] for d in data]
    water = [d[1] for d in data]
    calories_in = [d[2] for d in data]
    calories_out = [d[3] for d in data]

    plt.style.use('seaborn-v0_8')
    fig, ax1 = plt.subplots(figsize=(10, 5))

    # Вода
    ax1.plot(dates, water, color='#1f77b4', marker='o', linewidth=2, label='💧 Вода (мл)')
    ax1.set_xlabel('Дата', fontsize=12)
    ax1.set_ylabel('Вода, мл', color='#1f77b4', fontsize=12)
    ax1.tick_params(axis='y', labelcolor='#1f77b4')

    # Калории
    ax2 = ax1.twinx()
    ax2.plot(dates, calories_in, color='#2ca02c', marker='s', linewidth=2, label='✅ Потреблено')
    ax2.plot(dates, calories_out, color='#d62728', marker='^', linewidth=2, label='🔥 Сожжено')
    ax2.set_ylabel('Калории, ккал', fontsize=12)

    # Заголовок и легенда
    plt.title('📊 Прогресс за неделю', fontsize=14, fontweight='bold', pad=20)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', fontsize=10)

    # Подпись с целями
    if water_goal is not None and calorie_goal is not None:
        fig.text(0.5, 0.02, f"Цель: {water_goal:,} мл | {calorie_goal:,} ккал/день", 
                 ha='center', fontsize=10, color='gray')

    ax1.grid(True, linestyle='--', alpha=0.6)
    plt.tight_layout(pad=2)

    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight')
    buf.seek(0)
    plt.close()
    return buf