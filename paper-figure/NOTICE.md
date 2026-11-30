# 出处说明

本技能的五步流程（检索、规划、风格、出图、检查）及 `references/steps.md`、`references/style-guide.md` 第一、二、三节，改编自：

Dawei Zhu, Rui Meng, Yale Song, Xiyu Wei, Sujian Li, Tomas Pfister, Jinsung Yoon. *PaperBanana: Automating Academic Illustration for AI Scientists*. arXiv:2601.23265, 2026. 以 CC BY 4.0 许可发布（https://creativecommons.org/licenses/by/4.0/）。

改编内容：智能体提示词（原文附录 G）与自动归纳的风格指南（原文附录 F）译为中文并按本技能流程重写；检索对象改为用户自建的本领域图库；出图改为 matplotlib、MATLAB、TikZ、Origin 代码绘制，生图模型只用于幻灯片等展示性材料；新增定稿环节与项目约束。原文的参考集取自 NeurIPS 2025 论文的方法示意图（292 张），本技能不包含该参考集。

`references/plots.md` 以及连线语义表、元素出处表、灰度检查、项目图件约定的思路，参考了 scientific-figure-suite（v0.9.0，未附许可文件）的统计图语法、不确定性披露、示意图连线分类与视觉论断台账；只借鉴思路，按本领域重写，未复制原文。`references/journal-specs.md` 的数据取自 IEEE Author Center 与 Elsevier 官网（见该文件出处）。

技能化的实现（智能体提示词的组织方式与出图流程）参考了 paperbanana-skill（PlutoLei，MIT License），许可原文：

```
MIT License

Copyright (c) 2026 PlutoLei

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
