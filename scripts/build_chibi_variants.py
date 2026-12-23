"""
Stage 3: Generate 5 additional pre-baked OKLCH perceptual color variants
from the approved canonical eyeless Chibi 3D Periwinkle base, keeping 3D
ambient occlusion, specular highlights, vinyl sheen, and alpha 100% intact.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ASSET_DIR = Path(r"D:\Productifity\Coding\Project\Pixa\frontend\src\assets\mascots\chibi")
BASE_PATH = ASSET_DIR / "chibi-periwinkle.webp"
ART_DIR = Path(r"C:\Users\caryt\.gemini\antigravity-cli\brain\ed464f3f-3945-4e8d-9880-93de49cd7241")
VALIDATION_SHEET = ART_DIR / "chibi_variants_validation.png"

PRESETS = [
    ("chibi-black.webp", "Obsidian #000000", (0x00, 0x00, 0x00)),
    ("chibi-coral.webp", "Coral #FF6B3D", (0xFF, 0x6B, 0x3D)),
    ("chibi-pink.webp", "Pink #FF4FA3", (0xFF, 0x4F, 0xA3)),
    ("chibi-sky.webp", "Sky #38A1FF", (0x38, 0xA1, 0xFF)),
    ("chibi-periwinkle.webp", "Periwinkle #7C72FF", (0x7C, 0x72, 0xFF)),
    ("chibi-mint.webp", "Mint #10B981", (0x10, 0xB9, 0x81)),
    ("chibi-midnight.webp", "Midnight #252D3D", (0x25, 0x2D, 0x3D)),
]


def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4))


def linear_to_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


def linear_srgb_to_oklab(rgb: np.ndarray) -> np.ndarray:
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_ = np.cbrt(np.maximum(l, 0.0))
    m_ = np.cbrt(np.maximum(m, 0.0))
    s_ = np.cbrt(np.maximum(s, 0.0))

    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b_ = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return np.stack([L, a, b_], axis=-1)


def oklab_to_linear_srgb(lab: np.ndarray) -> np.ndarray:
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_

    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b_ = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return np.stack([r, g, b_], axis=-1)


def recolor_oklch(base_rgba: np.ndarray, target_rgb_u8: tuple[int, int, int]) -> np.ndarray:
    rgb_lin = srgb_to_linear(base_rgba[..., :3].astype(np.float32) / 255.0)
    alpha = base_rgba[..., 3]
    lab = linear_srgb_to_oklab(rgb_lin)

    L = lab[..., 0]
    C = np.hypot(lab[..., 1], lab[..., 2])

    solid = alpha > 220
    L_ref = float(np.median(L[solid]))
    C_ref = max(float(np.median(C[solid])), 1e-4)

    tgt_lin = srgb_to_linear(np.array(target_rgb_u8, dtype=np.float32) / 255.0)
    tgt_lab = linear_srgb_to_oklab(tgt_lin[None, None, :])[0, 0]
    L_tgt = float(tgt_lab[0])
    C_tgt = float(np.hypot(tgt_lab[1], tgt_lab[2]))
    h_tgt = float(np.arctan2(tgt_lab[2], tgt_lab[1]))

    dL = L - L_ref
    if L_tgt < 0.42:
        # Sculpted obsidian / midnight dark vinyl curve: crisp highlights, bangs, AO & zero tint when neutral
        base_L = max(0.24, L_tgt + 0.05)
        L_new = np.clip(base_L + dL * 2.1, 0.11, 0.88)
        if C_tgt < 1e-4:
            C_new = np.zeros_like(C)
        else:
            C_new = np.clip(C * (C_tgt / C_ref) * 0.95, 0.0, 0.14)
    else:
        L_new = np.clip(L_tgt + dL * 0.95, 0.06, 0.96)
        C_new = np.clip(C * (C_tgt / C_ref), 0.0, 0.34)

    a_new = C_new * np.cos(h_tgt)
    b_new = C_new * np.sin(h_tgt)
    lab_new = np.stack([L_new, a_new, b_new], axis=-1)

    rgb_new_lin = oklab_to_linear_srgb(lab_new)
    rgb_new_srgb = np.clip(linear_to_srgb(rgb_new_lin) * 255.0, 0, 255).astype(np.uint8)
    return np.dstack([rgb_new_srgb, alpha])


def build_validation_sheet(images: list[tuple[str, Image.Image]]) -> Image.Image:
    tile = 256
    cols = 3
    rows = 2
    # Show each variant over dark (#050507) on the left half and white (#FFFFFF) on the right half
    sheet = Image.new("RGB", (tile * cols, tile * rows), (10, 10, 14))
    draw = ImageDraw.Draw(sheet)

    for idx, (label, img) in enumerate(images):
        cx = (idx % cols) * tile
        cy = (idx // cols) * tile
        # Dark left half / light right half split background
        bg = Image.new("RGBA", (tile, tile), (5, 5, 7, 255))
        light_half = Image.new("RGBA", (tile // 2, tile), (255, 255, 255, 255))
        bg.paste(light_half, (tile // 2, 0))
        resized = img.resize((tile - 16, tile - 24), Image.Resampling.LANCZOS)
        bg.alpha_composite(resized, (8, 18))
        sheet.paste(bg.convert("RGB"), (cx, cy))
        draw.text((cx + 8, cy + 5), label, fill=(235, 240, 248))

    return sheet


def main() -> None:
    base_img = Image.open(BASE_PATH).convert("RGBA")
    base_arr = np.array(base_img, dtype=np.uint8)
    rendered: list[tuple[str, Image.Image]] = []

    for filename, label, rgb in PRESETS:
        out_path = ASSET_DIR / filename
        if filename == "chibi-periwinkle.webp":
            variant_img = base_img
        else:
            recolored = recolor_oklch(base_arr, rgb)
            variant_img = Image.fromarray(recolored, mode="RGBA")
            variant_img.save(out_path, format="WEBP", quality=96, method=6)
        rendered.append((label, variant_img))
        print(f"Ready: {out_path.name} ({out_path.stat().st_size} bytes)")

    sheet = build_validation_sheet(rendered)
    sheet.save(VALIDATION_SHEET, format="PNG")
    print(f"Saved validation sheet: {VALIDATION_SHEET}")


if __name__ == "__main__":
    main()
