# 出图路线

## A　生图模型（展示性材料与图标）

**适用范围**：幻灯片、汇报封面等展示性材料中的概念图、场景图、主视觉——要好看、要有画面感，结构不要求严格。论文图中的设备图标，在出版社与学校允许时也可由此生成（`style-guide.md`「图标」）。

**不适用**：论文、学位论文、开题报告、中期报告、技术报告正文中的整图；数据图、结果图、机理图；结构必须准确的架构图、流程图、数据流图（幻灯片中这类图用页面原生形状画，见 paper-slides `references/visuals.md`；论文中用路线 D）。

**流程**：

1. 把画面描述写成英文文本文件（`figs/gen/<标签>/desc.txt`）。写清：主体是什么、有哪些部件及相对位置、构图与视角、风格（扁平、等轴测、线条插画、写实渲染）、主色（给色值）、背景、哪些区域留空放标签。只描述画面，不写要它表达的结论。
2. 整套材料共用一段风格前缀（`figs/gen/style.txt`）：主色与辅色、背景、风格、线条粗细、光影。同一套幻灯片的图都带上它；样张确认后，把确认的图作为 `--ref` 参考图。
3. 出图：

   ```
   python scripts/imagegen.py status
   python scripts/imagegen.py make --prompt-file figs/gen/<标签>/desc.txt --style-file figs/gen/style.txt \
          --out figs/gen/<标签> --ratio 16:9 --n 3 [--ref 已确认的图.png] [--model 模型名]
   ```

   脚本默认附加「图中不出现任何文字」「白色或浅色背景」与宽高比约束。
4. 逐张看候选图，按第 ⑤ 步检查：有没有凭空多出的部件、畸形的结构、残留的字符；主体是否突出；与要配的内容是否对应。不合适就改描述重出，一般不超过三轮；三轮仍不行，换成原生形状或找现成素材。
   - **对照领域事实逐项查**：场景图里每台设备在做什么、在哪里、朝向哪里，物料、道路、作业面是否符合真实工艺。动手前把该场景的工艺要点写成一张检查单（谁在什么位置、朝哪个方向作业、哪里不应有杂物），每张候选逐条核对；不符合的改描述重出，直到正确为止，不用「大致像」的图。例：作业场景中的设备处在实际作业位置、朝向作业对象，作业面与通道上没有与工艺不符的杂物。各领域的工艺要点见启用模块的「领域事实」。
   - **用视角钉住朝向**：模型常把设备朝向画错，选一个能确定朝向的机位写进描述（如从设备后方仰视，设备尾部朝镜头），比反复强调方向有效。
   - **场景图不要过于干净**：画面过分整洁会显出 AI 感；可加入灰尘、不同颜色的土石、轮迹等真实细节，但不加入与工艺无关的元素。
   - 需要单独的设备图标、抠图素材时，用 `--transparent` 请求透明背景 PNG（有无参考图均发送 `background=transparent` 与 `output_format=png`，接口与模型须支持），不在本地按白色阈值抠图（白色的对象会被一起抠掉）。生成图标时与场景图相反：提示词要求扁平、简化的轮廓（flat, simplified silhouette, minimal detail），不画与本图目的无关的细节；论文用的图标按 `style-guide.md`「图标」核对、记录来源。
5. 选中的图进入页面后，标签用文本框叠加（`slidekit.add_label`、`add_text`），字体字号与全篇一致。
6. 脚本把提示词、服务商名、模型、候选与哈希记入 `figs/gen/<标签>/record.json`；工作记录写明选中的文件。

**图中不带字**：生图模型写中文常出错字，字体也无法与全篇统一，所以一律不让模型写字。确需模型写少量英文时加 `--allow-text`，检查时逐字核对。

**提示词和 `--ref` 指定的参考图会发送到外部服务**：不写未发表的方法细节，不写单位、人员、甲方的名称与信息；需要出现具体对象时用通用说法（写对象的类别，如「a wheeled robot」，不写型号与单位名称）。批量出图前告知用户大致张数。

**密钥与接口地址不公开**（技能目录是公开的代码仓库）：首次部署的 JSON 示例、环境变量优先级与单张试跑命令见 [本技能部署说明](../README.md)。

