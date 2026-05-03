"""
utils/captcha.py
================
Simple alphanumeric CAPTCHA generator for the login screen.
No external image generation needed — renders as styled HTML text.
"""

from __future__ import annotations
import random
import string


def generate_captcha(length: int = 6) -> str:
    """Generate a random alphanumeric CAPTCHA string."""
    chars = string.ascii_letters + string.digits
    # Remove ambiguous characters
    chars = chars.translate(str.maketrans("", "", "0OoIl1"))
    return "".join(random.choices(chars, k=length))


def verify_captcha(user_input: str, expected: str) -> bool:
    """Case-insensitive comparison."""
    return user_input.strip().lower() == expected.strip().lower()


def captcha_html(code: str) -> str:
    """Render CAPTCHA as distorted-looking styled HTML."""
    letters = []
    colors = ["#8B1A1A", "#A0200A", "#6B2D6B", "#1A3A8B", "#1A6B3A", "#8B5A1A"]
    rotations = [-8, -4, 0, 4, 8, -6, 6, -3, 3]
    for i, ch in enumerate(code):
        color = random.choice(colors)
        rot   = random.choice(rotations)
        size  = random.randint(20, 26)
        letters.append(
            f'<span style="color:{color};font-size:{size}px;'
            f'transform:rotate({rot}deg);display:inline-block;'
            f'font-weight:700;font-family:monospace;letter-spacing:2px;">{ch}</span>'
        )
    inner = "".join(letters)
    return (
        f'<div style="background:#F0EDE8;border:1.5px solid #C8BFBA;border-radius:8px;'
        f'padding:8px 16px;display:inline-flex;align-items:center;gap:2px;'
        f'user-select:none;min-width:120px;justify-content:center;">'
        f'{inner}</div>'
    )
