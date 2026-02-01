import os
import random
import requests
import logging
from flask import Flask, request, session, render_template, send_file
from werkzeug.utils import secure_filename
from datetime import datetime

from config import Config
from models import db, DocumentTransaction, calculate_file_hash
from pdf_utils import add_sign_stamp

app = Flask(__name__)
app.config.from_object(Config)

# Инициализация БД
db.init_app(app)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] AUDIT: %(message)s',
    handlers=[
        logging.FileHandler("edo_service.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("EDO_Service")

# Создаем папки и таблицы при старте
with app.app_context():
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    db.create_all()


def allowed_file(filename):
    return '.' in filename and \
        filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def send_sms_code(phone, code):
    if app.config['MOCK_SMS']:
        logger.info(f"[MOCK SMS] >>> Код для {phone}: {code} <<<")
        return True

    url = "https://api.exolve.ru/messaging/v1/SendSMS"
    headers = {"Authorization": f"Bearer {app.config['EXOLVE_API_KEY']}"}
    payload = {
        "number": app.config['EXOLVE_SENDER'],
        "destination": phone,
        "text": f"Код подписи: {code}"
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=5)
        if resp.status_code == 200:
            logger.info(f"SMS отправлено на {phone}")
            return True
        logger.error(f"Ошибка SMS провайдера: {resp.text}")
        return False
    except Exception as e:
        logger.critical(f"Сбой сети при отправке SMS: {e}")
        return False


@app.route('/', methods=['GET'])
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files or 'phone' not in request.form:
        return "Нет файла или телефона", 400

    file = request.files['file']
    phone = request.form['phone']

    # Проверка имени и расширения
    if file.filename == '' or not allowed_file(file.filename):
        logger.warning(f"Попытка загрузки недопустимого файла: {file.filename}")
        return "Файл не выбран или формат не поддерживается (только PDF)", 400

    # 1. Считаем хеш и сохраняем оригинал
    orig_hash = calculate_file_hash(file.stream)

    # Используем secure_filename для безопасности
    safe_name = secure_filename(f"{orig_hash}.pdf")
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], safe_name)
    file.save(file_path)

    logger.info(f"Загружен документ. Хеш: {orig_hash}, Инициатор: {phone}")

    # 2. Генерируем код
    code = str(random.randint(1000, 9999))

    if send_sms_code(phone, code):
        session['signing_context'] = {
            'phone': phone,
            'orig_hash': orig_hash,
            'file_path': file_path,
            'code': code,
            'original_filename': secure_filename(file.filename)
        }
        return render_template('verify.html', phone=phone)

    return "Ошибка отправки SMS", 500


@app.route('/verify', methods=['POST'])
def verify_code():
    user_code = request.form.get('code')
    ctx = session.get('signing_context')

    if not ctx or ctx['code'] != user_code:
        logger.warning(f"Неверный код введен для хеша {ctx.get('orig_hash') if ctx else 'Unknown'}")
        return "Неверный код или сессия истекла", 400

    signed_filename = secure_filename(f"signed_{ctx['orig_hash']}.pdf")
    signed_path = os.path.join(app.config['UPLOAD_FOLDER'], signed_filename)

    # 3. Ставим штамп
    try:
        add_sign_stamp(ctx['file_path'], signed_path, ctx['phone'], datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"))
    except Exception as e:
        logger.error(f"Ошибка при создании PDF: {e}")
        return f"Ошибка при создании PDF: {e}", 500

    # 4. Считаем хеш подписанного
    with open(signed_path, 'rb') as f:
        signed_hash = calculate_file_hash(f)

    # 5. Пишем в БД
    doc = DocumentTransaction(
        filename=ctx['original_filename'],
        phone_number=ctx['phone'],
        original_hash=ctx['orig_hash'],
        signed_hash=signed_hash,
        status='SIGNED',
        signed_at=datetime.utcnow()
    )
    db.session.add(doc)
    db.session.commit()

    logger.info(f"Документ успешно подписан. Signed Hash: {signed_hash}")

    # Очищаем сессию
    session.pop('signing_context', None)

    return f'''
    <div style="font-family: sans-serif; text-align: center; margin-top: 50px;">
        <h1 style="color: green;">Документ успешно подписан!</h1>
        <p>Хеш оригинала: {ctx['orig_hash']}</p>
        <p>Хеш подписанного: {signed_hash}</p>
        <br>
        <a href="/download/{signed_filename}" style="padding: 10px 20px; background: #007bff; color: white; text-decoration: none; border-radius: 5px;">Скачать документ</a>
        <br><br>
        <a href="/check">Проверить валидность документа</a>
    </div>
    '''


@app.route('/download/<filename>')
def download_file(filename):
    return send_file(os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(filename)), as_attachment=True)


@app.route('/check', methods=['GET', 'POST'])
def check_validity():
    if request.method == 'GET':
        return render_template('check.html')

    file = request.files['file']
    file_hash = calculate_file_hash(file.stream)

    doc = DocumentTransaction.query.filter(
        (DocumentTransaction.original_hash == file_hash) |
        (DocumentTransaction.signed_hash == file_hash)
    ).first()

    status_html = ""
    if not doc:
        status_html = "<h2 style='color:red'>❌ Документ не найден в реестре.</h2>"
    elif doc.status == 'SIGNED':
        status_html = f"""
        <div style="border: 2px solid green; padding: 20px; border-radius: 10px;">
            <h2 style='color:green'>✅ Документ подлинный</h2>
            <p><b>Файл:</b> {doc.filename}</p>
            <p><b>Подписант:</b> {doc.phone_number}</p>
            <p><b>Дата подписи:</b> {doc.signed_at}</p>
            <p style="color: gray; font-size: 0.8em">Найден по хешу: {file_hash}</p>
        </div>
        """
    else:
        status_html = "<h2>⚠️ Документ загружен, но не подписан.</h2>"

    return render_template('check.html', result=status_html)


if __name__ == '__main__':
    app.run(debug=True, port=5000)