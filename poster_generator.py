"""
Poster generator.

Two modes:
1. Built-in engine (default, free, works offline): generates a branded
   poster using Pillow — gradient background themed to the business's
   industry, logo, business name, tagline/caption and an optional offer
   badge.
2. AI engine (optional): if OPENAI_API_KEY is set in config, generates the
   background artwork with an image model, then overlays the same text/logo
   layer on top. Swap `generate_ai_background()` for any other provider
   (Stability AI, Ideogram, etc.) the same way.
"""
import os
import io
import textwrap
import random
import uuid
from datetime import datetime

import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

WIDTH, HEIGHT = 1080, 1350  # Instagram portrait 4:5

# Industry -> (gradient color 1, gradient color 2, accent color)
INDUSTRY_THEMES = {
    "jewellery": ("#3b1f0b", "#8a5a1c", "#f5d47a"),
    "textiles": ("#5b1a2b", "#a83279", "#ffd6e0"),
    "restaurant": ("#3d0c02", "#b3311e", "#ffcf7a"),
    "salon_spa": ("#1f2937", "#7c3aed", "#f3e8ff"),
    "real_estate": ("#0b2545", "#134e8c", "#dbe9ff"),
    "electronics": ("#0f172a", "#2563eb", "#c9e2ff"),
    "fashion_apparel": ("#1a1a2e", "#e94560", "#ffe3ec"),
    "grocery_supermarket": ("#14331b", "#3f9142", "#e9ffe6"),
    "gym_fitness": ("#111111", "#ff4b2b", "#ffe3d6"),
    "bakery": ("#4a2c1d", "#c98a4b", "#fff1dd"),
    "automobile": ("#0d0d0d", "#e63946", "#f1f1f1"),
    "furniture": ("#3e2723", "#8d6e63", "#f4e9dc"),
    "education": ("#0a2647", "#144272", "#dbe9ff"),
    "other": ("#1f2937", "#374151", "#f3f4f6"),
}

FONT_DIR = os.path.join(os.path.dirname(__file__), "static", "fonts")


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _font(size, bold=False):
    """Load a bundled DejaVu font (ships with Pillow) — always available,
    no network/font-file download required."""
    try:
        name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        return ImageFont.truetype(name, size)
    except Exception:
        return ImageFont.load_default()


def _vertical_gradient(size, color1, color2):
    w, h = size
    base = Image.new("RGB", size, color1)
    top = Image.new("RGB", size, color2)
    mask = Image.new("L", size)
    mask_data = []
    for y in range(h):
        mask_data.extend([int(255 * (y / h))] * w)
    mask.putdata(mask_data)
    base.paste(top, (0, 0), mask)
    return base