- 只放在环境变量（`FIGGEN_PROVIDER`、`FIGGEN_API_KEY`、`FIGGEN_MODEL`、`FIGGEN_BASE_URL`）或本机配置文件 `~/.claude/secrets/imagegen.json`，后者在仓库之外。
- 不写进技能文件、项目文件、生成脚本、命令行参数、工作记录与对话回复；脚本的记录与报错中不含密钥和地址。配置文件放在仓库目录内时脚本拒绝运行。
- 已有适配函数 `openai-images`：OpenAI 图像接口格式（官方接口与兼容它的中转服务），配置里写 `provider`、`api_key`、`model`、`base_url` 四项；宽高比按下列映射换算成请求尺寸 `size`，带 `--ref` 时走 edits 接口（两种调用均已实测，单张约 40—50 秒；接口繁忙时脚本自动重试两次）。模型可用 `--model` 或环境变量 `FIGGEN_MODEL` 临时切换：`gpt-image-2.6-flare` 面向快速迭代，`gpt-image-2.6-sunburst` 面向细节较多的画面，两者官方定价相同；试风格、出候选用前者，定稿的封面与主视觉可换后者再出一轮。
- `--ratio` 与请求尺寸（像素）：16:9 → 2048x1152，4:3 → 1536x1152，3:2 → 1536x1024，1:1 → 1024x1024，21:9 → 2352x1008，3:4 → 1152x1536，9:16 → 1152x2048。
- 新增或更换服务商：在 `imagegen.py` 的 `PROVIDERS` 中加一个适配函数（签名见脚本注释），先读该服务商的官方文档确认宽高比、参考图与返回格式的写法，再用一条通用提示词实测。适配函数里只写调用方法，不写任何密钥、账号与私有地址。

**服务商未登记或缺少必填配置时**：`make` 把拼好的提示词写到 `<out>/prompt.txt` 并以返回码 2 退出。把提示词交给用户，由用户在自选的模型中出图后放回该目录，其余步骤照常；用户说明所用模型，记入工作记录。

## B　matplotlib

- 数据从文件读取；脚本与数据、输出放在稿件工作区的 `figures/drafts/<标签>/`。
- 输出 PDF 或 SVG，用 `scripts/figtools.py` 的 `save_cropped(fig, stem)` 按着色像素裁剪、四周统一 1.5 pt（`bbox_inches='tight'` 会保留不可见元素，留白不均）；按目标宽度设 `figsize`（IEEE 单栏 3.5 in、通栏 7.16 in，或按模板版心）。
- 字体：脚本开头调用 `figtools.use_fonts()`，文字与数学都取 Times New Roman（`mathtext.fontset='custom'`，`'stix'` 会嵌入 STIX 字体，与正文不一致），`axes.unicode_minus=True`，`pdf.fonttype=42`、`svg.fonttype='none'`；中文图（论文与幻灯片用图）用 `use_fonts(cjk='SimSun')`，中文为宋体；模板另有规定的按模板传入。论文图字号比正文小一号。
- 公式：画图前用 `figtools.check_mathtext([...])` 预解析全部数学字符串。mathtext 要求 `\mathsf{T}`、`\mathcal{O}` 带花括号，用 `\wedge` 而非 `\land`，不支持 `\begin{array}` 等环境（分行写或拆成几张图）。含 `$…$` 的字符串整串由 mathtext 排版，其中的中文取不到宋体：中文与公式分成相邻的两个文字对象（如轴标签写中文、旁边另放 `$t$ (s)`），或变量写成正体普通文字。脚本里批量生成公式字符串时用原始字符串（`r'...'`）。
- 图例放在坐标区外时用 `legend_below(fig, axes, ...)`，在布局定稿（`subplots_adjust`）之后调用。
- 坐标轴：布局定稿后对每个数值轴调用 `figtools.tight_axis(ax, 'x')`、`tight_axis(ax, 'y', lo=0)`，自动取两端带数字、最贴近数据的刻度；取有限几个值的轴传 `ticks=[2, 3, 4, 5, 6]`。不手写 `set_xlim(0, 214)`、`set_ylim(0, m * 1.1)` 这类范围。
- 保存前运行 `check_axes(fig)`（两端没有数字的轴，含局部放大图），有报出的改到零；再运行 `report_overlaps(fig)` 筛查文字重叠与图例压线，再看 PNG 逐项核对 `figure-checklist.md`；`python figtools.py check fig.pdf` 核对嵌入字体与留白。轴范围与刻度见 `plots.md`。
- 中文标签：字体列表把 Times New Roman 放在前、中文字体放在后（`use_fonts` 即如此），西文、数字与负号取 Times New Roman，汉字回退到中文字体；数学用 mathtext 或 `usetex`，与正文公式风格一致。

## C　MATLAB（命令行运行）

