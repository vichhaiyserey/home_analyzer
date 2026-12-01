"""
Generate application icons (PNG, ICO, and ICNS-compatible) for Home File Analyzer Studio.
Uses Pillow to create a clean, modern storage-pie / folder badge icon.
"""

from pathlib import Path
from PIL import Image, ImageDraw

def create_app_icon():
    size = (512, 512)
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Background rounded rectangle (squircle)
    margin = 28
    bg_box = [margin, margin, size[0] - margin, size[1] - margin]
    draw.rounded_rectangle(bg_box, radius=100, fill=(20, 24, 28, 255))

    # Inner subtle rim
    inner_box = [margin + 4, margin + 4, size[0] - margin - 4, size[1] - margin - 4]
    draw.rounded_rectangle(inner_box, radius=96, outline=(42, 49, 56, 255), width=3)

    # Draw storage pie chart / treemap visual
    center_x, center_y = 256, 256
    pie_radius = 145

    # Coordinates for the pie chart
    pie_box = [center_x - pie_radius, center_y - pie_radius, center_x + pie_radius, center_y + pie_radius]

    # Arc segments representing disk categories
    # Segment 1: Teal (Code / System) 0 -> 140
    draw.pieslice(pie_box, start=0, end=140, fill=(31, 111, 92, 255))
    # Segment 2: Clay / Coral (Reclaimable / Hogs) 140 -> 230
    draw.pieslice(pie_box, start=140, end=230, fill=(196, 98, 45, 255))
    # Segment 3: Slate Blue (Media / Docs) 230 -> 310
    draw.pieslice(pie_box, start=230, end=310, fill=(58, 90, 140, 255))
    # Segment 4: Amber / Gold 310 -> 360
    draw.pieslice(pie_box, start=310, end=360, fill=(201, 138, 44, 255))

    # Inner cutout (donut chart look for modern feel)
    hole_radius = 70
    hole_box = [center_x - hole_radius, center_y - hole_radius, center_x + hole_radius, center_y + hole_radius]
    draw.ellipse(hole_box, fill=(20, 24, 28, 255), outline=(42, 49, 56, 255), width=3)

    # Home icon / Folder icon in the center of the donut
    # Roof triangle
    roof = [(256, 218), (226, 248), (286, 248)]
    draw.polygon(roof, fill=(245, 246, 243, 255))
    # House body
    draw.rectangle([234, 248, 278, 286], fill=(245, 246, 243, 255))
    # House door cutout
    draw.rectangle([250, 264, 262, 286], fill=(20, 24, 28, 255))

    # Mini indicator badge (pulse dot top-right)
    draw.ellipse([360, 95, 395, 130], fill=(78, 186, 133, 255), outline=(20, 24, 28, 255), width=4)

    assets_dir = Path(__file__).resolve().parent.parent / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Save high-res PNG
    png_path = assets_dir / "icon.png"
    img.save(png_path, "PNG")
    print(f"Generated: {png_path}")

    # Save multi-size ICO for Windows
    ico_path = assets_dir / "icon.ico"
    img.save(
        ico_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )
    print(f"Generated: {ico_path}")

    # Also save as favicon in static / templates
    static_dir = Path(__file__).resolve().parent.parent / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    fav_ico = static_dir / "favicon.ico"
    fav_png = static_dir / "favicon.png"
    img.save(fav_ico, format="ICO", sizes=[(32, 32), (16, 16)])
    img.resize((64, 64), Image.Resampling.LANCZOS).save(fav_png, "PNG")
    print(f"Generated favicons in: {static_dir}")

if __name__ == "__main__":
    create_app_icon()