def _add_texture(img):
    """Subtle diagonal-stripe texture so posters don't look flat."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    step = 90
    for x in range(-img.height, img.width, step):
        draw.line([(x, 0), (x + img.height, img.height)],
                   fill=(255, 255, 255, 10), width=2)
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    return img.convert("RGB")


def _wrap_text(draw, text, font, max_width):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def generate_ai_background(prompt, api_key):
    """Optional: call an external AI image model for the background.
    Wired for OpenAI's image endpoint; swap the URL/payload for any
    other provider. Returns a PIL Image or None on failure."""
    try:
        resp = requests.post(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": "gpt-image-1", "prompt": prompt,
                  "size": "1024x1536", "n": 1},
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()["data"][0]
        if "b64_json" in data:
            import base64
            img_bytes = base64.b64decode(data["b64_json"])
        else:
            img_bytes = requests.get(data["url"], timeout=30).content
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        return img.resize((WIDTH, HEIGHT))
    except Exception:
        return None


def generate_poster(business_name, industry, tagline=None, offer_text=None,
                     logo_path=None, brand_color=None, output_dir=".",
                     openai_api_key=None):
    """Generates a poster image and returns its saved file path."""
    industry = industry if industry in INDUSTRY_THEMES else "other"
    c1, c2, accent = INDUSTRY_THEMES[industry]

    bg = None
    if openai_api_key:
        prompt = (
            f"Elegant premium Instagram promotional poster background for a "
            f"{industry.replace('_', ' ')} business, no text, no logos, "
            f"vertical 4:5 composition, tasteful negative space for text overlay"
        )
        bg = generate_ai_background(prompt, openai_api_key)

    if bg is None:
        bg = _vertical_gradient((WIDTH, HEIGHT), _hex(c1), _hex(c2))
        bg = _add_texture(bg)
        bg = bg.filter(ImageFilter.GaussianBlur(0.5))

    img = bg.convert("RGBA")
    draw = ImageDraw.Draw(img)

    margin = 70

    # Bottom gradient panel for text legibility
    panel_h = 480
    panel = Image.new("RGBA", (WIDTH, panel_h), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(panel)
    for y in range(panel_h):
        alpha = int(200 * (y / panel_h))
        pdraw.line([(0, y), (WIDTH, y)], fill=(0, 0, 0, alpha))
    img.alpha_composite(panel, (0, HEIGHT - panel_h))

    # Logo (top-left, circular crop)
    if logo_path and os.path.exists(logo_path):
        try:
            logo = Image.open(logo_path).convert("RGBA")
            logo_size = 150
            logo = ImageOps.fit(logo, (logo_size, logo_size))
            mask = Image.new("L", (logo_size, logo_size), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, logo_size, logo_size), fill=255)
            ring = Image.new("RGBA", (logo_size + 12, logo_size + 12), (255, 255, 255, 230))
            ring_mask = Image.new("L", ring.size, 0)
            ImageDraw.Draw(ring_mask).ellipse((0, 0, *ring.size), fill=255)
            img.alpha_composite(ring, (margin - 6, margin - 6))
            img.paste(logo, (margin, margin), mask)
        except Exception:
            pass

    # Offer badge (top-right)
    if offer_text:
        badge_font = _font(40, bold=True)
        pad_x, pad_y = 28, 16
        text_w = draw.textlength(offer_text.upper(), font=badge_font)
        bw, bh = text_w + pad_x * 2, 40 + pad_y * 2
        bx, by = WIDTH - margin - bw, margin
        draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh / 2,
                                fill=_hex(accent))
        draw.text((bx + pad_x, by + pad_y - 4), offer_text.upper(),
                   font=badge_font, fill=_hex(c1))

    # Business name (bottom panel)
    name_font = _font(78, bold=True)
    lines = _wrap_text(draw, business_name, name_font, WIDTH - 2 * margin)
    y = HEIGHT - panel_h + 60
    for line in lines[:2]:
        draw.text((margin, y), line, font=name_font, fill="white")
        y += 90

    # Tagline
    if tagline:
        tag_font = _font(38)
        tag_lines = _wrap_text(draw, tagline, tag_font, WIDTH - 2 * margin)
        for line in tag_lines[:2]:
            draw.text((margin, y), line, font=tag_font, fill="#e5e7eb")
            y += 48

    # Accent divider
    draw.rectangle([margin, y + 15, margin + 120, y + 21], fill=_hex(accent))

    # Small "powered by AI Marketing OS" watermark
    wm_font = _font(24)
    draw.text((margin, HEIGHT - 45), "Generated by AI Marketing OS",
              font=wm_font, fill=(255, 255, 255, 160))

    os.makedirs(output_dir, exist_ok=True)
    filename = f"poster_{uuid.uuid4().hex[:10]}_{datetime.utcnow().strftime('%Y%m%d')}.png"
    path = os.path.join(output_dir, filename)
    img.convert("RGB").save(path, quality=95)
    return path


CAPTION_TEMPLATES = {
    "jewellery": [
        "✨ Timeless elegance, crafted for you. Visit {name} today!",
        "Shine bright with our exclusive collection at {name}. 💎",
    ],
    "textiles": [
        "Premium fabrics, unbeatable quality — only at {name}. 🧵",
        "Drape yourself in tradition and style with {name}.",
    ],
    "restaurant": [
        "Craving something delicious? {name} has you covered! 🍽️",
        "Fresh, hot, and made with love — only at {name}.",
    ],
    "salon_spa": [
        "Because you deserve to look and feel amazing. Book at {name} today 💆",
        "Glow up starts here — visit {name} now!",
    ],
    "real_estate": [
        "Your dream home is closer than you think. Talk to {name} today 🏡",
        "Invest smart. Invest with {name}.",
    ],
    "electronics": [
        "Upgrade your tech game with the latest at {name} 🔌",
        "Best deals on gadgets you love — only at {name}.",
    ],
    "fashion_apparel": [
        "New arrivals just dropped at {name}! Come check them out 👗",
        "Style that speaks for you — shop {name} now.",
    ],
    "grocery_supermarket": [
        "Fresh picks, everyday low prices — only at {name} 🛒",
        "Stock up and save big at {name} today!",
    ],
    "gym_fitness": [
        "Your fitness journey starts today. Join {name} now 💪",
        "Stronger every day, together with {name}.",
    ],
    "bakery": [
        "Freshly baked happiness, every single day at {name} 🍰",
        "Warm, soft, and irresistible — only at {name}.",
    ],
    "automobile": [
        "Drive your dream ride home from {name} today 🚗",
        "Performance meets style — only at {name}.",
    ],
    "furniture": [
        "Transform your space with {name}'s latest collection 🛋️",
        "Comfort meets design — visit {name} today.",
    ],
    "education": [
        "Empowering futures, one student at a time — {name} 📚",
        "Enroll today and unlock your potential with {name}.",
    ],
    "other": [
        "Discover what's new at {name} today!",
        "Quality you can trust — only at {name}.",
    ],
}


def generate_caption(business_name, industry, offer_text=None):
    industry = industry if industry in CAPTION_TEMPLATES else "other"
    template = random.choice(CAPTION_TEMPLATES[industry])
    caption = template.format(name=business_name)
    if offer_text:
        caption += f"\n\n🔥 Offer: {offer_text}"
    hashtags = f"\n\n#{industry.replace('_', '')} #{business_name.replace(' ', '')} #shoplocal #dailydeals"
    return caption + hashtags
