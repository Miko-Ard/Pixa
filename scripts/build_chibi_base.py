"""
Stage 1 & 2: Extract a canonical, eyeless, zero-halo 3D Chibi Periwinkle base
from the high-resolution reference image (1254x1254 RGB on white).

Approach:
1. 4-corner flood-fill to classify exterior near-white background.
2. Smooth anti-aliased alpha matting calibrated against local foreground color
   + white-background color decontamination (un-premultiply + edge pull) so
   zero white halo appears on pitch-black (#050507) or Liquid Glass.
3. Artifact-free eye removal via 2D cubic polynomial surface fit over the
   surrounding smooth vinyl face gradient (preserves exact 3D shading, no blur).
4. Centered square crop (6% breathing padding) -> LANCZOS 512x512 RGBA WebP/PNG.
5. 2x2 validation sheet (Original, White, Dark #050507, Blue Glass).
"""
from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REF_PATH = Path(
    r"C:\Users\caryt\.gemini\antigravity-cli\brain\ed464f3f-3945-4e8d-9880-93de49cd7241\.user_uploaded\uploaded_media_1798028051187.jpg"
)
OUT_WEBP = Path(r"D:\Productifity\Coding\Project\Pixa\frontend\src\assets\mascots\chibi\chibi-periwinkle.webp")
ART_DIR = Path(r"C:\Users\caryt\.gemini\antigravity-cli\brain\ed464f3f-3945-4e8d-9880-93de49cd7241")
OUT_PNG = ART_DIR / "chibi_periwinkle_base.png"
OUT_SHEET = ART_DIR / "chibi_base_validation.png"

CANVAS_SIZE = 512


def binary_dilate(mask: np.ndarray, iterations: int = 1) -> np.ndarray:
    """Fast pure-numpy 8-connected binary dilation."""
    out = mask.copy()
    for _ in range(iterations):
        p = np.pad(out, 1, mode="constant", constant_values=False)
        out = (
            p[0:-2, 0:-2] | p[0:-2, 1:-1] | p[0:-2, 2:]
            | p[1:-1, 0:-2] | p[1:-1, 1:-1] | p[1:-1, 2:]
            | p[2:, 0:-2] | p[2:, 1:-1] | p[2:, 2:]
        )
    return out


def binary_erode(mask: np.ndarray, iterations: int = 1) -> np.ndarray:
    """Fast pure-numpy 8-connected binary erosion."""
    out = mask.copy()
    for _ in range(iterations):
        p = np.pad(out, 1, mode="constant", constant_values=False)
        out = (
            p[0:-2, 0:-2] & p[0:-2, 1:-1] & p[0:-2, 2:]
            & p[1:-1, 0:-2] & p[1:-1, 1:-1] & p[1:-1, 2:]
            & p[2:, 0:-2] & p[2:, 1:-1] & p[2:, 2:]
        )
    return out


def flood_fill_background(rgb: np.ndarray) -> np.ndarray:
    """Classify exterior background via 4-corner flood-fill of near-white low-chroma pixels."""
    h, w, _ = rgb.shape
    cmin = rgb.min(axis=2)
    cmax = rgb.max(axis=2)
    chroma = cmax.astype(np.int16) - cmin.astype(np.int16)
    bg_candidate = (cmin >= 232) & (chroma <= 20)

    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for sy, sx in ((0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)):
        if bg_candidate[sy, sx]:
            visited[sy, sx] = True
            q.append((sy, sx))

    while q:
        y, x = q.popleft()
        if y > 0 and not visited[y - 1, x] and bg_candidate[y - 1, x]:
            visited[y - 1, x] = True
            q.append((y - 1, x))
        if y + 1 < h and not visited[y + 1, x] and bg_candidate[y + 1, x]:
            visited[y + 1, x] = True
            q.append((y + 1, x))
        if x > 0 and not visited[y, x - 1] and bg_candidate[y, x - 1]:
            visited[y, x - 1] = True
            q.append((y, x - 1))
        if x + 1 < w and not visited[y, x + 1] and bg_candidate[y, x + 1]:
            visited[y, x + 1] = True
            q.append((y, x + 1))

    return visited


