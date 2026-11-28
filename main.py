"""
Лабораторная работа №3, Вариант 5.
Веб-приложение: изменение размера картинки по масштабу +
графики распределения цветов исходной и полученной картинки.
Стек: FastAPI + Pillow + Matplotlib + Jinja2 + Google reCAPTCHA v2
"""

import os
import io

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import numpy as np
import requests
from PIL import Image

from fastapi import FastAPI, Request, Form, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# === СОЗДАЁМ ПРИЛОЖЕНИЕ (именно это ищет uvicorn) ===
app = FastAPI()

# Подключение статики и шаблонов
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Создаём папки для результатов
os.makedirs("static/uploads", exist_ok=True)
os.makedirs("static/graphs", exist_ok=True)

# === КЛЮЧИ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ ===
SITE_KEY = os.getenv("RECAPTCHA_SITE_KEY", "6LfMMDYuAAAAANWjlkwqTuX9p4GSPuczyXM32wU6")
SECRET_KEY = os.getenv("RECAPTCHA_SECRET_KEY", "6LfMMDYuAAAAAJ2bEO-RVlZ3QAegSNSi1JyvONt")
IS_PRODUCTION = os.getenv("ENVIRONMENT", "local") == "production"


def plot_color_distribution(image_np, title, save_path):
    """Гистограмма распределения цветов по каналам R, G, B."""
    plt.figure(figsize=(6, 4))
    for i, color in enumerate(('r', 'g', 'b')):
        hist, bins = np.histogram(image_np[:, :, i], bins=256, range=(0, 256))
        plt.plot(bins[:-1], hist, color=color, alpha=0.7,
                 label=f'{color.upper()} channel')
    plt.title(title)
    plt.xlabel('Pixel Value')
    plt.ylabel('Frequency')
    plt.legend()
    plt.grid(True, linestyle='--', alpha=0.5)
    plt.tight_layout()
    plt.savefig(save_path)
    plt.close()


def process_image(image_bytes: bytes, scale: float, filename: str):
    """Меняет размер изображения и строит два графика распределения цветов."""
    img = Image.open(io.BytesIO(image_bytes)).convert('RGB')

    new_w = max(1, int(img.width * scale))
    new_h = max(1, int(img.height * scale))
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    safe_name = "".join(c for c in filename if c.isalnum() or c in ('.', '_'))
    res_img_path = f"static/uploads/resized_{safe_name}"
    resized.save(res_img_path)

    orig_np = np.array(img)
    res_np = np.array(resized)

    orig_graph = f"static/graphs/orig_{safe_name}.png"
    res_graph = f"static/graphs/res_{safe_name}.png"

    plot_color_distribution(orig_np, "Оригинал: распределение цветов", orig_graph)
    plot_color_distribution(res_np, "Результат: распределение цветов", res_graph)

    return res_img_path, orig_graph, res_graph


# === МАРШРУТЫ ===

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    """Главная страница с формой."""
    return templates.TemplateResponse(request, "index.html", {
        "site_key": SITE_KEY
    })


@app.post("/process", response_class=HTMLResponse)
async def process_form(
    request: Request,
    scale: float = Form(...),
    resp: str = Form(""),
    file: UploadFile = File(...),
):
    # 1. Проверяем, что токен капчи не пустой
    if not resp:
        raise HTTPException(
            status_code=400,
            detail="Капча не пройдена. Пожалуйста, поставьте галочку 'Я не робот'."
        )

    # 2. Проверка Google Captcha — только в продакшене (на Render)
    if IS_PRODUCTION and SECRET_KEY:
        payload = {"secret": SECRET_KEY, "response": resp}
        try:
            r = requests.post(
                url="https://www.google.com/recaptcha/api/siteverify",
                data=payload,
                timeout=10
            )
            result = r.json()
            if not result.get("success"):
                error_codes = result.get('error-codes', ['unknown'])
                if 'invalid-input-response' in error_codes:
                    msg = "Токен капчи недействителен. Обновите страницу и пройдите капчу заново."
                elif 'timeout-or-duplicate' in error_codes:
                    msg = "Капча устарела или уже использована. Обновите страницу."
                elif 'missing-input-response' in error_codes:
                    msg = "Капча не пройдена. Поставьте галочку 'Я не робот'."
                else:
                    msg = f"Ошибка капчи: {error_codes}"
                raise HTTPException(status_code=400, detail=msg)
        except requests.exceptions.RequestException as e:
            print(f"⚠️  Не удалось связаться с Google: {e}")
            raise HTTPException(status_code=500, detail="Сеть до Google недоступна")

    # 3. Обработка изображения
    data = await file.read()
    res_img, orig_graph, res_graph = process_image(data, scale, file.filename)

    # 4. Возврат страницы результата
    return templates.TemplateResponse(request, "result.html", {
        "res_img": res_img,
        "orig_graph": orig_graph,
        "res_graph": res_graph,
        "scale": scale,
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)