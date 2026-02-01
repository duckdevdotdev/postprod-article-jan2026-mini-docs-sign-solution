import io
import os
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
# ИСПРАВЛЕНИЕ ЗДЕСЬ: TTFont вместо TTFFont
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader, PdfWriter

# Регистрируем шрифт (обязательно положите arial.ttf в корень!)
try:
    # ИСПРАВЛЕНИЕ ЗДЕСЬ: используем TTFont
    pdfmetrics.registerFont(TTFont('Arial', 'arial.ttf'))
    FONT_NAME = 'Arial'
except:
    print("WARNING: arial.ttf not found. Russian text will be broken.")
    FONT_NAME = 'Helvetica'  # Будет работать, но русские буквы станут квадратами


def add_sign_stamp(input_path, output_path, phone, date_str):
    # 1. Рисуем штамп в памяти
    packet = io.BytesIO()
    can = canvas.Canvas(packet, pagesize=letter)

    # Координаты (x, y). 0,0 - левый нижний угол.
    # Рисуем внизу страницы (y=50)
    x_pos = 50
    y_pos = 50
    width = 500
    height = 60

    # Синяя рамка
    can.setStrokeColorRGB(0, 0.2, 0.8)  # Темно-синий
    can.setLineWidth(2)
    can.rect(x_pos, y_pos, width, height)

    # Текст
    can.setFillColorRGB(0, 0.2, 0.8)  # Цвет текста тоже синий

    can.setFont(FONT_NAME, 12)
    can.drawString(x_pos + 10, y_pos + 40, "ДОКУМЕНТ ПОДПИСАН ПРОСТОЙ ЭЛЕКТРОННОЙ ПОДПИСЬЮ")

    can.setFont(FONT_NAME, 10)
    can.drawString(x_pos + 10, y_pos + 25, f"Телефон: {phone}")
    can.drawString(x_pos + 10, y_pos + 10, f"Дата подписи: {date_str} (UTC) | ID: SMS-CONFIRMED")

    can.save()
    packet.seek(0)

    # 2. Склеиваем слои
    new_pdf = PdfReader(packet)
    existing_pdf = PdfReader(open(input_path, "rb"))
    output = PdfWriter()

    # Копируем страницы, на последнюю накладываем штамп
    for i in range(len(existing_pdf.pages)):
        page = existing_pdf.pages[i]
        if i == len(existing_pdf.pages) - 1:
            page.merge_page(new_pdf.pages[0])
        output.add_page(page)

    with open(output_path, "wb") as f:
        output.write(f)