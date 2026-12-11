#!/usr/bin/env python3
"""把分页 HTML 打印成 PDF。

用法：
    python print_pdf.py <input.html> [output.pdf] [--timeout 20000]

要点：
  * 输出先写到系统临时目录，再移动到目标路径。Chrome 在 Windows 上直接写中文
    路径或带权限限制的目录时会静默失败，必须中转一次。
  * --virtual-time-budget 要给足，二维码是用 JS 生成的，预算太小会印出空白方块。
"""
import os
import sys
import shutil
import pathlib
import tempfile
import subprocess

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "chrome",
]


def find_chrome():
    for p in CANDIDATES:
        if os.path.sep in p and os.path.isfile(p):
            return p
    found = shutil.which("chrome") or shutil.which("google-chrome") or shutil.which("chromium")
    if found:
        return found
    sys.exit("找不到 Chrome，请手动修改 CANDIDATES 里的路径。")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    if not args:
        sys.exit(__doc__)

    html = os.path.abspath(args[0])
    if not os.path.isfile(html):
        sys.exit("找不到 %s" % html)

    out = os.path.abspath(args[1]) if len(args) > 1 else os.path.splitext(html)[0] + ".pdf"
    budget = "20000"
    for f in flags:
        if f.startswith("--timeout"):
            budget = f.split("=", 1)[1] if "=" in f else "20000"

    tmp = os.path.join(tempfile.gettempdir(), "wbprint_%d.pdf" % os.getpid())
    if os.path.exists(tmp):
        os.remove(tmp)

    cmd = [
        find_chrome(),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget=%s" % budget,
        "--print-to-pdf=" + tmp,
        pathlib.Path(html).as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if not os.path.exists(tmp) or os.path.getsize(tmp) < 1024:
        sys.stderr.write(proc.stderr[-2000:])
        sys.exit("打印失败，PDF 没有生成。")

    shutil.move(tmp, out)
    print("%s  %.2f MB" % (out, os.path.getsize(out) / 1048576))


if __name__ == "__main__":
    main()