- 适合数据与仿真结果本来就在 MATLAB 中的情形。运行前征得用户同意。
- 运行：在脚本所在目录执行 `matlab -batch "脚本名"`（不带 `.m`；启动约一两分钟），脚本自己完成作图与导出，不依赖图形界面。
- 图窗按目标宽度设定（`'Units','inches','Position',[1 1 3.5 2.2]`），1:1 出图，避免导出后缩放导致字号失控；导出用 `exportgraphics(fig, 'x.pdf', 'ContentType', 'vector')`，四周留白已在 2 pt 以内，不必再裁。
- 字体：`set(groot, 'defaultAxesFontName', 'Times New Roman', 'defaultTextFontName', 'Times New Roman')`。
- 中文图：在默认的 TeX 解释器下用 `\fontname{SimSun}时间\fontname{Times New Roman}/s` 分段切换，导出的 PDF 只嵌入宋体与 Times New Roman。
- 坐标轴：先定刻度再定范围，两者用同一组数，如 `t = 0:20:220; xticks(t); xlim(t([1 end]))`；边界上的标记不被裁掉用 `set(ax, 'Clipping', 'off')`。
- 公式与变量用 TeX 解释器（`\it v\rm_0`）；`'Interpreter','latex'` 会嵌入 Computer Modern 字体，与正文字体不一致，要求全图 Times New Roman 时不用。
- 导出后照常用 `figtools.py check` 核对嵌入字体与留白，看 PNG 逐项核对 `figure-checklist.md`。

## D　TikZ（正文中的示意图首选）

- 优点：矢量、字体与正文完全一致、改字只改代码、可纳入版本管理。
- 做法：单独的 `.tex` 文件，放在 `figures/drafts/<标签>/`，用 `\input` 或 `standalone` 编译后 `\includegraphics`；节点样式集中定义（`\tikzset`），全书共用一套样式。
- 迭代：编译 → 把该页渲染成 PNG → 看图检查 → 修改；检查项同第 ⑤ 步。
- 常用库：`positioning`、`arrows.meta`、`fit`、`backgrounds`、`calc`；状态机用 `automata`。
- 英文稿字体：pdflatex 下 newtx 等宏包嵌入的是 TeX Gyre Termes 与 CM 符号，不是 Times New Roman。要求 Times New Roman 时用 xelatex：`\usepackage{mathspec}`、`\setmainfont{Times New Roman}`、`\setmathsfont(Digits,Latin)[Numbers=Lining]{Times New Roman}`、`\setmathrm{Times New Roman}`；`<`、`=`、`≥` 与上标 `+` 用文本模式取自正文字体（如 `\newcommand{\tlt}{\mathrel{\text{<}}}`）。用 `figtools.py check` 核对嵌入字体。
- `standalone` 设 `border=1.5pt`，与 matplotlib 图的外边距一致。
- 边上的条件标注离开箭头至少 2 pt（`above=2.5pt`、`below=2pt`）。
- 中文图的常见问题：
  - 对齐方式用 `align=flush left`／`flush center`，不用 `left`／`center`，否则中文字距会被均匀拉开；
  - 并排的框高度不一时，下一行的框接在较低者之下（`(a.south west |- b.south)`），不要只按左边的框定位；
  - 框角放标签（如「创新点一」）时，正文末尾空一行（`\\[-2pt]\mbox{}`），否则标签压住末行；
  - `fit` 容器的内边距之和要小于列间距，否则相邻容器重叠；
  - 标题条手动断行，不让自动折行拆开词组；
  - 小标题里不放带括号的英文缩写，缩写移到正文行。
- 图标：SVG 图标先转为 PDF，再在节点中 `\includegraphics`；颜色在 SVG 中改好，与图中的配色含义一致。来源与用法见 `style-guide.md`「图标」。
- 布局先定连线：哪两块之间有接口，就让它们相邻或上下对齐；动手前确认箭头不需要横穿第三个框。
- 用 Python 脚本批量替换 TikZ 源码时，把脚本写成文件再运行；不要用 shell 的 heredoc 传入，`\\` 会被吞掉。

## E　Origin（通过 originpro）

- 适合统计图与拟合图，数据和分析已在 Origin 工程（.opju）中，或合作方、期刊要求用 Origin 的情形。需要本机装有 Origin 2021 及以上版本且已授权，Python 环境中 `pip install originpro`（会带上 OriginExt）。
- 做法与路线 B 相同：Python 脚本、数据（CSV）与图模板（.otpu，可选）放在 `figures/drafts/<标签>/`；脚本经 originpro 在后台启动 Origin，导入数据、作图、导出，再退出 Origin。改图就改脚本重跑，不在 Origin 界面里手改后另存。
- `scripts/origintools.py` 提供：
  - `origin_session()`：启动 Origin，出错时也保证退出，不留后台进程；
  - `style_graph(gl, width_in=..., gp=gp)`：刻度、轴标题、图例统一用 Times New Roman，按图在最终版面中的宽度换算字号与线宽（Origin 字号相对其页面尺寸）；
  - `place_legend(gl, x, y)`：按坐标区比例放置图例、去掉边框；
  - `export(gp, stem, formats=('pdf', 'png'))`：导出并按着色像素裁剪，四周统一 1.5 pt，与路线 B 一致；PowerPoint 需要时可另导 `emf`（不裁剪）。
