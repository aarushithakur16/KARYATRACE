"""Secure QR access token generation and QR code image rendering."""

from __future__ import annotations

import base64
import io
import secrets

import qrcode
from qrcode.constants import ERROR_CORRECT_M


def generate_qr_token() -> str:
    """Generate a cryptographically strong, URL-safe random token for no-login worker access."""
    return secrets.token_urlsafe(32)


def generate_qr_png_bytes(url: str, box_size: int = 10, border: int = 3) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(url)
    qr.make(fit=True)
    # Match official KaryaTrace palette: Graphite dark modules on White background
    img = qr.make_image(fill_color="#343B38", back_color="#FFFFFF")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def generate_qr_data_url(url: str) -> str:
    raw = generate_qr_png_bytes(url)
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{encoded}"
