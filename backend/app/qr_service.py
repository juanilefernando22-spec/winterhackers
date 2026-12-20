from __future__ import annotations

import base64
import io
import json
import qrcode


def build_qr_payload(registration_id: str, wedding_code: str, qr_token: str) -> str:
    return json.dumps(
        {
            "app": "WEDWISE_AI",
            "reg_id": registration_id,
            "wedding_code": wedding_code,
            "token": qr_token,
        },
        separators=(",", ":"),
    )


def generate_qr_png_bytes(payload: str) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=3,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#3D3124", back_color="#FFFFFF")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def generate_qr_data_url(payload: str) -> str:
    png_bytes = generate_qr_png_bytes(payload)
    b64 = base64.b64encode(png_bytes).decode("ascii")
    return f"data:image/png;base64,{b64}"
