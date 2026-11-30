# 出图技能：首次部署

只装这次要用的路线。**只用生图 API 不需要 MATLAB、Origin、PowerPoint，也不需要模型 SDK 或本地 GPU**。先按下面选路线；不使用的路线无需配置。

| 要做的事 | 本机需要 | 要配生图 API 吗 |
|---|---|---|
| A：生成概念图或设备图标 | Python 标准库；自动出图还需能连到兼容 OpenAI Images 的 HTTPS 接口 | 自动生成需要；只导出提示词不需要 |
| B：用 matplotlib 画数据图、检查 PDF | matplotlib、numpy；检查或裁剪 PDF 还需 PyMuPDF | 不需要 |
| C：用 MATLAB 出图 | 已授权的 MATLAB，命令行能找到 `matlab` | 不需要 |
| D：用 TikZ 画论文矢量图 | TeX Live 或 MiKTeX，含 TikZ 和所用编译器（如 `xelatex`） | 不需要 |
| E：用 Origin 出图 | Windows、已授权的 Origin 2021 或更高版本；Python 侧装 originpro、PyMuPDF、Pillow、numpy | 不需要 |
| F：画可编辑的 PowerPoint 图、渲染幻灯片 | 写 `.pptx` 用 python-pptx；用本机 PowerPoint 渲染或审查另需 Windows 桌面版 PowerPoint 和 pywin32。使用同套的 paper-slides 技能；完整渲染流程还用到 PyMuPDF、Pillow | 不需要 |

## 生图 API：配置与首次调用

1. 在**仓库外**新建 `~/.claude/secrets/imagegen.json`（Windows：`%USERPROFILE%\.claude\secrets\imagegen.json`）。将下面三个占位值换成服务商给的值；`provider` 保持 `openai-images`。`base_url` 填 HTTPS 服务根地址，可带 `/v1`，不要填完整的 `/images/generations` 路径。需要参考图时，服务商和模型还要支持 `edits`；透明背景须支持 `background=transparent`。

   ```json
   {
     "provider": "openai-images",
     "api_key": "<你的密钥>",
     "model": "<服务商提供的图像模型名>",
     "base_url": "https://<服务商域名>/v1"
   }
   ```

   也可用 `FIGGEN_CONFIG` 指向另一个仓库外的 JSON，或分别设置 `FIGGEN_PROVIDER`、`FIGGEN_API_KEY`、`FIGGEN_MODEL`、`FIGGEN_BASE_URL`。非空环境变量覆盖文件中的对应字段；`make --model` 仅覆盖本次模型。不要把密钥写入 `profile.md`、提示词、命令行或对话。

2. 在 `paper-figure` 目录运行本地检查。下面使用默认 conda 环境；只用路线 A 也可用已有的 Python 3.10+，直接运行 `python -I scripts/imagegen.py status`：

   ```text
   conda run -n env_paper_tools python -I scripts/imagegen.py status
   ```

   `status` 不联网、不计费，也不验证密钥是否有效。缺配置时会提示缺哪一项。配齐后可在**仓库外的稿件目录**创建 UTF-8 的 `desc.txt`，写一行非敏感英文描述；下面将 `<paper-figure 目录>` 换成这个技能的实际安装路径：

   ```text
   conda run -n env_paper_tools python -I "<paper-figure 目录>/scripts/imagegen.py" make --prompt-file desc.txt --out figs/gen/test --ratio 1:1 --n 1
   ```

   `make` 才会发送提示词并可能计费，`--ref` 还会上传指定图片。成功后到输出目录打开图片并核对 `record.json`；缺配置时只写 `prompt.txt`，退出码为 2，可改用手动出图。