- 字体：文字对象用 Times New Roman 作基础字体，中文经 Windows 字体链接取宋体，即中文图通行的宋体加 Times New Roman。通过 originpro 设置的文字中，`\f:` 换字体转义不生效，一个标签只用一种基础字体。导出 PDF 的字体表里，宋体字形可能记在基础字体名下，以渲染图判断字形。
- 文字标记用 Origin 富文本：`\i(t)` 斜体、`\+(2)` 上标、`\-(k)` 下标。坐标范围与刻度用 `gl.set_xlim(起, 止, 步长)`，起、止取首尾刻度，且（止 − 起）能被步长整除，按 `figure-checklist.md` 第一节选。
- Origin 一次只处理一个任务，脚本串行运行。导出后照常用 `figtools.py check` 核对留白，看 PNG 逐项核对 `figure-checklist.md`。

## F　PowerPoint 原生形状（流程图、架构图）

- 适合流程图、架构图、技术路线图，以及作者之后要在 PowerPoint 里手改的图。成图是矢量 PDF，字体可控，改动方便；公式多、要与正文字体逐字一致的图仍首选路线 D。
- 做法：新建演示文稿，把页面尺寸设为成图尺寸（如 IEEE 通栏 7.16 in 宽，高度按内容），用 paper-slides 的 `slidekit` 画：

  ```python
  import sys; sys.path.insert(0, r'<skills>/paper-slides/scripts')
  from pptx import Presentation
  from pptx.util import Inches
  from slidekit import add_shape, add_line, add_text, set_fonts

  set_fonts(latin='Times New Roman', ea='SimSun')        # 英文图 Times New Roman，中文图加宋体
  prs = Presentation(); prs.slide_width, prs.slide_height = Inches(7.16), Inches(2.0)
  s = prs.slides.add_slide(prs.slide_layouts[6])
  add_shape(s, 'round', (0.15, 0.35, 1.45, 0.6), fill='EAF1F8', line='2E5E8C', width=0.75, text='Input module', size=8)
  add_line(s, (1.6, 0.65), (1.95, 0.65), color='222222', width=0.75, end='arrow')
  prs.save('figures/drafts/<标签>/flow.pptx')
  ```

- 导出：`python <skills>/paper-slides/scripts/pptx_tool.py render flow.pptx --out out --pdf` 得到矢量 PDF 与预览 PNG，再 `python scripts/figtools.py crop out/flow.pdf` 按内容裁到四周 1.5 pt。
- 图标：通用图标用 `slidekit` 的 `add_icon`（图标名取自 `icons/lucide/`，可改色）；领域图标用 `add_picture` 插入透明背景 PNG，按成品尺寸不低于 300 dpi。来源与用法见 `style-guide.md`「图标」。
- 字号按成图尺寸 1:1 设定，比正文小一号（10 pt 正文用 8—9 pt）；线宽 0.5—1 pt。画法与连线语义同第 ② 步的图面描述，五种常用图式见 paper-slides `references/visuals.md` 第三节。
- 实测（2026-11-11）：导出的 PDF 为矢量，只嵌入宋体与 Times New Roman。变量的斜体、上下标在文本框里不好排，含公式的标签改用路线 D，或把公式留在图注与正文。
- 作者自己用 PowerPoint、Visio 画的图同样处理：导出整页 PDF 后用 `figtools.py crop` 裁边，`figtools.py check` 核对嵌入字体。

## 尺寸与字号

- 科研绘图（流程图、示意图、数据图）以矢量格式为准；需要位图时按成品尺寸不低于 300 dpi，期刊要求更高的从期刊。生图模型出的示意图按路线 A 的宽高比请求相应尺寸，只用于展示性材料。
- 先定目标宽度，再按 1:1 绘制，避免缩放；图中最小字号不小于正文字号的约 80%。期刊的栏宽、字号、分辨率、格式与字体见 `journal-specs.md`；幻灯片图的尺寸与字号按 paper-slides `design.md`「图件」。
- 灰度检查：`python -c "import pymupdf,sys; d=pymupdf.open(sys.argv[1]); d[0].get_pixmap(dpi=200, colorspace=pymupdf.csGRAY).save(sys.argv[2])" fig.pdf gray.png`，看灰度图中各类别是否仍可区分。
- 同一稿件所有图的字体、字号、线宽、配色保持一致。

## 记录

每张图的工作记录写明：路线、源文件位置、所用范例、轮次与每轮修改要点、最终文件。
