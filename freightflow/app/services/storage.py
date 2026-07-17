from __future__ import annotations
import os
from pathlib import Path
from flask import current_app
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {"pdf","png","jpg","jpeg","webp","doc","docx","xls","xlsx","csv"}

def save_upload(file_storage, folder: str) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    filename = secure_filename(file_storage.filename)
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: .{ext or 'unknown'}")
    root = Path(current_app.config["UPLOAD_ROOT"])
    target = root / folder
    target.mkdir(parents=True, exist_ok=True)
    from datetime import datetime
    stored = f"{datetime.utcnow():%Y%m%d%H%M%S%f}_{filename}"
    file_storage.save(target / stored)
    return f"{folder}/{stored}"
