# 制作与检查工具

## 环境

- python-pptx（生成与修改）、pywin32（调用本机 PowerPoint 渲染与排版检查）、PyMuPDF（拼缩略图）、Pillow；用户的 `env_paper_tools` 环境已有。
- 脚本一律用 `config/profile.md` 中 `python_env` 指定的环境运行（默认 `env_paper_tools`；`conda run -n <python_env> python -I ...`），与正在做的项目用哪个环境无关；不在项目自己的环境里补装这些依赖。
- 渲染与 `audit` 依赖 Windows 上的 Microsoft PowerPoint（COM）。PowerPoint 一次只处理一个任务：渲染、排版检查串行运行，不并行。用户开着其他演示文稿时，脚本结束后不会退出 PowerPoint。没有 PowerPoint 的机器可装 LibreOffice，用 `soffice --headless --convert-to pdf` 转 PDF 后再用 PyMuPDF 转图；版面可能与 PowerPoint 略有差异，`audit` 不可用。

## 生成：在模板上改，不从零画

```python
import sys; sys.path.insert(0, r'C:/Users/<用户>/.claude/skills/paper-slides/scripts')
from slidekit import *

prs = open_template('工作目录/模板副本.pptx', keep=[1, 2, 5])   # 保留封面、目录、一张内容页
toc = duplicate_slide(prs, 2)                                      # 复用目录页
s = duplicate_slide(prs, 3)                                        # 复用内容页的页头样式
add_text(s, '抗积分饱和加快限幅后的响应恢复', (0.6, 1.15, 12.1, 0.6), size=26, bold=True)
add_text(s, '要点一\n要点二', (0.6, 2.0, 5.6, 3.6), size=20, bullets=True)
add_picture(s, 'figs/antiwindup.png', (6.5, 1.9, 6.3, 4.4))
add_cite(s, 'Åström & Hägglund, Advanced PID Control, ISA, 2006', prs=prs)
set_notes(s, '讲稿……')
v = duplicate_slide(prs, 3)
add_video_link(v, 'figs/demo_cover.jpg', '视频/演示.mp4', (0.75, 2.1, 6.6, 4.3))
delete_slide(prs, 3)                                               # 删去用完的原页
prs.save('工作目录/稿.pptx')
```

概念图用原生元素画（图式与画法见 `visuals.md` 第三节）：

```python
B, PALE = '0079BA', 'E7F2F9'                                       # 取模板主色及其浅色
add_shape(s, 'round', (0.8, 2.0, 2.6, 1.2), fill=PALE, line=B, text='浏览器', size=20)
add_shape(s, 'round', (4.6, 2.0, 2.6, 1.2), fill=B, line=None, text='Python 服务', size=20, color='FFFFFF', bold=True)
add_icon(s, 'monitor', (0.95, 2.3, 0.55, 0.55), color=B)            # 图标库中的图标名 → 可改色的形状
add_line(s, (3.4, 2.6), (4.6, 2.6), color=B, end='arrow')           # end：None、'arrow'（终点）、'both'
add_line(s, (4.6, 3.0), (3.4, 3.0), color=B, end='arrow', dash=True)  # 虚线：规划中或可选
add_picture(s, 'figs/gen/platform/20261110-1.png', (7.6, 1.6, 5.2, 3.6))
add_label(s, '跟踪控制', (9.6, 2.0, 1.3, 0.36), target=(10.4, 3.1))   # 叠在图上的标签与引线
add_button(s, '▶ 播放录屏', (9.0, 5.8, 2.6, 0.5), '视频/demo.mp4', fill=B)
hide_slide(s)                                                      # 答疑备用页：放映隐藏；逐页 PNG 保留，默认 PDF 不含
```

- 字体默认中文微软雅黑、西文 Times New Roman，每段文字分别写入 latin、ea、cs；模板规定其他字体时，脚本开头调用 `set_fonts(latin=..., ea=...)`。
- 同稿用 `duplicate_slide`，跨稿用 `import_slide(prs, 源页)`：两者保留放映隐藏状态，讲稿按纯文本独立复制；如需保留备注页的富文本格式、附图或自定义布局，复制后须手工恢复。跨稿可传 `notes=False` 跳过讲稿，图片按内容重新登记。
- 改占位符位置用 `set_box(shape, (x, y, w, h))` 一次写全四项。
- 每一版一个生成脚本即可（修订版读上一版 .pptx 增量修改）；渲染、检查、导出讲稿、打包直接调用 `pptx_tool.py`，不另写。页面文字与讲稿放在数据文件（JSON）里，脚本只管版面，改字不动脚本。
- 生成脚本、素材、输出放在同一个工作目录（稿件工作区的 `slides/<场合>-<日期>/`）；先复制用户的模板到工作目录再操作，原件不动。
- 生成、渲染、检查用 `&&` 串成一条命令，前一步失败就停下，检查的永远是本次生成的文件。
- 大段文件内容（生成脚本、长文档）用 Write 工具写入，不放进 shell 的 heredoc；脚本里要写入反斜杠时用 `chr(92)` 构造，避免多层转义。

## 常见问题

