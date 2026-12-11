#!/usr/bin/env python3
"""把手机拍的纸质证书/证明转成扫描件效果。

用法：
    python scan_paper.py <input.jpg> [output.jpg]
    python scan_paper.py <input.jpg> [output.jpg] --quad=120,80,1420,60,1440,1980,110,1990
    python scan_paper.py <input.jpg> [output.jpg] --keep-color

默认自动找纸张四边。找得不准时用 --quad 按「左上,右上,右下,左下」的顺序手填四个角。
处理链：四边拟合 → 透视校正 → 外圈填纸色 → 逐通道分位压白。

依赖：Pillow
"""
import os
import sys
from PIL import Image


# ── 基础工具 ────────────────────────────────────────────
def otsu(gray, w, h):
    hist = gray.histogram()[:256]
    total = w * h
    sum_all = sum(i * hist[i] for i in range(256))
    sum_b = 0.0
    w_b = 0
    best = 0.0
    thr = 128
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_all - sum_b) / w_f
        var = w_b * w_f * (m_b - m_f) ** 2
        if var > best:
            best = var
            thr = t
    return thr


def fit_line(points):
    """最小二乘拟合 x = a*y + b（用于左右边）或 y = a*x + b（用于上下边）。"""
    n = len(points)
    if n < 8:
        return None
    sx = sum(p[0] for p in points)
    sy = sum(p[1] for p in points)
    sxx = sum(p[0] * p[0] for p in points)
    sxy = sum(p[0] * p[1] for p in points)
    den = n * sxx - sx * sx
    if abs(den) < 1e-9:
        return None
    a = (n * sxy - sx * sy) / den
    b = (sy - a * sx) / n
    return a, b  # y = a*x + b


def intersect(l1, l2):
    """两条 y = a*x + b 直线的交点。"""
    a1, b1 = l1
    a2, b2 = l2
    if abs(a1 - a2) < 1e-9:
        return None
    x = (b2 - b1) / (a1 - a2)
    return (x, a1 * x + b1)


def find_quad(im):
    """降采样后按亮度找纸边，四边各拟合一条直线再求交。"""
    small = im.resize((max(1, im.width // 4), max(1, im.height // 4)), Image.LANCZOS)
    gray = small.convert("L")
    w, h = gray.size
    thr = max(otsu(gray, w, h), 90)
    px = gray.load()

    left, right, top, bot = [], [], [], []
    for y in range(h):
        row = [x for x in range(w) if px[x, y] > thr]
        if len(row) < w * 0.25:
            continue
        left.append((y, row[0]))
        right.append((y, row[-1]))
    for x in range(w):
        col = [y for y in range(h) if px[x, y] > thr]
        if len(col) < h * 0.25:
            continue
        top.append((x, col[0]))
        bot.append((x, col[-1]))

    # 取中间 70% 的样本，避开圆角和阴影
    def mid(seq):
        k = len(seq)
        return seq[int(k * 0.15):int(k * 0.85)] if k > 20 else seq

    l_l = fit_line([(p[1], p[0]) for p in mid(left)])    # x = a*y + b 形式，转成 y = a*x + b
    r_l = fit_line([(p[1], p[0]) for p in mid(right)])
    t_l = fit_line(mid(top))
    b_l = fit_line(mid(bot))
    if not all([l_l, r_l, t_l, b_l]):
        return None

    def inv(line):  # x = a*y + b  →  y = (x - b)/a
        a, b = line
        return (1.0 / a, -b / a) if abs(a) > 1e-9 else None

    L, R = inv(l_l), inv(r_l)
    if not (L and R):
        return None
    tl = intersect(L, t_l)
    tr = intersect(R, t_l)
    br = intersect(R, b_l)
    bl = intersect(L, b_l)
    if not all([tl, tr, br, bl]):
        return None
    k = 4  # 还原到原图坐标
    return [(p[0] * k, p[1] * k) for p in (tl, tr, br, bl)]


def perspective_coeffs(dst, src):
    """求 PIL transform 的 8 个系数：输入(输出坐标) → 输出(原图坐标)。"""
    A = []
    B = []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        B.append(v)
    n = 8
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(A[r][i]))
        A[i], A[p] = A[p], A[i]
        B[i], B[p] = B[p], B[i]
        piv = A[i][i]
        if abs(piv) < 1e-12:
            return None
        for j in range(i, n):
            A[i][j] /= piv
        B[i] /= piv
        for r in range(n):
            if r == i:
                continue
            f = A[r][i]
            if f == 0:
                continue
            for j in range(i, n):
                A[r][j] -= f * A[i][j]
            B[r] -= f * B[i]
    return B


def quantile_sort(vals, q):
    if not vals:
        return 255
    s = sorted(vals)
    return s[min(len(s) - 1, int(len(s) * q))]


def scan(src, dst, quad=None, keep_color=False):
    im = Image.open(src).convert("RGB")
    if quad is None:
        quad = find_quad(im)
        if quad is None:
            sys.exit("自动找边失败，请用 --quad 手填四角坐标。")
    tl, tr, br, bl = quad

    w1 = ((tr[0] - tl[0]) ** 2 + (tr[1] - tl[1]) ** 2) ** 0.5
    w2 = ((br[0] - bl[0]) ** 2 + (br[1] - bl[1]) ** 2) ** 0.5
    h1 = ((bl[0] - tl[0]) ** 2 + (bl[1] - tl[1]) ** 2) ** 0.5
    h2 = ((br[0] - tr[0]) ** 2 + (br[1] - tr[1]) ** 2) ** 0.5
    tw = int(max(w1, w2))
    th = int(max(h1, h2))
    pad = max(6, int(tw * 0.018))

    out = Image.new("RGB", (tw + pad * 2, th + pad * 2), (252, 252, 250))
    coeffs = perspective_coeffs(
        [(pad, pad), (pad + tw, pad), (pad + tw, pad + th), (pad, pad + th)],
        [tl, tr, br, bl],
    )
    if coeffs is None:
        sys.exit("四角坐标退化，无法做透视校正。")
    warped = im.transform((tw, th), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    out.paste(warped, (pad, pad))

    if not keep_color:
        g = out.convert("L")
        core = g.crop((pad, pad, pad + tw, pad + th))
        vals = [core.getpixel((x, y)) for x in range(0, tw, 3) for y in range(0, th, 3)]
        lo = quantile_sort(vals, 0.02)
        hi = quantile_sort(vals, 0.62)
        hi = max(hi, lo + 20)
        k = 252.0 / hi
        lut = []
        for v in range(256):
            nv = (v - lo * 0.35) * k
            lut.append(max(0, min(255, int(nv))))
        out = out.point(lut * 3)

    out.save(dst, quality=95)
    print("%s  %s" % (dst, out.size))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    quad = None
    for a in sys.argv[1:]:
        if a.startswith("--quad="):
            nums = [float(v) for v in a.split("=", 1)[1].split(",")]
            if len(nums) != 8:
                sys.exit("--quad 必须给 8 个数：左上x,y 右上x,y 右下x,y 左下x,y")
            quad = [(nums[i], nums[i + 1]) for i in range(0, 8, 2)]
    src = os.path.abspath(args[0])
    dst = os.path.abspath(args[1]) if len(args) > 1 else os.path.splitext(src)[0] + "_scan.jpg"
    scan(src, dst, quad, keep_color="--keep-color" in sys.argv)


if __name__ == "__main__":
    main()
