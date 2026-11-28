"""
Тесты для лабораторной работы №3, Вариант 5.
Проверяют функцию масштабирования и построения гистограмм.
"""

import io
import os
import numpy as np
from PIL import Image
from main import process_image


def test_process_image_scale_down():
    """Тест уменьшения изображения (масштаб 0.5)."""
    img = Image.new('RGB', (100, 100), color='red')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    image_bytes = buf.getvalue()

    res_img, orig_graph, res_graph = process_image(image_bytes, 0.5, "test_unit.png")

    assert os.path.exists(res_img), "Файл картинки не создан"
    assert os.path.exists(orig_graph), "График оригинала не создан"
    assert os.path.exists(res_graph), "График результата не создан"

    resized = Image.open(res_img)
    assert resized.size == (50, 50), f"Ожидался размер (50, 50), получили {resized.size}"

    os.remove(res_img)
    os.remove(orig_graph)
    os.remove(res_graph)


def test_process_image_scale_up():
    """Тест увеличения изображения (масштаб 2.0)."""
    img = Image.new('RGB', (50, 50), color='blue')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    image_bytes = buf.getvalue()

    res_img, orig_graph, res_graph = process_image(image_bytes, 2.0, "test_up.png")

    resized = Image.open(res_img)
    assert resized.size == (100, 100), f"Ожидался размер (100, 100), получили {resized.size}"

    os.remove(res_img)
    os.remove(orig_graph)
    os.remove(res_graph)