| 问题 | 做法 |
|---|---|
| 中文显示成宋体或方框 | 同时写中文字体（a:ea）；`slidekit` 已分设 latin、ea、cs；`audit` 报告字体不符的文字 |
| 模板的标题是文本框不是占位符 | 按模板习惯沿用；`pptx_tool check` 会提示，但不算错误 |
| 改占位符后文字变竖排或跑出页面 | 只改 top 或 height 时其余尺寸仍继承版式；用 `set_box` 一次写全 |
| 复用模板目录页后出现「1. 01」与超大段距 | 原文本框带自动编号与段距；保留底图，删去原文本框，另放文本框写目录 |
| 版式缺少模板的装饰或徽标 | 换用带装饰的版式（如「标题和内容」），只删其中的占位符 |
| 复制页后图片丢失 | 同一文件内用 `duplicate_slide`，跨文件用 `import_slide`；渲染检查 |
| 保存时报重名部件（ppt/media/imageN） | 跨文件直接引用了另一个包的图片部件；改用 `import_slide` 或 `get_or_add_image_part` 重新登记 |
| 文字溢出框外 | python-pptx 不会自动缩字；`audit` 读 PowerPoint 实际排版找出溢出，拆页、删字或加大文本框 |
| 表格撑高压住下方说明 | 行高随文字撑开；`audit` 报告撑高量，下移说明或精简单元格 |
| 删页后文件变大 | 删页只断开关系，媒体仍在包内；需要时在 PowerPoint 中另存一次 |
| 字体在别的电脑上变样 | 用系统自带字体（微软雅黑、Times New Roman）；或在 PowerPoint 中勾选「将字体嵌入文件」 |
| 公式 | matplotlib mathtext 或 LaTeX 渲染成高分辨率 PNG 后插入；先用 paper-figure `figtools.check_mathtext` 预解析全部表达式；放进页面后按实际字号检查 |
| 双向箭头只画出一端 | DrawingML 要求 `a:headEnd` 在 `a:tailEnd` 之前；用 `add_line(..., end='both')`，不手写 XML |
| 带链接的文字变成蓝色、看不清 | 链接挂在文字上会套用超链接配色；用 `add_button`，链接挂在形状上 |
| 保留模板的几页后再加页，保存的文件有重名部件、打不开 | `delete_slide` 已在删页后按顺序重命名各页部件；自行操作 `sldIdLst` 时调用 `prs.part.rename_slide_parts` |
| 截图是空白或带进了桌面上别的窗口 | 按窗口句柄截取（`PIL.ImageGrab.grab(window=hwnd)`）并看图确认；能由软件导出的用导出 |
| 缩略拼图里箭头方向、细线看着不对 | 拼图分辨率低，先看该页的原尺寸渲染图再判断，不凭拼图改稿 |
| 视频 | `add_video_link` 放封面图与相对路径链接，视频放在 .pptx 旁的 `视频/` 目录；交付时课件与视频目录保持同一相对位置，换机后实际点开验证 |

## 检查命令

```
python pptx_tool.py inspect 稿.pptx                         # 结构与各页概况
python pptx_tool.py check   稿.pptx --lang zh --min-font 18  # 字数、显式字号、越界、空占位符、缺标题
python pptx_tool.py audit   稿.pptx [更多.pptx]              # PowerPoint 实际排版：文字溢出、表格撑高；西文与中文字体
python pptx_tool.py render  稿.pptx --sheet --pdf           # 渲染每页 PNG、拼版、导出 PDF
python pptx_tool.py render  稿.pptx --pages 4,12-15 --sheet # 只渲染改动页
python pptx_tool.py reuse   课1.pptx 课2.pptx ...            # 跨页、跨文件的相同或近似图片
python pptx_tool.py diff    旧.pptx 新.pptx --expect 4,12-15 # 逐页比较，区分计划内与计划外变动
python pptx_tool.py notes   稿.pptx --out 讲稿.md            # 导出讲稿并估计时长（隐藏页不计入）
python pptx_tool.py pack    稿.pptx --add 稿.pdf 讲稿.md --out ../交付包_v1.0.zip   # 校验后打包
```

- `check` 只读文件，查显式设置的字号与越界元素。
- `audit` 让 PowerPoint 排版后读文字的实际边界，超出文本框 3 pt 以上的列出；字体核对读取文字片段的显式字体或主题字体（未设置时按正文主题估算），不等同于 PowerPoint 最终显示的字体。`--latin`、`--ea` 改成模板规定的字体。
- `reuse` 用内容哈希找同一文件，用感知哈希找缩放、裁切后的同一张图；只报跨页重复，略去出现在半数以上页面的模板元素。每组是否保留按 `content.md` 第八节逐组判断。
- `pack` 先查每页有没有备注、链接的视频与文件是否存在且位于 .pptx 旁的目录内、包内有无重名部件，全部通过才打包；视频等链接文件自动随包，`--add` 附带 PDF、讲稿、报告。目标 zip 已存在时停下。
- 遮挡、图意不清、缺少视觉主体、照片偏暗或模糊、孤字换行只能看渲染图发现。

## 修订与再生成

- **输出另存新版本**：每轮修订写到新的文件或目录，已交付的文件保持原样；目标路径已存在就停下确认。
- **修订以上一版文件为输入**：读上一版 .pptx，只改涉及的页，其余页原样保留；用户手改过的内容随输入带入新版。
- **整体重新生成时核对变动**：从源脚本重新生成全部页面，或用户说明手改过文件时，用 `diff` 比较上一版与新版；计划外的变动逐页查明，是用户手改的就把改动并回源脚本。
- **只重渲改动页**：修订后 `render --pages` 渲染改动页，逐页看图；交付前完整渲染一次并导出 PDF。交付说明如实写「改动的几页重新渲染，其余页与上一版一致」，不写成全部重新检查。
- **替换图片时连同出处与链接一起换**：页脚图源、点击链接、制作台账与图对应，换图后逐项核对。

## 检查的取舍

检查项只保留能拦住真实问题、看渲染图又难以发现的：文字溢出与字体用 `audit`，重复图用 `reuse`，其余靠逐页看渲染图。生成工具的缺陷在工具中修复，不另加检查兜底。
