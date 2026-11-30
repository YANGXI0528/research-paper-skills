# 参考图库

## 位置与结构

目录见技能根目录 `config/profile.md` 的 `figure_library`，所有稿件共用。

```
figure-library/
├─ index.json          全部条目的元数据（脚本维护）
├─ catalog.md          可读目录（脚本生成）
├─ images/<id>.png     裁出的图
├─ sheets/             临时缩略图拼版
└─ style-guides/       从图库归纳的领域风格指南
```

图片版权归原作者，图库只在本地作参考，不提交到公开仓库，不复制进稿件。

## 条目元数据

| 字段 | 内容 | 来源 |
|---|---|---|
| `id` | `<bibkey或文件名>-fig<编号>` | 脚本 |
| `source` | PDF 路径；`bibkey`（文献库中的 PDF 以键名命名时自动填入） | 脚本 |
| `page`、`caption` | 页码、图题全文 | 脚本 |
| `context` | 正文中首次提到该图的段落（截取） | 脚本 |
| `type` | 流程或管线／系统架构／技术路线／状态转移／场景示意／模块细节／几何构造／统计图／照片或实景／其他 | 人工或模型看图后标注 |
| `domain` | 领域标签，可多个；词表见启用模块 `paper-figure.md` 的「图库标签」，同一标签全库写法一致。领域是论文的属性，按论文批量标（`tag --paper`） | 同上 |
| `quality` | 好／一般／差（差的不作范例） | 同上 |
| `notes` | 值得借鉴之处 | 同上 |
| `publisher` | 出版社（IEEE、Elsevier、Springer、arXiv 等），按 PDF 元数据或首页提取的 DOI 前缀判定；仅识别到 arXiv 号时记为 arXiv，无法判定时留空 | 脚本 |

## 建库

```
python figlib.py add <PDF或目录...> [--lib 图库目录] [--dpi 200]
```

- 在每页找图题（`Fig.`、`Figure`、`图`开头），按图题位置与版面分栏，把图题上方的图形区域裁成 PNG；上方找不到图形时改找下方（图题在图上方的版式，如 SAE）。矢量图同样能裁。
- 表格（图题为 `TABLE`、`表`）不收；高不足 30 pt 或宽不足 50 pt 的碎片不收。
- 抽不出图的情形：扫描版 PDF（无文字层）、字体编码损坏的 PDF（如部分专利全文）、图题在图侧面的旧式版式、不用「Fig. N」标注图的报告。
- 裁图准确率约八成五，常见偏差是带进相邻的几行正文、上方的表格或页眉。
- 去重：按文件内容（MD5）、首页标识号（DOI，否则 arXiv 号或专利号）、首页题名判断同一文献，同一文献的不同文件或版本只收一次；处理过的 PDF（含抽出 0 张图的）记在 `sources.json`。同一题名对应多个 DOI 的视为期刊名等页眉，不作题名指纹。
- 脚本按图题关键词预填类型，带问号（如「系统架构?」）表示未经人工确认；`list --untagged` 列出未确认的条目。关键词预判只作参考：首次全库人工复核时约四成预判被改，类型应看图确认。
- 全库看图标类型时，用每页 20 张的缩略图拼版逐页过，记下每张的类型与是否裁坏，再批量写入。
- 抽取后，逐批用 `figlib.py sheet` 查看，补标 `type`、`domain`、`quality`、`notes`：`python figlib.py tag <id> --type 流程或管线 --domain <标签1>,<标签2> --quality 好 --notes "..."`。
- 裁图是启发式的，偶有裁多、裁少；裁坏的标 `quality=差` 或删除：`figlib.py remove <id>`。

新增文献（例如 lit-research 调研后入库的 PDF）可随时 `add`；重复的文献会跳过。领域按论文批量标：`figlib.py tag --paper <bibkey或文件名> --domain <标签1>,<标签2>`。

## 检索

```
python figlib.py list [--type 类型] [--domain 领域] [--publisher 出版社] [--q 关键词] [--quality 好]
python figlib.py sheet <id...> [--out 文件]      # 拼成缩略图，便于逐张查看
python figlib.py stats                            # 按类型、领域统计
```

检索时先按类型筛，再按领域与关键词（匹配图题与上下文）缩小，最后看缩略图选定。

## 维护

- 图库现状（张数、标注进度）记在 `config/profile.md`。
- 每画一张图，给选中的范例补标质量与借鉴点。
- 标为「好」的累计约 50 张后，归纳一份本领域风格指南存入 `style-guides/`（做法见 `style-guide.md`）。
