# Industrial Agent —— 工业软件适配 Agent 前端

一个**本地运行**的「适配器插件化」Agent 前端：每款工业软件只需写一个适配器，
就能一键扫描出该软件的**功能地图**，并在操作时给出**上下文引导**、支持**自然语言驱动**。

> 核心一句话：把「软件相关的差异」全部收进适配器（Adapter），前端、扫描器、知识库、
> Agent 编排都是软件无关的。

---

## 当前状态：CMG STARS 已跑通（种子软件 #1）

- 扫描一份 CMG STARS 2021.10 安装，生成 **约 2900 个功能节点 / 15 个干净分类**。
- 三个数据源融合：
  | 源 | 文件 | 提供什么 |
  |---|---|---|
  | 脚本层（最权威） | `DICTS\st*.key` | 关键字 + 类型 + 默认/min/max/选项/量纲 + 数组标记 |
  | 文档层 | `Manuals\...\STARS\Content\*.htm`（约 600 页） | 分类 + 用途 + 逐关键字定义 |
  | 经验层 | 真实 EOR 评价项目的实证缺陷记录 | 已验证的「坑位」（单位、几何、收敛等） |

- **零第三方依赖即可运行**：Web 服务用 stdlib `http.server`，检索用内存倒排索引，
  LLM 默认离线规则模式（装本地 Ollama 自动升级为流畅中文回答）。

> ⚠️ **版权声明**：本仓库**不二次分发** CMG 的手册/字典文本。解析器在**运行时**从你自己
> 已授权的 CMG 安装里读取 `*.key` 与手册 HTML；提取结果（`knowledge_db/*.db`）已被
> `.gitignore` 排除，不会随仓库发布。请使用你自己的 CMG 许可证。

---

## 快速开始

```bash
cd /path/to/industrial-agent

# 0) （可选）指定 CMG 安装根目录；默认取环境变量 CMG_ROOT，回退 E:\CMG
export CMG_ROOT="/path/to/CMG"

# 1) 列出已注册适配器
python -m agent_kernel.cli adapters

# 2) 扫描 + 建知识库
python -m agent_kernel.cli build --root "$CMG_ROOT"

# 3) 自然语言查询（离线规则模式）
python -m agent_kernel.cli query "注气速率单位是什么"

# 4) 查看某个功能的引导卡片
python -m agent_kernel.cli guide stars.keyword.PERF

# 5) 启动 Web 界面
python -m agent_kernel.cli serve --port 8765
#    浏览器打开 http://127.0.0.1:8765
```

其它命令：

```bash
python -m agent_kernel.cli info                     # 知识库统计（分类分布）
python -m agent_kernel.cli list --category "Recurrent Data" --limit 50
python -m agent_kernel.cli scan --root "$CMG_ROOT" --out stars.json   # 只扫描不建库
```

运行测试：

```bash
python -m unittest discover -s tests -v
```

---

## 目录结构

```
industrial-agent/
├── agent_kernel/            # 软件无关内核
│   ├── schema.py            #   FunctionNode / Parameter / Pitfall / Binding（统一数据模型）
│   ├── adapters.py          #   Adapter 抽象 + 插件发现（@register）
│   ├── knowledge.py         #   SQLite + 离线倒排检索（中英文通吃）
│   ├── llm.py               #   可插拔 LLM（Ollama / OpenAI 兼容 / 规则回退）
│   ├── context.py           #   上下文引擎（观测快照 → action_id）
│   ├── agent.py             #   Agent 编排（检索→引导→执行预览→校验）
│   └── cli.py               #   命令行入口
├── adapters/stars/          # 唯一软件相关处（CMG STARS 适配器）
│   ├── adapter.py           #   scan/execute/observe 三引擎 + 三源合并
│   ├── key_parser.py        #   解析 st*.key 关键字字典
│   ├── manual_parser.py     #   解析手册 HTML（栈式，区分主/次级关键字）
│   └── pitfalls.py          #   实证坑位种子（已脱敏）
├── server/                  # Web 服务 + 前端单页（stdlib http.server，无构建）
│   ├── app.py
│   └── static/{index.html,app.js,style.css}
├── tests/                   # 9 个单测（含真实文件解析测试）
└── knowledge_db/            # 运行时生成（已 gitignore）
```

