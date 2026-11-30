# 期刊图件规格（工科常投出版社）

2026-10-13 依各出版方官网核对（IEEE、Elsevier、Springer Nature、Taylor & Francis、SAGE、Wiley、MDPI），出处附在各节。SAE 官网有访问防护，未能核实，见末节。具体期刊的作者指南可另有规定，以该刊为准；投稿前再核对一次，页面可能更新。

## 速查与通用做法

| 出版社 | 单栏／通栏宽 | 图中字号 | 字体 | 最细线 | 矢量格式 |
|---|---|---|---|---|---|
| IEEE | 88.9／182 mm | 约 9—10 pt | Helvetica、Times New Roman、Arial、Cambria、Symbol | — | PS、EPS、PDF |
| Elsevier | 90／190 mm（另有 140 mm） | 约 7 pt（上下标 ≥ 6 pt） | Arial／Helvetica、Courier、Symbol、Times | 0.10 pt（上限 1.5 pt） | EPS、PDF |
| Springer | 84／174 mm（大开本），119 mm（小开本） | 8—12 pt，图内一致 | Helvetica 或 Arial | 0.3 pt（0.1 mm） | EPS |
| Taylor & Francis | 见各刊 | 一致即可 | Times、Helvetica、Arial、Symbol | 0.3 pt | EPS、PS（**不收 PDF**） |
| SAGE | 见各刊 | 大小与字体变化不要大，默认无衬线 | — | — | EPS |
| Wiley | 80—180 mm | 足够大 | — | — | PDF |
| MDPI | — | — | 常用标准字体，全部嵌入 | — | 位图为主（PNG、JPEG、TIFF，≥ 600 dpi），出版时统一转 TIFF |

各家都满足的做法：

- **字体**：与正文一致；英文稿默认 Times New Roman（IEEE、Elsevier、Taylor & Francis 均列为可用字体），数学符号用与正文一致的字体并嵌入；不用宋体、黑体（英文稿）。期刊明确要求无衬线字体的（如 Springer）从期刊。
- **字号**：比正文小一号，成品 8—9 pt，同一篇稿件所有图一致；投 IEEE（正文 10 pt）用 9 pt。
- **线宽**：最细 0.5 pt，主线 0.8—1.2 pt，不超过 1.5 pt。
- **宽度**：按目标期刊的栏宽 1:1 作图。
- **格式**：同时导出 PDF 与 EPS（Taylor & Francis 不收 PDF，Springer、SAGE 偏好 EPS）；照片 TIFF，≥ 300 dpi。
- **颜色**：RGB；按黑白可辨设计（SAGE 默认印刷黑白；Springer 要求黑白也能看清；IEEE 要求灰度检查），图题不用颜色指代。
- **图题**：不画进图里；子图用 (a)(b)(c)。

## IEEE 期刊（T-ITS、T-VT、T-IV、T-RO、TCST、RA-L、IoT-J 等）

出处：IEEE Author Center，[Resolution and Size](https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-graphics-for-your-article/resolution-and-size/)、[File Formatting](https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-graphics-for-your-article/file-formatting/)、[Create Graphics for Your Article](https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-graphics-for-your-article/)。

| 项 | 规定 |
|---|---|
| 宽度 | 单栏 3.5 in（88.9 mm，21 pica）；双栏 7.16 in（182 mm，43 pica）；不建议窄于单栏 |
| 最大尺寸 | 7.16 × 8.8 in（182 × 220 mm） |
| 分辨率 | 优先矢量（PS、EPS、PDF）；位图彩色与灰度 > 300 dpi，黑白线条图 > 600 dpi；事后放大分辨率无效 |
| 格式 | PS、EPS、PDF、PNG、TIFF；Office 文件仅限图本来就在该软件中绘制；VSD、GIF、BMP 不接受 |
| 字体 | 推荐 Helvetica、Times New Roman、Arial、Cambria、Symbol；EPS／PS／PDF 须嵌入字体或转曲 |
| 字号 | 原大时约 9—10 pt；全文各图字体与字号一致 |
| 图层 | 合并图层 |
| 文件名 | 第一作者姓前五个字母 + 序号，如 gonza1.pdf；表为 gonza.t1.pdf |
| 坐标轴标签 | 用文字而不只用符号；单位放括号内，写「Temperature (K)」，不写「Temperature/K」；不只写单位（IEEE 期刊模板《Preparation of Papers for IEEE Transactions》图件说明） |
| 可读性 | 用灰度打印检查；同一含义同时用颜色与形状（实线／虚线）表示；线加粗并配不同数据点标记；颜色与明度都要有差别；数据线直接标注，不只靠图例 |
| 其他 | 不再接受含「Lena」图像的稿件 |

