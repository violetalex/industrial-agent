# FSE 2027 Industry Papers — Experience Report

本目录是投 **FSE 2027 Industry Papers 赛道（短论文/经验报告，5 页 + 1 页引用）** 的论文初稿。

- 赛道页：https://conf.researchr.org/track/fse-2027/fse-2027-industry-papers
- **截稿：2027-01-23（AoE）**，双盲可选，发 companion proceedings。
- 当前版本 **4 页**（含参考文献），在 5 页限内，仍有空间可补充。

## 编译

需要 ACM `acmart` 类（本机 MiKTeX 已装，可直接 `pdflatex`）：

```bash
pdflatex main.tex   # 跑两遍解决交叉引用
pdflatex main.tex
```

无本地 LaTeX 的话，用 Overleaf 上传 `main.tex`（选 ACM `acmart` 模板 / sigconf）即可。

## 投稿前必办清单

1. **替换作者信息**：`\author` / `\affiliation` / `\email` 当前是占位符。
2. **补开源工具链接**：§5 提到 `industrial-agent` 开源（MIT），投稿前补 GitHub 仓库 URL 与演示链接。
3. **核对参考文献**：文中 9 条引用均为真实存在、但**未写 DOI/卷页**；投稿前逐条核对格式、补全 DOI（按 ACM 模板要求），**不要凭空编造**。
4. **保密复核**：正文已按「匿名油田 + 只给示例数字」处理；投稿前**必须拿到工业合作方/课题负责人的书面同意**，确认哪些数字可公开、哪些要再抹。
5. **页数检查**：5 页正文 + 1 页引用；如需扩充，可加：工具架构图、一张「坑位→关键字」映射表、related work 更细的对比、或更多判别性试验细节。
6. **语言润色**：找英语母语者或专业润色过一遍（顶会惯例）。

## 论文结构（与正文对应）

| 节 | 内容 |
|---|---|
| Abstract | 7 个缺陷模式 + 工具 + 3 条教训 |
| 1 Introduction | 问题 + 三部分贡献 |
| 2 Background | STARS deck = DSL + 三个数据源 + 研究场景 |
| 3 Findings（核心） | 7 缺陷 4 类：单位/关键字、几何/域、数值/收敛、比较方法学 |
| 4 Agent | 三源融合 → 功能地图 → 离线检索引导（诚实声明局限） |
| 5 Lessons | L1 写入≠读对、L2 一次只动一件事、L3 收敛是条件性的 |
| 6 Threats | 单软件/单研究、prototype、保密限制 |
| 7 Related Work | DSL、MSR、RAG/LLM agent |
| 8 Conclusion | 总结 |
