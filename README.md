# 科研论文技能集（research-paper-skills）

一套为 Claude Code 编写的科研技能，目标只有一个：**帮作者写出一篇好论文**。问题真实、主线清楚、创新成立，论断都有证据，实验支撑结论，术语、符号与表达专业，图表正确且美观，符合目标期刊或学校的规范。

五个技能覆盖科研写作的全过程：文献调研给依据，论文写作出正文，学术评审查问题，学术插图出图，学术幻灯片用于开题、中期、答辩与会议汇报。中英文稿件均适用，期刊论文、学位论文、开题报告、中期报告、基金申请书都能用；技术培训课件、项目交流材料与技术报告可以兼做。

核心规则对各研究方向通用；只在某个应用领域或某类方法中成立的知识，写成可插拔的**模块**。仓库自带作者所在方向的五个模块（矿山、自动驾驶、规划与控制、多智能体协同、学习方法），换一个方向的用户，可以只用核心规则，或按「增加新领域或新方法」写自己的模块。

- 版本：v1.3.1（2026-12-30）
- 许可：MIT（见「许可与致谢」）

## 目录

- [五个技能一览](#五个技能一览)
- [快速开始](#快速开始)
- [各技能说明](#各技能说明)
- [组合使用](#组合使用)
- [配置说明](#配置说明)
- [增加新领域或新方法](#增加新领域或新方法)
- [扩展核心规则与脚本](#扩展核心规则与脚本)
- [依赖](#依赖)
- [隐私与安全](#隐私与安全)
- [许可与致谢](#许可与致谢)

## 五个技能一览

| 技能 | 能做什么 | 典型请求 |
|---|---|---|
| [`lit-research`](lit-research/SKILL.md) 文献调研 | 立项、检索、引文追踪、筛选、书目核实（Crossref）、合法获取全文、精读取证、综合成报告、经批准后入库 | 「补找支撑这句话的文献」「找和本课题重合的工作」「核查参考文献书目」 |
| [`paper-writing`](paper-writing/SKILL.md) 论文写作 | 建立与维护稿件工作区；与作者讨论主线与创新点；列提纲、起草、改写、精简、润色；核对术语、符号、引文与数字；选刊、投稿准备、投稿信与审稿回复 | 「开始一篇新论文」「讨论一下主线和贡献」「改写引言第二段」「压到 10 页」「写审稿回复」 |
| [`paper-critique`](paper-critique/SKILL.md) 学术评审 | 以审稿人、答辩评委或导师的视角审内容与形式；多审稿人审稿组；投稿前编辑初审；复查上一轮意见是否改到正文。只出意见，不改稿 | 「按 T-ITS 审稿人审一遍」「查格式问题」「复查上轮意见改了没有」 |
| [`paper-figure`](paper-figure/SKILL.md) 学术插图 | 方法示意图、流程图、架构图、技术路线图、场景图与统计图：检索—规划—风格—出图—检查五步；论文图用代码绘制，幻灯片概念图与论文图标可由生图模型生成；维护参考图库 | 「画方法框架图」「这张图的图例和坐标轴改一下」「给封面出一张概念图」 |
| [`paper-slides`](paper-slides/SKILL.md) 学术幻灯片 | 开题、中期、答辩、学术会议、组会与项目汇报的 PowerPoint：确认场合与模板，出页面计划，在模板上生成，本机渲染检查，配可照读的讲稿与答疑备用页 | 「做开题答辩 PPT」「把论文改成 15 分钟会议报告」「做组会汇报」 |

共同原则：

- **不编造**：文献、数据、审稿意见、数值一律以真实来源为准；没读到全文的文献，不写全文才有的内容。
- **写审分离**：重要文字与核心图件定稿前，交给没参与写作的子代理独立检查，主代理逐条核实后再采纳。
- **先有要求再检查**：每一项检查在前面的步骤里都有对应的要求；设计与检查共用一份清单。
- **脚本只作提示**：检查脚本给出候选位置，最终由人或模型结合上下文判断；脚本查询失败或文件没读全时，如实报告，不报成通过。
- **先征得同意**：调用浏览器等外部工具，启动 MATLAB、Origin，提交 Git，重跑实验之前，都先问用户。

每个技能的 `SKILL.md` 开头有一节「初衷」，是作者定下的核心要求；修改技能时保留它的原意。

## 快速开始

### 1　安装

把本仓库克隆到 Claude Code 的技能目录 `~/.claude/skills/`（Windows 为 `C:\Users\<用户名>\.claude\skills\`），新开会话后自动识别各技能：

```
git clone https://github.com/YANGXI0528/research-paper-skills.git ~/.claude/skills
```

技能目录里已有其他技能时，可以把本仓库放在别处，再把五个技能目录逐个链接到 `~/.claude/skills/` 下。**`config/` 与 `packs/` 也要一并链接**，技能才能读到配置与模块。Windows 需开启「开发人员模式」后用 `mklink /D` 建链接；用 CC Switch 管理技能时，它会自动链接技能目录，`config/`、`packs/` 仍需手动链接。

### 2　建 Python 环境

各技能的脚本在同一个 conda 环境里运行，默认名为 `env_paper_tools`：

```
conda create -n env_paper_tools python=3.11
conda activate env_paper_tools
python -m pip install pymupdf numpy matplotlib requests python-pptx pillow pypdfium2
```

用 PowerPoint 渲染幻灯片、用 Origin 出图时另需 `pywin32`、`originpro`，见「依赖」。只用部分功能的，按[出图路线依赖表](paper-figure/README.md)装需要的即可。

### 3　填写配置

```
cp config/profile.example.md config/profile.md
```

打开 `config/profile.md`，至少填写参考图库目录、Python 环境名和启用的模块，字段含义见「配置说明」。`profile.md` 含本机路径，已被 `.gitignore` 排除，不会入库。

### 4　确认装好

```
conda run -n env_paper_tools python -I ~/.claude/skills/paper-critique/scripts/manuscript_check.py --help
```

能打印用法，说明环境可用。再新开一个 Claude Code 会话，说「开始一篇新论文」，应当触发 paper-writing，先检查或建立稿件工作区。

### 5　第一次使用

- **新稿件**：「开始一篇新论文，题目是……，目标期刊……」。paper-writing 会建立工作区，和你讨论主线、创新点与规模预算。
- **已有稿件**：「审一下这篇稿子的方法和实验」。paper-critique 会先确认文体、阶段与评审方式，再出分级意见。
- **画图**：「给第三章画一张方法框架图」。paper-figure 先写工作记录与图面描述，再出图、逐轮检查。
- **汇报**：「做一个 15 分钟的中期检查 PPT」。paper-slides 先问清场合、时长、语言与模板，出页面计划，经你确认后再制作。

## 各技能说明

### lit-research：文献调研

流程：**立项**（调研问题、服务的论断、边界与预期产出，交用户确认）→ **检索**（关键词表、检索式、种子文献的前后向引文追踪，记入检索日志）→ **筛选**（题名、摘要，候选表写明纳入或排除理由）→ **书目核实**（DOI 以 Crossref 为准）→ **获取全文**（只走合法途径，必要时给出向作者索取的邮件）→ **精读取证**（三遍阅读，记录页码与原句）→ **综合**（证据矩阵、研究空缺六类型、综述按方法、理论、领域分层，成报告）→ **入库**（经用户批准后写入文献库与书目）。

与本课题高度重合的工作逐篇写重合处与差异，并写本课题仍可主张的推进；有先例不等于没有创新。

| 文件 | 用途 |
|---|---|
| `scripts/crossref_lookup.py` | `<DOI>` 查元数据、更新通知与 BibTeX；`<题名或关键词> [--author 姓] [--year 年] [--abstract]` 列候选；`--bib refs.bib [--missing-doi]` 批量核查书目，区分「查到撤稿或更正通知」「未查到」「查询失败、未核实」 |
| `assets/` | 检索日志、候选表、证据矩阵、报告提纲模板 |
| `references/` | 检索与引文追踪、全文获取、精读与取证、研究空缺与综合 |

### paper-writing：论文写作

- **稿件工作区**：`init_workspace.py` 建立 `docs/`（storyline 主线、glossary 术语表、notation 符号表、evidence 依据台账、reviews 意见台账、todo、changelog、submission 投稿台账）、`figures/README.md`（图件登记）、`references/`（文献库说明），并把模板 `assets/workspace/CLAUDE.template.md` 复制为项目根目录的 `CLAUDE.md`。五个技能共用这个工作区，按同一套标准读写，前后口径一致。
- **主线与创新点**（`references/mainline.md`）：动笔前与作者讨论，定下工程问题、核心卖点、贡献主次、证据、最接近的对照工作、领域定位与规模预算，写入 storyline。定方法与实验方案时，把启用模块的审稿清单当作设计清单。
- **写作流程**：写前读主线、术语与符号；实质改写先给段落约定（功能、论点、证据、展开、衔接、省略），经作者同意后落稿；改动分 A—D 级控制影响面。
- **文体**（`references/genres.md`）：期刊论文、学位论文、开题报告、中期报告、申请书各节的读者功能与常见缺陷；学位论文与期刊论文的差别。
- **呈现规则**（`references/presentation.md`）：主线优先、细节从简；陈述句，不写防御性表述；每句承担信息功能；不留纠错痕迹；展示优势，局限集中写在讨论；实验不写成技术报告；理论用参数、实验用数字。
- **术语查证**（`references/terminology.md`）：新术语按标准、领域文献、术语在线、本文定义的顺序查证，记入术语表「来源」列。
- **交付前核对**：术语、符号、数字、引文、格式与模板逐项核对，运行 `manuscript_check.py` 与 `library.py`。
- **投稿准备**（`references/submission.md`）：收稿范围、格式、语言、作者信息、AI 使用声明（IEEE、Elsevier、Springer Nature、MDPI、SAGE）、文献时效与自引、文字重合自检、可拓展性、投稿信、选刊。

| 文件 | 用途 |
|---|---|
| `scripts/init_workspace.py` | `<源文件目录> [--repo 仓库根] [--dry-run]`：建立工作区，只补缺失的文件，不覆盖已有内容 |
| `scripts/audit_workspace.py` | `<源文件目录> [--repo 仓库根]`：只读，报告工作区齐全、缺失或部分存在 |
| `scripts/library.py` | `check` 检查文献库说明与正文引用是否一致；`refresh` 重建引用位置与索引；递归读取子 `.aux`，被引篇数骤减时不覆盖索引 |
| `scripts/pdf_diff.py` | `old.pdf new.pdf out.pdf [--baseline 说明]`：在新版 PDF 上标注改动（新增、改写高亮，删除批注），覆盖前备份作者已加的批注；中文按词块比对 |
| `scripts/clean_tex.py` | `<主文件.tex> --out <空目录> [--zip] [--also 自写.sty]`：生成 LaTeX 上传包，只收编译用到的文件，删去注释、注释掉的旧文字与书目条目外的内容，保留排版用的 `%`；编译后逐页核对版面与清理前一致才打包，原稿不改 |
| `references/` | 工作区、主线、文体、段落与论证、论断与证据、呈现、中英文行文、术语查证、投稿、改动控制、审稿回复 |
| `assets/workspace/` | 工作区模板，含项目 `CLAUDE.template.md` 与投稿台账 |
| `assets/cover-letter/` | 投稿信 LaTeX 模板 |

### paper-critique：学术评审

- **内容评审**：按文体与阶段的标准，审立意、问题、方法、证据、论断。领域与方法的审查要点由启用的模块提供；通用模块覆盖文献定位、符号与公式、仿真实验。
- **形式审查**：符号与术语体系、定义与缩写、交叉引用、引用体例与文献著录、与写作格式说明及模板的匹配（页面、页眉页脚、分页）、表达。写作格式说明与模板冲突时，以写作格式说明为准。
- **意见格式**：重大意见（影响主线或根基，通常不超过 5 条）、次要内容意见、编辑汇总三层；明确错误、有依据的效果问题、可选偏好分开写；每条给位置、短引文、依据、严重度与处理方向。
- **审稿组**：期刊编辑、领域专家、方法审稿人、学术编辑、格式审查五类审稿人由子代理分头评审，主代理回原文逐条核实后汇总；学位论文、开题与中期报告换成模拟评委。
- **编辑初审**（`references/desk-check.md`）：投稿前按编辑常见的退稿理由逐项核对。
- **跨轮复查**：逐条对照当前文本，标为已解决、部分解决、未解决、回退、新问题或无法核实。

| 文件 | 用途 |
|---|---|
| `scripts/manuscript_check.py` | `<主文件.tex> --terms glossary.md --notation notation.md --bib refs.bib [--log 主文件.log] [--pdf 主文件.pdf]`：先定义后使用、一符一义、孤儿符号与术语、缩写、交叉引用、书目一致、版式与表达候选；`--refs-profile` 给出文献年份分布与自引；递归展开 `\input`，指定的材料缺失时写明未检查 |
| `scripts/similarity_check.py` | `<稿件> --library <文献库目录> [--against 旧稿 ...]`：本地比对稿件与文献全文、旧稿，列出两侧都连续的长片段重合；不上传，不模拟查重总分 |
| `references/` | 评审标准、形式清单、编辑初审、跨轮复查、审稿组、独立审查、通用模块 |
| `assets/review-template.md` | 评审意见模板 |

### paper-figure：学术插图

- **五步流程**（改编自 PaperBanana）：① 从参考图库检索范例 → ② 写逐元素的图面描述、连线语义表、元素出处表 → ③ 按风格指南润色 → ④ 出图 → ⑤ 对照原文与检查清单逐轮检查；核心图定稿前独立检查。
- **六条出图路线**：A 生图模型（幻灯片的概念图与场景图；论文图中的设备图标在出版社与学校允许时可用；图中不带字）；B matplotlib；C MATLAB；D TikZ（论文示意图首选）；E Origin；F PowerPoint 原生形状。
- **论文图与幻灯片图分开**：两者共用流程、路线与正确性标准；尺寸、字号、密度、风格与存放按用途分别执行，幻灯片图的标准在 paper-slides。
- **设计要求**：图是论文的门面，期刊论文与学位论文同一质量要求；全文同一色系；论文图信息密集、不松散；每张图明确视觉重心，辅助元素从简；多用图标表达概念，图标的来源、许可与记录见 `references/style-guide.md`「图标」。
- **设计与检查清单**（`references/figure-checklist.md`）：规划时照此设计，渲染后照此检查。
- **期刊规格**（`references/journal-specs.md`）：IEEE、Elsevier、Springer、Taylor & Francis、SAGE、Wiley、MDPI 的栏宽、字号、字体、线宽、格式与分辨率。
- **首次部署**：先看[按路线准备软件与生图接口](paper-figure/README.md)。只用生图接口不需要 MATLAB、Origin 或 PowerPoint；只用本地软件画图不需要生图接口。

| 文件 | 用途 |
|---|---|
| `scripts/figtools.py` | matplotlib 辅助（字体、公式预解析、按内容裁剪保存、图例位置、坐标轴两端取整齐刻度与检查、重叠筛查）；`check fig.pdf` 列字体（区分已嵌入与仅引用）与四周留白，`crop fig.pdf` 裁剪单页 PDF |
| `scripts/figlib.py` | 参考图库：`add` 从 PDF 按图题抽图并去重，`list` 筛选，`tag` 标注，`sheet` 缩略图拼版，`stats` 统计 |
| `scripts/imagegen.py` | 生图：`status` 查看接口配置；`make` 拼提示词、出候选图、写 `record.json`；未配置接口时只写出提示词 |
| `scripts/origintools.py` | Origin 辅助：启动并保证退出、按成品尺寸设字体字号与线宽、图例定位、导出并裁剪 |
| `references/` | 五步指令（`steps.md`）、风格指南、图库、出图路线、统计图、设计与检查清单、期刊规格 |
| `assets/figure-brief.md` | 单张图的工作记录模板 |

### paper-slides：学术幻灯片

- 先确认场合、时长、语言与模板，分析模板后出页面计划；篇幅大的先做样张，确认后批量制作。
- 以论证为主线写结论式标题；一页一个视觉主体、一份证据；论文图按幻灯片尺寸重画；工程内容配实物与现场照片；页脚只引可检索的公开来源。
- 概念图用页面原生形状、连线与开源图标绘制；封面与场景类主视觉可由生图模型出图，标签用文本框叠加。
- 讲稿写进备注，写成可以照读的口语；准备答疑备用页。
- 在用户模板上用 python-pptx 生成，本机 PowerPoint 渲染逐页检查；反馈记入台账集中修改，修订另存新版本。

| 文件 | 用途 |
|---|---|
| `scripts/pptx_tool.py` | `inspect` 分析模板；`render` 用本机 PowerPoint 导出 PNG／PDF；`check` 查字号、越界与空占位符；`audit` 查实际排版的文字溢出与字体；`reuse` 找重复图；`diff` 逐页比较两版（含隐藏状态与链接）；`notes` 导出讲稿并估算时长；`pack` 校验后打交付包 |
| `scripts/slidekit.py` | 生成脚本的常用操作：打开模板、加页、复制页（保留隐藏状态与讲稿）、设文字、插图、画形状与连线、SVG 图标转形状、标签、按钮、视频链接、讲稿 |
| `references/` | 场合与时长、内容组织、版面设计、视觉主体与概念图、实物与现场照片、工具链与修订 |
| `assets/` | 页面计划、反馈台账、制作台账模板 |

模板只支持 `.pptx`；收到 `.potx` 先用 PowerPoint 另存为 `.pptx`。

## 组合使用

```
lit-research ──文献与依据──▶ paper-writing ──候选文字──▶ paper-critique（独立审查／评审）
      ▲                         │   ▲                          │
      └──补证据的需求─────────┘   └────────意见台账──────────┘
                                │
                  图件需求 ─────┼─────▶ paper-figure ──定稿图──▶ 正文 / paper-slides
                                │
                  答辩汇报 ─────┴─────▶ paper-slides（复用工作区的主线、图件与术语）
```

| 场景 | 组合 |
|---|---|
| 开始一篇新稿件 | paper-writing 建工作区、写主线 → lit-research 补文献与对照工作 → paper-writing 列提纲、逐节起草 |
| 写或改某一节 | paper-writing 写前读主线、术语与符号 → 起草 → paper-critique 独立审查（实质改动） → 作者同意后落稿 |
| 某个论断缺依据 | paper-writing 在依据台账标待核 → lit-research 检索、取证 → 写回文献库说明与依据台账 |
| 画图或改图 | paper-figure 五步流程；术语与符号取自工作区；核心图交独立检查；登记到 `figures/README.md` |
| 投稿前定稿 | paper-critique 整稿评审 + `manuscript_check.py` → paper-writing 按意见修改 → paper-figure 过一遍全部图件 → 跨轮复查 → paper-writing 投稿准备 + paper-critique 编辑初审 |
| 收到审稿意见 | paper-critique 逐条分析意见 → lit-research 补证据（需要时）→ paper-writing 改稿并写审稿回复 |
| 开题、中期、答辩或会议报告 | paper-slides 确认场合与模板 → 复用工作区主线与 paper-figure 的图（按幻灯片尺寸重画）→ 渲染检查 |

## 配置说明

与个人和本机有关的设置集中在 `config/profile.md`，不写进技能文件。各技能开始工作时读取它；没有该文件时按通用规则工作，并提示配置。

| 部分 | 字段 | 用途 |
|---|---|---|
| 本机 | `figure_library` | 参考图库目录，paper-figure 检索范例、paper-slides 取图标时用；也可用环境变量 `FIGLIB` |
| 本机 | `icon_library` | 通用图标库目录；留空时用 `<figure_library>/icons/lucide`；也可用环境变量 `ICONLIB` |
| 本机 | `python_env` | 运行各技能脚本的 conda 环境名 |
| 本机 | 本机软件、浏览器检索 | 有哪些软件、浏览器检索是否配好，技能据此选择出图路线和检索方式 |
| 研究方向 | 研究方向、启用的模块 | 启用 `packs/` 下的哪些模块 |
| 写作 | 常用语言、常投期刊与出版社、学位论文 | 选刊、图件规格、格式核对的默认依据 |

本机一节的三个字段写在 `ini` 代码块里，格式为「键 = 值」，脚本只读取这个代码块；环境变量优先于这里的设置。

优先级：项目工作区的 `CLAUDE.md` > 启用的模块 > 技能的核心规则。某篇稿件的目标期刊、字体、配色、锁定口径，写在该稿件的 `CLAUDE.md` 里。

## 增加新领域或新方法

### 模块是什么

只在某个应用领域或某类方法中成立的知识与经验，写成模块，放在 `packs/<模块名>/`，在 `profile.md` 的「启用的模块」里启用。模块分两类：

| 类型 | 写什么 | 仓库自带 |
|---|---|---|
| 应用领域 | 研究对象与场景：设备、工艺、典型场景、行业标准与术语 | `mining`（矿山）、`autonomous-driving`（自动驾驶） |
| 方法 | 方法族的问题设定、性质、评价与常见缺陷 | `planning-control`（规划与控制）、`multi-agent`（多智能体协同）、`learning`（学习方法） |

一篇稿件通常同时启用应用领域模块与方法模块；审稿组的领域专家按应用领域模块审，方法审稿人按方法模块审。

### 模块怎样被读取

各技能在固定的步骤读取模块中对应的小节，这些步骤叫「接口」。接口以各技能 `SKILL.md` 的「配置与模块」一节为准，下表是汇总。几个技能都要用到的领域事实（工艺、设备、规程）写在模块的 `facts.md`，各技能共用，不重复写（例：`packs/mining/facts.md`）。

| 技能 | 模块文件 | 接口小节 |
|---|---|---|
| lit-research | `lit-research.md` | 「检索」「例子」 |
| paper-writing | `paper-writing.md` | 「术语来源」「论断与证据」「例子」 |
| paper-critique | `paper-critique.md` | 「内容审查」「例子」 |
| paper-figure | `paper-figure.md` | 「图库标签」「领域风格」「图标」「领域事实」「例子」 |
| paper-slides | `paper-slides.md` | 「照片配图」「例子」 |

模块文件的二级标题必须与接口小节同名，技能才读得到；用不到的文件和小节不建。「例子」一节放核心规则的领域例子，每条注明对应的核心文件与规则。

### 新建一个模块

以计算机视觉方向为例：

1. 建目录 `packs/computer-vision/`，写 `README.md`：中文名称、类型（应用领域或方法）、范围、与相邻模块的分界。
2. 按需建技能文件，先放最有把握的内容，比如：

   ```markdown
   # 计算机视觉：审稿

   ## 内容审查

   ### 数据与评测
   - 训练集与测试集是否来自不同场景，有无同源图像泄漏到测试集。
   - 指标与基准的版本、划分方式是否与对比方法一致。
   ```

   `paper-figure.md` 可以写「图库标签」（如检测、分割、三维重建）与「领域风格」，`paper-writing.md` 可以写本领域的「术语来源」。
3. 在 `config/profile.md` 的「启用的模块」里加上 `computer-vision`。

可以参考仓库自带的五个模块，它们的结构说明见 [`packs/README.md`](packs/README.md)。

### 新经验放在哪里

先判断这条知识或经验是否只在某个领域或某类方法中成立：

- 是：写进对应模块，核心不改。领域事实进 `facts.md`，写作、审稿、画图的经验进对应技能文件的对应小节。
- 否，跨领域通用：改核心规则。
- 拿不准：先放模块；在其他领域也验证成立后，再提到核心。

只有两种情况必须改核心：某一步需要领域知识却还没有接口，在该技能的「配置与模块」中加一个接口；新增工具与脚本。模块可以补充、细化核心规则；要推翻某条核心规则，须在模块中写明「覆盖：<技能> <文件> <规则>」及理由。

## 扩展核心规则与脚本

修改核心规则时守住这几条，避免技能之间越改越乱：

- **同一条规则只写一处**，其他地方引用它。写作的标准是审稿检查的依据，审稿技能引用写作技能的文件，不另写一份。
- **先有要求再检查**：新增检查项时，在产出这项内容的步骤里加上对应的要求；新增要求时，想清楚由谁、在哪一步检查。
- **不写防御性要求**：规则服务于把论文写好，不为预防所有可能的质疑而堆限定条件。
- **论文图与幻灯片图分开**：两者共用正确性标准，格式、密度与风格各按各的标准。
- **核心例子跨领域都看得懂**：领域例子放进模块的「例子」一节。
- **引用写到能定位**：跨技能引用写出技能名与文件路径，引用小节用标题名，少用节号。
- 文件名避开 `CLAUDE.md`、`AGENTS.md` 等指令文件名，否则读取所在目录时会被当成指令载入；模板用 `CLAUDE.template.md` 这类名字。

新增或修改脚本：

- 本机路径从 `config/profile.md` 或环境变量读取，不写死；
- 文件按 UTF-8 无 BOM、LF 换行读写，命令行输出设为 UTF-8；
- 查询失败、文件没读全、输出与输入不符时，如实报告并返回非零，不报成通过；
- 用法与文档里的说明保持一致，改了脚本同步改说明。

## 依赖

### Python

| 脚本 | 依赖 |
|---|---|
| `manuscript_check.py` | 基础检查只用标准库；`--pdf` 检查公式编号需 pypdfium2 |
| `library.py`、`init_workspace.py`、`audit_workspace.py`、`imagegen.py` | 只用标准库 |
| `crossref_lookup.py` | requests；需联网访问 api.crossref.org |
| `similarity_check.py`、`pdf_diff.py`、`figlib.py` | PyMuPDF |
| `clean_tex.py` | PyMuPDF；TeX 发行版（与稿件所用引擎一致） |
| `figtools.py` | numpy、matplotlib；`check` 与 `crop` 需 PyMuPDF |
| `origintools.py` | originpro、PyMuPDF、Pillow、numpy；需本机已授权的 Origin 2021 及以上 |
| `pptx_tool.py`、`slidekit.py` | python-pptx、Pillow、PyMuPDF；`render` 与 `audit` 需 pywin32 与桌面版 PowerPoint |

```
python -m pip install pywin32     # 仅 Windows 调用桌面版 PowerPoint 时需要
python -m pip install originpro   # 仅出图路线 E 需要
```

### 软件

| 软件 | 用于 | 是否必需 |
|---|---|---|
| TeX 发行版（TeX Live 或 MiKTeX） | 编译稿件；TikZ 出图（英文稿要求 Times New Roman 时用 xelatex） | 写 LaTeX 稿件时必需 |
| Times New Roman、宋体等正文字体 | 图中文字与正文一致 | 出图时必需 |
| Microsoft PowerPoint（Windows） | 幻灯片渲染与排版检查；没有时可用 LibreOffice 转 PDF，版面略有差异 | paper-slides 推荐 |
| MATLAB | 出图路线 C（命令行 `matlab -batch`） | 可选 |
| OriginLab Origin（Windows） | 出图路线 E | 可选 |
| Google Chrome | 文献检索与全文下载（利用本机登录状态与校园网） | lit-research 推荐 |

### MCP 与 Claude Code 工具

| 工具 | 用于 | 说明 |
|---|---|---|
| Playwright MCP（扩展模式，连接本机 Chrome） | 检索 Google Scholar、IEEE Xplore、ScienceDirect 等并下载全文；获取公开许可的素材 | 遇到人机验证或登录失效时停下交给用户 |
| 子代理（Agent 工具） | 独立审查、审稿组、分头取证 | Claude Code 内置 |

Crossref 的公开接口用于书目核实，不需要 MCP。

### 参考图库与图标库

参考图库不在本仓库内：用 `figlib.py add <PDF目录>` 从自己收集的论文 PDF 建立，图版权归原作者，只作本地参考，不复制进稿件，不公开发布。通用图标库默认用 Lucide（ISC 许可），从 npm 包 `lucide-static` 取 `icons/` 目录，放在图库的 `icons/lucide/`。

### 使用中的注意事项

- **含反斜杠或中文的内容不经命令行传递**：改 LaTeX、Markdown 的脚本存成 `.py` 文件再运行，不用 heredoc 或 `python -c`；否则 `\theta`、`\bm` 一类命令会变成控制字符，中文会按系统编码误读。
- **保持换行符**：文本文件用 LF；Windows 上 Python 写文件时指定 `newline='\n'`，改完看 `git diff --stat`。
- **`conda run` 不传标准输入，也不接受带换行的 `-c`**；卡住或报错时，直接调用环境里的 `python.exe`。中文终端先运行 `chcp 65001`。

## 隐私与安全

- **不入库**：`config/profile.md`（本机路径与个人信息）、生图接口密钥（放在仓库外的 `~/.claude/secrets/imagegen.json` 或 `FIGGEN_*` 环境变量）、参考图库与图标库。
- **外发内容去敏**：生图提示词与参考图会发送到外部服务，不写未发表的方法细节，不写单位、人员与合作方信息。
- **先征得同意**：联网检索、打开浏览器、调用外部接口、启动本机软件之前，技能都会先问用户。
- **素材许可**：网上素材只用公有领域或宽松许可的，按许可要求署名；参考图库里的图只作参考。

## 许可与致谢

本仓库以 MIT 许可发布，许可全文见 [`LICENSE`](LICENSE)：可以自由使用、复制、修改、合并、发布与再分发，包括商业用途；条件是在副本中保留版权声明与许可原文。作者不对使用结果作任何担保。

部分内容改编或借鉴自以下项目，出处与原许可见各技能的 `NOTICE.md`：

- paper-figure 的五步流程与风格指南改编自 PaperBanana（Zhu et al., 2026, arXiv:2601.23265，CC BY 4.0），技能化实现参考了 paperbanana-skill（MIT）；
- lit-research 的引文追踪、全文获取、三遍阅读与研究空缺类型改写自 literature-review-skill（MIT）；
- paper-slides 的结论式标题、标题串读检查等思路借鉴自 academic-pptx（MIT）。
