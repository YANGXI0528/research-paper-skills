# 研究配置

本文件是模板：复制为同目录的 `profile.md`，按自己的情况填写。`profile.md` 含本机路径与个人信息，不入库。各技能开始工作时读取 `profile.md`；没有该文件时按通用规则工作，并提示用户配置。

## 一、本机

脚本从下面的代码块读取「键 = 值」，`#` 之后为注释；环境变量优先于这里的设置。

```ini
figure_library =               # 参考图库目录（paper-figure、paper-slides）；也可用环境变量 FIGLIB
icon_library =                 # 通用图标库目录；留空时用 <figure_library>/icons/lucide；也可用环境变量 ICONLIB
python_env = env_paper_tools   # 运行各技能脚本的 conda 环境
```

- 本机软件：MATLAB <有／无>；Origin <有／无>；PowerPoint <有／无>（出图路线 C、E、F 与幻灯片渲染需要，见 README「软件」）。
- 浏览器检索：<Chrome 与 Playwright 扩展是否已配置>（文献检索与下载、网上素材）。
- 生图接口：仅路线 A 自动生成需要。密钥与接口地址不写在这里；仓库外配置文件、四个必填字段与 `status` 命令见 `paper-figure/README.md`。

## 二、研究方向

- 研究方向：<一两句话>
- 启用的模块：<`packs/` 下的模块目录名，可多个>

## 三、写作

- 常用语言：<中文／英文>
- 常投期刊与出版社：<期刊名；出版社>
- 学位论文：<学校；模板与写作格式说明的位置>
