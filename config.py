import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'super-secret-key-for-dev'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///edo.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads')

    # Настройки МТС Exolve
    EXOLVE_API_KEY = "YOUR_API_KEY_HERE"
    EXOLVE_SENDER = "ExolveSMS"

    # Если True, смс не отправляется, код пишется в консоль сервера
    MOCK_SMS = True

    # Security: Ограничиваем размер файла (16 MB) и расширения
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    ALLOWED_EXTENSIONS = {'pdf'}