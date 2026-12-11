# resume-portfolio

把经历做成可以直接投出去的两份材料。一页简历，加上一本作品集（页数按经历定，不固定）。

## 安装

把整个 `resume-portfolio` 文件夹放进技能目录。

    Windows   C:\Users\你的用户名\.workbuddy\skills\
    macOS     ~/.workbuddy/skills/

放好之后重启对话，说「帮我做作品集」「改一下简历」就会自动接上。

## 需要什么

- Chrome（打印 PDF 用）
- Python 加两个包

      pip install pillow pypdfium2

## 怎么用

三句话就够。

    我只有一份简历，想扩成作品集。简历在桌面。
    我什么材料都没有，想先做一份简历，我口述经历。
    这份作品集第 8 页太挤了，帮我调一下。

## 它会做什么

先看每段经历手上有多少证据，现场照、后台截图、成品封面、证书、第三方报道，再决定这段用什么版式、值不值得单独一页、排第几页。有岗位描述时按岗位的相关性重排顺序，并改用对方熟悉的说法。

页数不是固定的。证据多的段落单独成页，证据弱的合并成条目，凑不出来的留在简历里。

## 目录

    SKILL.md                     主文件，先读这个
    assets/template.html         作品集骨架，含整套 CSS
    assets/resume-template.html  一页简历骨架
    assets/qrcode.min.js         二维码库
    references/page-selection.md 十一种页型的适用条件与选型打分
    references/resume-writing.md 访谈五问、两条公式、动词表、真实性红线
    references/design-system.md  配色、字号档位、组件、图片规则
    references/preferences.md    排版偏好与每条偏好的来由
    references/pitfalls.md       十一种真实故障的处理办法
    scripts/                     打印、测量、渲染、压缩、扫描件五个脚本

## 说明

里面所有示例文字都是占位内容，不含任何真实个人信息。用之前把 `姓名`、`××大学`、电话邮箱换成自己的。
