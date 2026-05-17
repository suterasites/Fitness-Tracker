"""Generate a square PNG icon for the Strava API application."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

SIZE = 512
OUT = Path(__file__).resolve().parent.parent / "strava_claude_icon.png"

STRAVA_ORANGE = (252, 76, 2)
DARK = (30, 30, 30)
WHITE = (255, 255, 255)

img = Image.new("RGB", (SIZE, SIZE), STRAVA_ORANGE)
draw = ImageDraw.Draw(img)

# Rounded-corner dark plate in the centre
pad = 56
plate = [pad, pad, SIZE - pad, SIZE - pad]
draw.rounded_rectangle(plate, radius=64, fill=DARK)

# Stylised heart-rate / pulse line across the plate
cx, cy = SIZE // 2, SIZE // 2
stroke = 18
points = [
    (pad + 40, cy),
    (cx - 140, cy),
    (cx - 90, cy - 30),
    (cx - 40, cy + 90),
    (cx + 10, cy - 120),
    (cx + 60, cy + 40),
    (cx + 110, cy),
    (SIZE - pad - 40, cy),
]
draw.line(points, fill=STRAVA_ORANGE, width=stroke, joint="curve")

# End-cap dots
draw.ellipse([pad + 40 - 12, cy - 12, pad + 40 + 12, cy + 12], fill=STRAVA_ORANGE)
draw.ellipse(
    [SIZE - pad - 40 - 12, cy - 12, SIZE - pad - 40 + 12, cy + 12],
    fill=STRAVA_ORANGE,
)

# "SC" monogram bottom-right corner badge
badge_r = 70
bx, by = SIZE - pad - badge_r - 10, SIZE - pad - badge_r - 10
draw.ellipse(
    [bx - badge_r, by - badge_r, bx + badge_r, by + badge_r], fill=WHITE
)
try:
    font = ImageFont.truetype("arialbd.ttf", 64)
except OSError:
    font = ImageFont.load_default()
text = "SC"
tb = draw.textbbox((0, 0), text, font=font)
tw, th = tb[2] - tb[0], tb[3] - tb[1]
draw.text(
    (bx - tw / 2 - tb[0], by - th / 2 - tb[1]),
    text,
    fill=STRAVA_ORANGE,
    font=font,
)

img.save(OUT, format="PNG", optimize=True)
print(f"Wrote {OUT}")