---

## 架构（五层）

```
L4 前端 UI     server/static（搜索/分类/详情/对话）      ← 软件无关
L3 Agent 编排  agent.py（意图→检索→引导→执行预览）        ← 软件无关
L2 上下文引擎  context.py（快照→action_id 匹配）          ← 软件无关
L1 知识库      knowledge.py（SQLite + 倒排/向量检索）     ← 软件无关
L0 适配器层    adapters/<软件>/（scan/execute/observe）   ← 唯一软件相关
```

### 统一数据模型（`schema.FunctionNode`）

```python
FunctionNode(
    action_id="stars.keyword.PERF",   # 全局唯一
    software="STARS",
    category="Recurrent Data",
    keyword="*PERF",
    title="Location of Well Completions ...",
    name_zh="射孔/井段定义",
    purpose="...",                    # 用途（来自手册 PURPOSE）
    parameters=[Parameter(...)],      # 类型/单位/默认/min/max/选项（来自 .key）
    pitfalls=[Pitfall(...)],          # 坑位（来自实证缺陷记录 / 工程经验）
    binding=Binding(script="*PERF", ui_path=["Builder","Recurrent Data","*PERF"]),
)
```

### 混合式驱动

- **脚本层优先**：STARS 天然是关键字卡（deck）驱动，`*PERF` 既是「UI 菜单路径」也是「脚本关键字」，
  `binding.script` 与 `binding.ui_path` 绑到同一个 `action_id` —— 精准执行的前提。
- **GUI 兜底**：`Adapter.execute()` 默认只返回**预览 + 确认门**，不真正代执行（防误操作）。

---

## 如何新增一款软件（< 1 天）

在 `adapters/` 下新建一个子包，实现 `detect + scan` 即可：

```python
# adapters/abaqus/adapter.py
from agent_kernel.adapters import Adapter, register
from agent_kernel.schema import FunctionNode

@register
class AbaqusAdapter(Adapter):
    software = "abaqus"
    display_name = "Abaqus"

    def detect(self, root):
        import os
        return os.path.exists(os.path.join(root, "abaqus.bat"))

    def scan(self, root):
        # 扫描菜单树 / 解析 inp 关键字 / 导入文档 → 生成 List[FunctionNode]
        return [...]
```

然后 `python -m agent_kernel.cli adapters` 就能看到它，`build --root <安装路径>` 一并建库。

---

## 已知边界（诚实声明）

- **STARS 是种子软件**：GUI 重型的软件（Abaqus/Petrel）尚未接入；当前 `binding.ui_path` 是
  Builder 分类的最佳猜测占位，未做真实菜单树遍历。
- **说明文本为英文原文**：手册是英文，离线规则模式下返回英文目的+中文坑位；
  接入本地 Ollama 后可翻译成流畅中文。
- **执行引擎只做预览**：本版本不代执行（提交/运行/删除等危险操作需人工确认门），
  `execute()` 返回预览卡片而非真正操作。
- **检索是词法 TF-IDF**：够用且离线确定；要更强的语义检索可后续换向量库（架构已预留）。
- **Electron 桌面壳 / 悬浮 overlay 未做**：当前用 stdlib 本地 Web 界面（浏览器打开），
  验证核心链路；要真正桌面态可包一层 Electron/Tauri（前端单页已是静态文件，可直接复用）。

---

## 为什么 STARS 是理想的种子软件

1. **关键字卡驱动** → 扫描引擎直接解析 deck 关键字，不依赖脆弱的 UI 自动化。
2. **有实证资产** → 真实 EOR 评价项目里 7 条已验证缺陷直接变成 `pitfall` 字段，冷启动就有高质量坑位。
3. **Builder ↔ deck 双向绑定** → 天然验证「UI 路径 ↔ 脚本」绑定假设。

---

## 许可证

本项目采用 [MIT License](LICENSE)。注意：CMG STARS 及其手册/字典的版权归
Computer Modelling Group Ltd. 所有；本项目仅**解析**用户自己安装的副本，不随仓库分发其内容。
