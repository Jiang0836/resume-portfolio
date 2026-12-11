#!/usr/bin/env python3
"""把 PDF 渲染成逐页 PNG，并拼一张总览图用来目检。

用法：
    python render_pages.py <file.pdf> [输出目录] [--dpi 120] [--cols 5]

需要 pypdfium2 与 Pillow：
    pip install pypdfium2 pillow
"""
import os
import sys

try:
    import pypdfium2 as pdfium
    from PIL import Image
except ImportError:
    sys.exit("缺依赖：pip install pypdfium2 pillow")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)

    pdf_path = os.path.abspath(args[0])
    outdir = os.path.abspath(args[1]) if len(args) > 1 else os.path.join(
        os.path.dirname(pdf_path), "pages")
    dpi = 120
    cols = 5
    for a in sys.argv[1:]:
        if a.startswith("--dpi"):
            dpi = int(a.split("=", 1)[1]) if "=" in a else dpi
        if a.startswith("--cols"):
            cols = int(a.split("=", 1)[1]) if "=" in a else cols

    os.makedirs(outdir, exist_ok=True)
    pdf = pdfium.PdfDocument(pdf_path)
    scale = dpi / 72.0
    shots = []
    for i in range(len(pdf)):
        page = pdf[i]
        img = page.render(scale=scale).to_pil().convert("RGB")
        p = os.path.join(outdir, "p%02d.png" % (i + 1))
        img.save(p)
        shots.append(img)
        print(p, img.size)

    # 总览：等宽缩略后按 cols 列排
    tw = 360
    thumbs = [im.resize((tw, int(im.height * tw / im.width)), Image.LANCZOS) for im in shots]
    th = max(t.height for t in thumbs)
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 12, rows * th + (rows + 1) * 12), (232, 230, 226))
    for i, t in enumerate(thumbs):
        x = 12 + (i % cols) * (tw + 12)
        y = 12 + (i // cols) * (th + 12)
        sheet.paste(t, (x, y))
    sheet_path = os.path.join(outdir, "overview.jpg")
    sheet.save(sheet_path, quality=88)
    print("overview", sheet_path, sheet.size)


if __name__ == "__main__":
    main()