def pull_nearest_color(rgb_f: np.ndarray, valid_mask: np.ndarray, steps: int = 8) -> np.ndarray:
    """Iteratively diffuse solid foreground RGB outward into boundary/fringe pixels."""
    out = rgb_f.copy()
    cur_valid = valid_mask.copy()
    for _ in range(steps):
        if cur_valid.all():
            break
        grown = binary_dilate(cur_valid, 1)
        new_ring = grown & ~cur_valid
        if not new_ring.any():
            break
        p_img = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        p_val = np.pad(cur_valid.astype(np.float32), 1, mode="constant", constant_values=0.0)
        acc = np.zeros_like(out)
        wt = np.zeros(cur_valid.shape, dtype=np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                ys = slice(1 + dy, 1 + dy + out.shape[0])
                xs = slice(1 + dx, 1 + dx + out.shape[1])
                w_slice = p_val[ys, xs]
                wt += w_slice
                acc += p_img[ys, xs] * w_slice[..., None]
        update = new_ring & (wt > 0)
        out[update] = acc[update] / wt[update, None]
        cur_valid[update] = True
    return out


def extract_alpha_and_decontaminate(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Compute crisp anti-aliased alpha matte and remove white fringe bleeding."""
    bg_mask = flood_fill_background(rgb)
    fg_raw = ~bg_mask

    # Identify transition band: 5px outside & 4px inside raw boundary
    solid_fg = binary_erode(fg_raw, 4)
    outer_bg = ~binary_dilate(fg_raw, 3)
    unknown = ~(solid_fg | outer_bg)

    rgb_f = rgb.astype(np.float32)
    # Local pure foreground reference color diffused from solid_fg into unknown band
    fg_ref = pull_nearest_color(rgb_f, solid_fg, steps=10)
    bg_ref = np.array([255.0, 255.0, 255.0], dtype=np.float32)

    # Project observed color onto segment [bg_ref -> fg_ref] for accurate anti-aliased alpha
    vec = fg_ref - bg_ref
    denom = np.sum(vec * vec, axis=2)
    numer = np.sum((rgb_f - bg_ref) * vec, axis=2)
    alpha_est = np.where(denom > 10.0, numer / np.maximum(denom, 1.0), 0.0)
    alpha_est = np.clip(alpha_est, 0.0, 1.0)

    # Sharpen very faint compression dust below 0.06 to 0
    alpha_est = np.where(alpha_est < 0.06, 0.0, alpha_est)
    alpha_est = np.where(alpha_est > 0.96, 1.0, alpha_est)

    alpha = np.zeros(bg_mask.shape, dtype=np.float32)
    alpha[solid_fg] = 1.0
    alpha[unknown] = alpha_est[unknown]

    # Color decontamination: un-premultiply RGB against white background
    safe_alpha = np.maximum(alpha, 0.30)[..., None]
    decontam = (rgb_f - (1.0 - alpha[..., None]) * 255.0) / safe_alpha
    decontam = np.clip(decontam, 0.0, 255.0)

    # For low-alpha fringe pixels (< 0.55), substitute pure diffused foreground color
    low_a = (alpha > 0.0) & (alpha < 0.55)
    blend_w = np.clip((alpha - 0.15) / 0.40, 0.0, 1.0)[..., None]
    clean_rgb = np.where(alpha[..., None] >= 0.55, decontam, fg_ref * (1.0 - blend_w) + decontam * blend_w)
    clean_rgb[alpha == 0.0] = fg_ref[alpha == 0.0]
    clean_rgb[low_a] = np.clip(clean_rgb[low_a], 0.0, 255.0)

    return np.clip(clean_rgb, 0.0, 255.0), np.clip(alpha, 0.0, 1.0)


def fit_cubic_surface_fill(rgb_f: np.ndarray, hole_mask: np.ndarray, ring_inner: int = 8, ring_outer: int = 34) -> np.ndarray:
    """Fill a hole inside a smooth 3D surface using a 2D cubic polynomial fit per channel."""
    dil_hole = binary_dilate(hole_mask, ring_inner)
    ring = binary_dilate(hole_mask, ring_outer) & ~dil_hole

    # Exclude dark crevices (bangs shadow) and bright non-skin outliers from ring samples
    lum = rgb_f.mean(axis=2)
    ring_lums = lum[ring]
    med_lum = float(np.median(ring_lums))
    # Keep samples near the smooth cheek color (avoid white eye fringe or very dark shadow edges)
    valid_ring = ring & (lum < 215.0) & (np.abs(lum - med_lum) < 42.0)

    ry, rx = np.nonzero(valid_ring)
    hy, hx = np.nonzero(dil_hole)
    cy = float(hy.mean())
    cx = float(hx.mean())
    scale = max(float(max(rx.max() - rx.min(), ry.max() - ry.min())), 1.0) * 0.5

    def design(ys: np.ndarray, xs: np.ndarray) -> np.ndarray:
        yn = (ys - cy) / scale
        xn = (xs - cx) / scale
        return np.column_stack(
            [
                np.ones_like(xn),
                xn,
                yn,
                xn * xn,
                xn * yn,
                yn * yn,
                xn ** 3,
                (xn * xn) * yn,
                xn * (yn * yn),
                yn ** 3,
            ]
        )

    A_fit = design(ry.astype(np.float64), rx.astype(np.float64))
    A_fill = design(hy.astype(np.float64), hx.astype(np.float64))

    # Feather mask over a 4px soft transition boundary
    mask_u8 = (dil_hole.astype(np.uint8) * 255)
    soft_mask = np.array(
        Image.fromarray(mask_u8, mode="L").filter(ImageFilter.GaussianBlur(radius=2.2)),
        dtype=np.float32,
    ) / 255.0

    result = rgb_f.copy()
    for ch in range(3):
        vals = rgb_f[ry, rx, ch].astype(np.float64)
        coeffs, *_ = np.linalg.lstsq(A_fit, vals, rcond=None)
        pred = np.clip(A_fill @ coeffs, 0.0, 255.0).astype(np.float32)
        filled_layer = result[:, :, ch].copy()
        filled_layer[hy, hx] = pred
        result[:, :, ch] = result[:, :, ch] * (1.0 - soft_mask) + filled_layer * soft_mask

    return result


def remove_eyes(rgb_f: np.ndarray, alpha: np.ndarray) -> tuple[np.ndarray, dict]:
    """Detect the two white oval eyes and cleanly reconstruct the smooth 3D cheek behind them."""
    h, w, _ = rgb_f.shape
    cmin = rgb_f.min(axis=2)
    cmax = rgb_f.max(axis=2)
    chroma = cmax - cmin

    # Restrict search strictly to central face zone
    yy, xx = np.mgrid[0:h, 0:w]
    face_zone = (
        (xx > int(0.28 * w))
        & (xx < int(0.72 * w))
        & (yy > int(0.48 * h))
        & (yy < int(0.74 * h))
        & (alpha > 0.9)
    )
    eye_pixels = face_zone & (cmin > 205.0) & (chroma < 45.0)

    mid_x = w // 2
    left_mask = eye_pixels & (xx < mid_x)
    right_mask = eye_pixels & (xx >= mid_x)

    stats: dict = {}
    out = rgb_f.copy()
    for label, emask in (("left", left_mask), ("right", right_mask)):
        ys, xs = np.nonzero(emask)
        if ys.size == 0:
            raise RuntimeError(f"Could not detect {label} eye in reference image.")
        stats[label] = {
            "cx": round(float(xs.mean()) / w, 4),
            "cy": round(float(ys.mean()) / h, 4),
            "w": round(float(xs.max() - xs.min()) / w, 4),
            "h": round(float(ys.max() - ys.min()) / h, 4),
        }
        out = fit_cubic_surface_fill(out, emask, ring_inner=26, ring_outer=64)

    return out, stats


def crop_square_rgba(rgb_f: np.ndarray, alpha: np.ndarray, size: int = CANVAS_SIZE) -> tuple[Image.Image, dict]:
    """Crop tightly around alpha > 0.05 with uniform 6% padding and resize to square RGBA."""
    ys, xs = np.nonzero(alpha > 0.05)
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    bw = x1 - x0 + 1
    bh = y1 - y0 + 1
    side = int(round(max(bw, bh) * 1.12))  # ~6% breathing padding on each side

    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0
    crop_x0 = int(round(cx - side / 2.0))
    crop_y0 = int(round(cy - side / 2.0))

    canvas = np.zeros((side, side, 4), dtype=np.uint8)
    rgba = np.dstack([rgb_f, alpha * 255.0]).astype(np.uint8)

    src_x0 = max(0, crop_x0)
    src_y0 = max(0, crop_y0)
    src_x1 = min(rgb_f.shape[1], crop_x0 + side)
    src_y1 = min(rgb_f.shape[0], crop_y0 + side)

    dst_x0 = src_x0 - crop_x0
    dst_y0 = src_y0 - crop_y0
    dst_x1 = dst_x0 + (src_x1 - src_x0)
    dst_y1 = dst_y0 + (src_y1 - src_y0)

    canvas[dst_y0:dst_y1, dst_x0:dst_x1] = rgba[src_y0:src_y1, src_x0:src_x1]
    img = Image.fromarray(canvas, mode="RGBA").resize((size, size), Image.Resampling.LANCZOS)
    return img, {"crop_x0": crop_x0, "crop_y0": crop_y0, "side": side, "orig_w": rgb_f.shape[1], "orig_h": rgb_f.shape[0]}


def make_validation_sheet(orig_img: Image.Image, base_img: Image.Image) -> Image.Image:
    """Create a 2x2 visual inspection sheet across White, Pitch-Black, and Blue Glass."""
    tile = 512
    sheet = Image.new("RGB", (tile * 2, tile * 2), (20, 20, 24))
    draw = ImageDraw.Draw(sheet)

    # Top-left: Original reference resized
    orig_fit = orig_img.convert("RGB").resize((tile, tile), Image.Resampling.LANCZOS)
    sheet.paste(orig_fit, (0, 0))

    # Top-right: Eyeless base on pure white (#FFFFFF)
    white_bg = Image.new("RGBA", (tile, tile), (255, 255, 255, 255))
    white_bg.alpha_composite(base_img)
    sheet.paste(white_bg.convert("RGB"), (tile, 0))

    # Bottom-left: Eyeless base on pitch-black Dark Mode (#050507)
    dark_bg = Image.new("RGBA", (tile, tile), (5, 5, 7, 255))
    dark_bg.alpha_composite(base_img)
    sheet.paste(dark_bg.convert("RGB"), (0, tile))

    # Bottom-right: Eyeless base on simulated deep-blue wallpaper / glass
    yy, xx = np.mgrid[0:tile, 0:tile]
    r = np.clip(18 + (yy / tile) * 38 + np.sin(xx / 90.0) * 10, 0, 255)
    g = np.clip(48 + (yy / tile) * 52, 0, 255)
    b = np.clip(112 + (1.0 - yy / tile) * 76, 0, 255)
    blue_arr = np.dstack([r, g, b, np.full((tile, tile), 255)]).astype(np.uint8)
    blue_bg = Image.fromarray(blue_arr, mode="RGBA")
    blue_bg.alpha_composite(base_img)
    sheet.paste(blue_bg.convert("RGB"), (tile, tile))

    # Subtle crisp labels
    labels = [
        (14, 12, "1. Referensi Asli", (20, 20, 28)),
        (tile + 14, 12, "2. Base Tanpa Mata (White #FFFFFF)", (20, 20, 28)),
        (14, tile + 12, "3. Base Tanpa Mata (Dark #050507)", (240, 244, 250)),
        (tile + 14, tile + 12, "4. Base Tanpa Mata (Blue Glass)", (240, 244, 250)),
    ]
    for lx, ly, text, col in labels:
        draw.text((lx, ly), text, fill=col)

    return sheet


def main() -> None:
    OUT_WEBP.parent.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)

    orig = Image.open(REF_PATH).convert("RGB")
    rgb = np.array(orig, dtype=np.uint8)
    print(f"Loaded reference: {orig.size}")

    clean_rgb, alpha = extract_alpha_and_decontaminate(rgb)
    eyeless_rgb, eye_stats = remove_eyes(clean_rgb, alpha)
    base_rgba, crop_info = crop_square_rgba(eyeless_rgb, alpha, CANVAS_SIZE)

    base_rgba.save(OUT_WEBP, format="WEBP", quality=96, method=6)
    base_rgba.save(OUT_PNG, format="PNG")
    sheet = make_validation_sheet(orig, base_rgba)
    sheet.save(OUT_SHEET, format="PNG")

    # Convert eye coordinates into cropped 512x512 normalized space
    sx = crop_info["orig_w"]
    sy = crop_info["orig_h"]
    side = crop_info["side"]
    cx0 = crop_info["crop_x0"]
    cy0 = crop_info["crop_y0"]
    mapped_eyes = {}
    for k, st in eye_stats.items():
        mapped_eyes[k] = {
            "cx": round((st["cx"] * sx - cx0) / side, 4),
            "cy": round((st["cy"] * sy - cy0) / side, 4),
            "w": round((st["w"] * sx) / side, 4),
            "h": round((st["h"] * sy) / side, 4),
        }

    print(f"Saved canonical WebP: {OUT_WEBP} ({OUT_WEBP.stat().st_size} bytes)")
    print(f"Saved preview PNG   : {OUT_PNG}")
    print(f"Saved validation 2x2: {OUT_SHEET}")
    print(f"Eye coords (512px)  : {mapped_eyes}")


if __name__ == "__main__":
    main()
