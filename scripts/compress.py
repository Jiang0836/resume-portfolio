#!/usr/bin/env python3
"""把图片按实际排版尺寸降采样，压到招聘系统的大小限制以内（常见 5MB）。

用法：
    python compress.py <input.html> [--max=5] [--dpi=200] [--q=84]

做的事：
  1. 用 Chrome 量出每张图在页面上的 CSS 尺寸（不是原始像素尺寸）
  2. 按 dpi 换算出真正需要的像素，只缩不放
  3. 统一转成同名 .jpg 写进 assets_small/
  4. 生成 <name>_small.html，把 assets/ 换成 assets_small/
  5. 超过 --max 就自动降 dpi 重来，最低到 130

注意：图片显示尺寸来自 HTML，改完排版要重新跑，不要沿用上一次的目录。
"""
import io
import os
import re
import sys
import shutil
import subprocess
import pathlib
from PIL import Image

MEASURE = r"""
<script>
window.addEventListener('load',function(){
 setTimeout(function(){
  var out=[];
  document.querySelectorAll('img').forEach(function(im){
   var r=im.getBoundingClientRect();
   if(!r.width||!r.height) return;
   out.push(im.src.split('/').pop()+':'+Math.round(r.width)+','+Math.round(r.height));
  });
  document.title='S|'+out.join(';');
 },1500);
});
</script>
"""


def chrome():
    for p in [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome",
    ]:
        if os.path.isfile(p):
            return p
    return "chrome"


def measure(html_path):
    raw = io.open(html_path, encoding="utf-8").read()
    tmp = os.path.join(os.path.dirname(html_path), "_meas_%d.html" % os.getpid())
    io.open(tmp, "w", encoding="utf-8").write(raw.replace("</body>", MEASURE + "</body>"))
    try:
        dom = subprocess.run(
            [chrome(), "--headless=new", "--disable-gpu", "--no-sandbox",
             "--virtual-time-budget=8000", "--dump-dom", pathlib.Path(tmp).as_uri()],
            capture_output=True, text=True, timeout=180).stdout
    finally:
        os.remove(tmp)
    m = re.search(r"<title>S\|(.*?)</title>", dom, re.S)
    if not m:
        sys.exit("量不到图片尺寸，检查 HTML 是否能正常打开。")
    table = {}
    for item in m.group(1).split(";"):
        if ":" not in item:
            continue
        name, wh = item.split(":", 1)
        w, h = wh.split(",")
        table[name] = (float(w), float(h))
    return table


def build(html_path, dpi, q):
    base = os.path.dirname(html_path)
    src_dir = os.path.join(base, "assets")
    out_dir = os.path.join(base, "assets_small")
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir)

    table = measure(html_path)
    total = 0
    rows = []
    for name, (cw, ch) in table.items():
        p = os.path.join(src_dir, name)
        if not os.path.isfile(p):
            continue
        im = Image.open(p)
        nw, nh = im.size
        tw = min(nw, max(1, int(round(cw * dpi / 96.0))))
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        if tw < nw:
            th = max(1, int(round(im.size[1] * tw / im.size[0])))
            im = im.resize((tw, th), Image.LANCZOS)
        op = os.path.join(out_dir, os.path.splitext(name)[0] + ".jpg")
        im.save(op, "JPEG", quality=q, optimize=True)
        s = os.path.getsize(op)
        total += s
        rows.append((s, name, im.size, (nw, nh)))

    rows.sort(reverse=True)
    for s, name, sz, ns in rows[:6]:
        print("  %6.0fKB  %-26s %s (原 %s)" % (s / 1024, name, sz, ns))
    print("  图片合计 %.2f MB  dpi=%d q=%d" % (total / 1048576, dpi, q))

    raw = io.open(html_path, encoding="utf-8").read()
    new = re.sub(r'src="assets/([^"]+)"',
                 lambda m: 'src="assets_small/%s"' % (os.path.splitext(m.group(1))[0] + ".jpg"),
                 raw)
    small = os.path.join(base, os.path.splitext(os.path.basename(html_path))[0] + "_small.html")
    io.open(small, "w", encoding="utf-8").write(new)
    return small


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    html = os.path.abspath(args[0])
    target = 5.0
    dpi = 200
    q = 84
    for a in sys.argv[1:]:
        if a.startswith("--max"):
            target = float(a.split("=", 1)[1])
        elif a.startswith("--dpi"):
            dpi = int(a.split("=", 1)[1])
        elif a.startswith("--q"):
            q = int(a.split("=", 1)[1])

    small = None
    for _ in range(4):
        print("dpi=%d q=%d" % (dpi, q))
        small = build(html, dpi, q)
        pdf = os.path.join(os.path.dirname(small), "final_small.pdf")
        subprocess.run([sys.executable,
                        os.path.join(os.path.dirname(__file__), "print_pdf.py"), small, pdf],
                       check=True)
        size = os.path.getsize(pdf) / 1048576
        print("  成品 %.2f MB  %s" % (size, pdf))
        if size <= target:
            print("  已压到 %.1fMB 以内。" % target)
            return
        dpi -= 20
        if dpi < 130:
            print("  已经降到 130dpi 还超，只能减少页面或换成更小的原图。")
            return
    print("  重试 4 次仍超 %.1fMB，请手动调 --dpi/--q。" % target)


if __name__ == "__main__":
    main()
