#!/usr/bin/env python3
"""量一页排版有没有溢出、哪里最空、哪张图被拉伸。

用法：
    python probe.py <input.html>

输出示例：
    页 01  底边 268.4mm  最大空白 11.2mm
    页 08  底边 292.6mm  溢出 +6.6mm   ← 必须收
    gap   页 03 在 y=176mm 处空 54.0mm
    stretch  a_group.jpg

判定标准：A4 高 297mm，下内边距 11mm，内容区底边 286mm，页脚压在 7mm。
底边超过 286.5mm 说明有元素越过内边距；某页出现大于 40mm 的连续空白就提示。
"""
import io
import os
import re
import sys
import subprocess
import pathlib

SAFE_BOTTOM = 286.5
BIG_GAP = 40.0

PROBE = r"""
<script>
window.addEventListener('load',function(){
 setTimeout(function(){
  var pages=[], worst={gap:0,page:0,at:0};
  document.querySelectorAll('.page').forEach(function(p,i){
   var pr=p.getBoundingClientRect(), k=297/pr.height, bottom=0, segs=[];
   p.querySelectorAll('*').forEach(function(e){
     if(e.closest('.spine')||e.closest('.pg-foot')) return;
     var r=e.getBoundingClientRect();
     if(r.height>1.5 && r.bottom>bottom) bottom=r.bottom;
     if(e.children.length===0 && r.height>1.5 && r.width>1.5){
       segs.push([r.top-pr.top,r.bottom-pr.top]);
     }
   });
   segs.sort(function(a,b){return a[0]-b[0]});
   var merged=[];
   segs.forEach(function(sg){
     if(merged.length && sg[0]<=merged[merged.length-1][1]+0.5){
       merged[merged.length-1][1]=Math.max(merged[merged.length-1][1],sg[1]);
     } else merged.push([sg[0],sg[1]]);
   });
   var gap=0, at=0;
   for(var j=1;j<merged.length;j++){
     var g=merged[j][0]-merged[j-1][1];
     if(g>gap){gap=g; at=merged[j-1][1];}
   }
   if(gap*k>worst.gap) worst={gap:gap*k,page:i+1,at:at*k};
   pages.push((i+1)+':'+((bottom-pr.top)*k).toFixed(1)+':'+(gap*k).toFixed(1)+':'+(at*k).toFixed(0));
  });
  var bad=[];
  document.querySelectorAll('img').forEach(function(im){
   if(!im.naturalWidth) return;
   var r=im.getBoundingClientRect();
   if(!r.width||!r.height) return;
   if(im.src.indexOf("data:")===0) return;
   if(Math.abs(im.naturalWidth/im.naturalHeight-r.width/r.height)>0.012) bad.push(im.src.split('/').pop());
  });
  document.title='R|'+pages.join(' ')+'|gap:'+worst.gap.toFixed(1)+'@'+worst.page+'@'+worst.at.toFixed(0)
    +'|stretch:'+(bad.length?bad.join(','):'none');
 },1600);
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
        "/usr/bin/chromium",
    ]:
        if os.path.isfile(p):
            return p
    return "chrome"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = os.path.abspath(sys.argv[1])
    raw = io.open(src, encoding="utf-8").read()
    tmp = os.path.join(os.path.dirname(src), "_probe_%d.html" % os.getpid())
    io.open(tmp, "w", encoding="utf-8").write(raw.replace("</body>", PROBE + "</body>"))
    try:
        out = subprocess.run(
            [chrome(), "--headless=new", "--disable-gpu", "--no-sandbox",
             "--virtual-time-budget=9000", "--dump-dom", pathlib.Path(tmp).as_uri()],
            capture_output=True, text=True, timeout=180).stdout
    finally:
        os.remove(tmp)

    m = re.search(r"<title>R\|(.*?)</title>", out, re.S)
    if not m:
        sys.exit("探针没有回传结果，把 --virtual-time-budget 调大再试。")

    body = m.group(1)
    parts = body.split("|")
    pages = [p.split(":") for p in parts[0].split()]
    gapinfo = parts[1].replace("gap:", "").split("@")
    stretch = parts[2].replace("stretch:", "")

    over = 0
    for num, bottom, gap, at in pages:
        b = float(bottom)
        line = "页 %-3s 底边 %5.1fmm  最大空白 %4.1fmm" % (num, b, float(gap))
        if b > SAFE_BOTTOM:
            line += "  溢出 +%.1fmm  ← 必须收" % (b - SAFE_BOTTOM)
            over += 1
        print(line)

    g = float(gapinfo[0])
    if g > BIG_GAP:
        print("gap   第 %s 页在 y=%smm 处空 %.1fmm  ← 可以加内容或调间距" % (gapinfo[1], gapinfo[2], g))
    if stretch != "none":
        names = [n if len(n) < 34 else n[:14] + "..." for n in stretch.split(",") if not n.startswith("data:")]
        if names:
            print("stretch  %s  ← 比例被改，检查 object-fit" % ",".join(names))
    if not over:
        print("\n全部页面都在 %.0fmm 安全线以内。" % SAFE_BOTTOM)


if __name__ == "__main__":
    main()
