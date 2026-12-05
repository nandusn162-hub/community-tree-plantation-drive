import os
import uuid
import qrcode
from PIL import Image
from werkzeug.utils import secure_filename


def allowed_file(filename: str, allowed_extensions: set[str]) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_extensions


def save_uploaded_photo(file_storage, target_folder: str, prefix: str = "img") -> str | None:
    """Validate and save an uploaded image securely, returning its relative static path."""
    if not file_storage or not file_storage.filename:
        return None

    from flask import current_app

    allowed = current_app.config.get("ALLOWED_EXTENSIONS", {"png", "jpg", "jpeg", "webp", "gif"})
    if not allowed_file(file_storage.filename, allowed):
        return None

    os.makedirs(target_folder, exist_ok=True)
    clean_name = secure_filename(file_storage.filename)
    ext = clean_name.rsplit(".", 1)[1].lower()
    unique_name = f"{prefix}_{uuid.uuid4().hex[:12]}.{ext}"
    full_path = os.path.join(target_folder, unique_name)
    file_storage.save(full_path)

    # Return path relative to static/ for clean url_for('static', filename=...)
    static_root = os.path.join(current_app.root_path, "static")
    rel_path = os.path.relpath(full_path, static_root).replace("\\", "/")
    return rel_path


def generate_sapling_qr(sapling_code: str, target_url: str, qr_folder: str) -> str:
    """
    Generate a unique high-contrast PNG QR code for a sapling linking to its details page.
    Returns the path relative to the static/ directory.
    """
    os.makedirs(qr_folder, exist_ok=True)
    safe_code = secure_filename(sapling_code) or f"sap_{uuid.uuid4().hex[:8]}"
    filename = f"qr_{safe_code}.png"
    output_path = os.path.join(qr_folder, filename)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(target_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#14532d", back_color="#ffffff").convert("RGB")
    img.save(output_path, format="PNG")

    return f"qrcodes/{filename}"