IEEEtran 模板的 `\columnwidth` 为 252 pt（3.5 in）、`\textwidth` 为 516 pt（7.16 in），与上表一致：按这两个宽度 1:1 作图。

## Elsevier 期刊（TR-C、TR-E、ESWA、EJOR、Automation in Construction、IJMST 等）

出处：Elsevier Artwork and media instructions，[Artwork sizing](https://www.elsevier.com/about/policies-and-standards/author/artwork-and-media-instructions/artwork-sizing)、[Artwork overview](https://www.elsevier.com/authors/policies-and-guidelines/artwork-and-media-instructions/artwork-overview)、[Artwork types](https://www.elsevier.com/authors/policies-and-guidelines/artwork-and-media-instructions/artwork-types)、[Artwork formats checklist](https://www.elsevier.com/about/policies-and-standards/author/artwork-and-media-instructions/artwork-formats-checklist)、[Graphical abstract](https://www.elsevier.com/authors/journal-authors/graphical-abstract)。

| 项 | 规定 |
|---|---|
| 宽度 | 最小 30 mm（85 pt）；单栏 90 mm（255 pt）；1.5 栏 140 mm（397 pt）；双栏 190 mm（539 pt）；未给最大高度 |
| 字号 | 成品正文约 7 pt，上下标不小于 6 pt（经验值，不是硬性规定） |
| 线宽 | 0.10—1.5 pt |
| 分辨率 | 半色调（照片）300 dpi；组合图 500 dpi；线条图 1000 dpi（线很细时 1200 dpi）；像素数 = dpi × 成品英寸 |
| 格式 | 矢量：EPS（推荐）、PDF；位图：TIFF（推荐）、JPEG；也接受 Word、Excel、PowerPoint |
| 颜色 | 优先 RGB（期刊另有规定的除外） |
| 字体 | 只用 Arial（或 Helvetica）、Courier、Symbol、Times（或 Times New Roman）；嵌入字体；用其他字体可能被替换，导致符号缺失或重叠 |
| 图题 | 随稿提交，不画进图里；系统没有「Figure Caption」项时列在正文末尾 |
| 文件名 | 体现编号与类型，带扩展名，如 FIG1.TIF、SC4.EPS |
| 图文摘要 | 最小 1328 × 531 像素（宽 × 高），300 dpi，同比例（5:2）；TIFF、EPS、PDF 或 Office；字体用 Times、Arial、Courier 或 Symbol 且足够大；文字须是图的一部分 |

## Springer Nature（期刊投稿指南中的「Artwork and Illustrations Guidelines」）

出处：以 Journal of Intelligent & Robotic Systems 的 [Submission guidelines](https://link.springer.com/journal/10846/submission-guidelines) 为例，Springer 各刊这一节基本相同。

| 项 | 规定 |
|---|---|
| 宽度 | 大开本期刊：84 mm（双栏版式的一栏）或 174 mm（通栏），高不超过 234 mm；小开本：119 mm，高不超过 195 mm |
| 字体与字号 | 最好用 Helvetica 或 Arial；成品约 2—3 mm（8—12 pt），图内字号差别要小（不要轴上 8 pt、轴标签 20 pt）；不用阴影、空心字；图内不写标题与图题 |
| 线宽 | 至少 0.1 mm（0.3 pt）；不用淡线 |
| 分辨率 | 位图线条图 1200 dpi；照片 300 dpi；组合图 600 dpi |
| 格式 | 矢量 EPS（首选），照片 TIFF；也接受 MS Office；矢量图嵌入字体；文件名 Fig1.eps |
| 颜色 | 线上彩色免费；黑白印刷时主要信息仍须可辨（复印检查）；黑白印刷的图题不提颜色；RGB 8 位 |
| 编号 | 阿拉伯数字，正文按序引用；子图用小写 a、b、c；附录图接正文编号 |
| 无障碍 | 图题完整描述；除颜色外用图案区分；图中文字对比度 ≥ 4.5:1 |
| 其他 | 遵守 Springer 的生成式 AI 图像政策 |

## Taylor & Francis

出处：[Submitting electronic artwork](https://authorservices.taylorandfrancis.com/wp-content/uploads/2021/08/Submission-of-electronic-artwork-guide.pdf)（T&F Author Services）。

| 项 | 规定 |
|---|---|
| 字体 | Times、Helvetica、Arial、Symbol 等标准字体，全部嵌入（未嵌入的会被替换成 Courier）；全文字号一致；不用描边、阴影 |
| 线宽 | 至少 0.3 pt |
| 分辨率 | 彩色照片 300 dpi；灰度照片 600 dpi；线条图 1200 dpi；组合图 600 dpi |
| 格式 | 审稿用 EPS、PS、JPEG、TIFF、Word；含文字的图用 EPS 或 PS；**不要交 PDF**（与其排版流程不兼容） |
| 其他 | 不含图层和透明对象；去掉多余空白；图与图题分开提交 |

## SAGE

出处：[Manuscript Submission Guidelines](https://us.sagepub.com/en-us/nam/manuscript-submission-guidelines) 的「Artwork guidelines」。

| 项 | 规定 |
|---|---|
| 格式 | 图和线条图首选 EPS；TIFF、JPEG 只用于不含文字和图表的照片 |
| 分辨率 | 位图至少 300 dpi；线条图至少 800 dpi |
| 颜色 | 线上彩色、印刷黑白（另有约定除外）：须在黑白下可读（颜色配图案或虚线），图题不用颜色词 |
| 尺寸 | 不小于期刊版面尺寸，事后不能放大 |
| 字体 | 字号与字体变化不要大，默认无衬线 |
| 图像完整性 | 亮度、对比度、色彩调整须作用于整幅图，不得局部修饰 |

## Wiley

出处：[Guidelines for the preparation of figures](https://authors.wiley.com/author-resources/Journal-Authors/Prepare/manuscript-preparation-guidelines.html/figure-preparation.html)。

| 项 | 规定 |
|---|---|
| 宽度与分辨率 | 宽 80—180 mm，300—600 dpi；线条图 600 dpi，照片 300 dpi；照片至少 80 mm 或 1800 像素宽 |
| 格式 | 线条图首选 PDF；照片 PNG、TIFF；拿不准时交 PDF |
| 文字 | 图中文字和符号足够大，易读 |
| 文件 | 单个文件 < 10 MB，去掉多余空白 |

线条图与照片混合的，按线条图要求处理。

## MDPI（Sensors、Machines、Applied Sciences、Mathematics 等）

出处：[MDPI Author Layout Style Guide](https://www.mdpi.com/authors/layout) 第 7.1 节；[Sensors Instructions for Authors](https://www.mdpi.com/journal/sensors/instructions)（各刊这一节基本相同）。

| 项 | 规定 |
|---|---|
| 分辨率与格式 | 建议不低于 600 dpi；PNG、JPEG、TIFF（版式指南：tif、jpg、png 等常见格式）；出版时统一转为 TIFF |
| 颜色 | RGB 8 位，彩图不另收费 |
| 字体 | 全部嵌入；文字不得缺失或重叠；图中只用英文（非英文须解释） |
| 图内文字规范 | 正确的减号与连接号；小数点用点、前导 0；五位以上数字加千分位逗号；科学计数用 3.7 × 10⁵，不用 3.7e5；单位格式全文一致；图中不写 [XX] 形式的引文；特殊符号（*、#）在图中或图题中解释；锁定宽高比 |
| 其他 | 图不得重复；不加水印；不建议放二维码；图插在首次引用的段落后 |
| 图文摘要 | 最小 560 × 1100 像素（高 × 宽）；PNG、JPEG、TIFF；字体用 Times、Arial、Courier、Helvetica、Ubuntu、Calibri；不得与正文某图相同，不用版权材料 |

MDPI 以位图出版，矢量图交稿前按 ≥ 600 dpi 栅格化，或在 LaTeX 稿中直接插入 PDF 由编辑部处理。

## 未能核实

| 出版社 | 情况 | 检索摘要中的说法（未经原文核对，不作依据） |
|---|---|---|
| SAE International | 官网有访问防护（2026-10-13 浏览器也未能打开）。现行文件：SAE「Instructions for Authors」（2026 年 8 月版） | 2016 版技术论文格式指南：位图 ≥ 300 dpi，接受 EPS、SVG、WMF；图宽 3.5 in，图中文字 8 pt |

投 SAE 时，请用户手动下载现行 Instructions for Authors 后再核对。

## 中文期刊与学位论文

工程科学学报等中文期刊、学位论文、开题报告、中期报告按该刊或学校模板，常见要求是图中文字用小五号（9 pt）、宋体或黑体。本文件未核对，使用时查对应模板。
