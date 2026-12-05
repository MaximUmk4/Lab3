import os
import io
import time

import matplotlib
matplotlib.use('Agg')  # Без GUI — сохраняем графики в файл
import matplotlib.pyplot as plt

import numpy as np
import requests
from PIL import Image

from fastapi import FastAPI, Request, Form, File, UploadFile, HTTPException, BackgroundTask
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# Создаём приложение, подключаем статику и шаблоны
app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Папки для результатов (создаются при первом запуске)
os.makedirs("static/uploads", exist_ok=True)
os.makedirs("static/graphs", exist_ok=True)

# Ключи Google reCAPTCHA v2 (секретный — из переменных окружения)
SITE_KEY = os.getenv("RECAPTCHA_SITE_KEY", "6LfMMDYuAAAAANWjlkwqTuX9p4GSPuczyXM32wU6")
SECRET_KEY = os.getenv("RECAPTCHA_SECRET_KEY", "6LfMMDYuAAAAAJ2bEO-RVlZ3QAegSNSi1JyvfONt")


def cleanup_files(file_paths: list[str]):
    """Удаляет файлы через 60 секунд, чтобы браузер успел их загрузить."""
    time.sleep(60)
    for path in file_paths:
        if os.path.exists(path):
            os.remove(path)


def plot_color_distribution(image_np, title, save_path):
    """Строит гистограмму распределения цветов по каналам R, G, B."""
    plt.figure(figsize=(6, 4))
    for i, color in enumerate(('r', 'g', 'b')):
        hist, bins = np.histogram(image_np[:, :, i], bins=256, range=(0, 256))
        plt.plot(bins[:-1], hist, color=color, alpha=0.7, label=f'{color.upper()} channel')
    plt.title(title)
    plt.xlabel('Pixel Value')
    plt.ylabel('Frequency')
    plt.legend()
    plt.grid(True, linestyle='--', alpha=0.5)
    plt.tight_layout()
    plt.savefig(save_path)
    plt.close()  # Освобождаем память


def process_image(image_bytes, scale, filename):
    """Масштабирует изображение и строит две гистограммы."""
    img = Image.open(io.BytesIO(image_bytes)).convert('RGB')

    # Новые размеры с защитой от нуля
    new_w = max(1, int(img.width * scale))
    new_h = max(1, int(img.height * scale))
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Очищаем имя файла от опасных символов
    safe_name = "".join(c for c in filename if c.isalnum() or c in ('.', '_'))
    res_img_path = f"static/uploads/resized_{safe_name}"
    resized.save(res_img_path)

    # Строим гистограммы для оригинала и результата
    orig_np = np.array(img)
    res_np = np.array(resized)
    orig_graph = f"static/graphs/orig_{safe_name}.png"
    res_graph = f"static/graphs/res_{safe_name}.png"

    plot_color_distribution(orig_np, "Оригинал: распределение цветов", orig_graph)
    plot_color_distribution(res_np, "Результат: распределение цветов", res_graph)

    return res_img_path, orig_graph, res_graph


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    """Главная страница с формой загрузки."""
    return templates.TemplateResponse(request, "index.html", {"site_key": SITE_KEY})


@app.post("/process", response_class=HTMLResponse)
async def process_form(
    request: Request,
    background_tasks: BackgroundTask,  # Исправлено: перемещено перед параметрами со значениями по умолчанию
    scale: float = Form(...),
    resp: str = Form(""),
    file: UploadFile = File(...),
):
    # Проверка Google reCAPTCHA v2
    if SECRET_KEY and resp:
        r = requests.post(
            "https://www.google.com/recaptcha/api/siteverify",
            data={"secret": SECRET_KEY, "response": resp},
            timeout=10,
        )
        result = r.json()
        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=f"Ошибка капчи: {result.get('error-codes', 'unknown')}",
            )

    # Обработка изображения
    data = await file.read()
    res_img, orig_graph, res_graph = process_image(data, scale, file.filename)

    # Добавляем фоновую задачу на удаление файлов через 60 секунд
    background_tasks.add_task(cleanup_files, [res_img, orig_graph, res_graph])

    return templates.TemplateResponse(request, "result.html", {
        "res_img": res_img,
        "orig_graph": orig_graph,
        "res_graph": res_graph,
        "scale": scale,
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)