import hashlib
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class DocumentTransaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255))
    phone_number = db.Column(db.String(20))

    # Храним оба состояния документа
    original_hash = db.Column(db.String(64), index=True)
    signed_hash = db.Column(db.String(64), index=True, nullable=True)

    status = db.Column(db.String(20), default='PENDING')  # PENDING -> SIGNED
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    signed_at = db.Column(db.DateTime, nullable=True)

def calculate_file_hash(file_stream):
    """Считает SHA-256 хеш файла."""
    sha256 = hashlib.sha256()
    # Запоминаем позицию, чтобы не сломать чтение файла в дальнейшем
    pos = file_stream.tell()
    file_stream.seek(0)
    while True:
        chunk = file_stream.read(65536)
        if not chunk:
            break
        sha256.update(chunk)
    file_stream.seek(pos)  # Возвращаем каретку на место
    return sha256.hexdigest()