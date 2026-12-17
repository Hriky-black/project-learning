# project-learning

> 面向**项目学习者**的代码库导师 Skill：把任意项目变成"从零实现顺序"的学习链路，自动生成**接口总览（可点击 HTML 总览页）、前端页面接口详解、后端接口标准流程图与分步实现链路**，并支持跨会话续学。

本项目以一个真实的 RAG 问答项目 `Chat_with_Datawhale_langchain_demo`（Streamlit 前端 + FastAPI 后端 + LangChain Agent + Milvus 向量库）为例，展示 Skill 运行后的全部产物。

---

## 一、这个 Skill 是干什么的

拿到一个陌生项目时，学习者最大的痛点是：

- 不知道从哪个文件看起，目录翻了一遍还是没概念；
- 前后端接口对不上，不知道"这个页面点了按钮之后调了哪个接口、接口内部又做了什么"；
- 网上的总结只是一大段代码粘贴，看完就忘；
- 代码变了之后，之前的笔记就作废了。

`project-learning` 会像一位私人导师一样，按下面的学习链路把项目"重讲一遍"：

| 层 | 内容 | 产物 |
| --- | --- | --- |
| 第 0 层 · 总览 | 项目定位、技术栈与运行方式、架构全景、**项目目录树状图**（每个文件夹和文件都有功能说明）、实现链路总览（从零重建该项目的先后顺序） | `.learn/README.md` |
| 第 1 层 · 接口总览 | 全部前端页面、前端 API 调用、后端接口的总表与三栏可交互全景图 | `.learn/overview/overview.md` + `overview.html` |
| 第 2 层 · 前端页面详解 | 每个页面的功能、结构、接口调用（带注解 JSON 请求体/返回值）、**每种返回值如何渲染到页面**（函数、类、代码区域） | `.learn/interfaces/frontend-pages/*.md` |
| 第 3 层 · 后端接口详解 | 接口契约（带注解 JSON）、**标准流程图**、实现思路分步讲解（为什么这样做）、实现链路（按编写顺序）、完整执行顺序、**从发起到返回的完整调用链路追踪**、**涉及的类与方法讲解**、调用示例 | `.learn/interfaces/backend-apis/*.md` |
| 第 4 层 · HTML 总览页 | 可点击跳转的总览站点 + 独立 SVG 流程图 + 长截图 | `.learn/overview/overview.html`、`overview.png`、`site/` |

除文档外，还会生成学习者档案（`.learn/profile.md`）与学习进度（`.learn/progress.md`），下次继续学习时接着上次的进度走，代码变更后也可以增量更新文档。

---

## 二、运行方式

在已安装本 Skill 的会话里，对 Agent 说：

```text
带我学这个项目
生成接口总览
讲一下 /api/chat 是怎么实现的
考考我
```

Agent 会按以下步骤工作（无需手动干预）：

```bash
# 1. 扫描仓库结构与接口候选
python scripts/scan_project.py <项目根> -o <项目根>/.learn/scan.json
python scripts/scan_interfaces.py <项目根> -o <项目根>/.learn/interfaces.json

# 2. Agent 核对代码后写出 README.md / overview.md / 全部页面与接口文档

# 3. 把 flow 代码块导出为独立 SVG 流程图，并替换为图片引用
python scripts/export_flowcharts.py <项目根>

# 4. 构建可点击 HTML 总览站（含三个"全部"页面）与详情页
python scripts/build_overview.py <项目根>

# 5. 用本机 Chrome/Edge 截全页长图
python scripts/screenshot_overview.py <项目根>/.learn/overview/overview.html -o <项目根>/.learn/overview/overview.png
```

所有产物都写入项目根的 `.learn/` 目录：

```text
.learn/
├── README.md                  # 学习地图 + 项目目录树状图 + 实现链路总览
├── profile.md / progress.md / glossary.md
├── scan.json / interfaces.json
├── interfaces/
│   ├── assets/flowcharts/     # 18 张独立 SVG 标准流程图
│   ├── frontend-pages/        # 每个前端页面一篇详解（3 篇）
│   └── backend-apis/          # 每个后端接口一篇详解（6 篇）
└── overview/
    ├── overview.md            # 接口总览源文件
    ├── overview.html          # 可点击总览站（侧边导航 + 三栏全景图）
    ├── overview.png           # 全页长截图
    ├── all-pages.html         # 全部前端页面（搜索 + 分页）
    ├── all-interfaces.html    # 全部接口（搜索 + 方法/地址筛选 + 分页）
    ├── all-endpoints.html     # 全部后端接口（搜索 + 方法/地址筛选 + 分页）
    └── site/                  # 9 篇详情 HTML（带内容导航栏与流程图）
```

---

## 三、运行效果截图（以本项目为例）

### 1. 可点击接口总览页

`overview/overview.html`：左侧固定导航栏 + 三栏交互全景图（前端页面 / 接口预览 / 后端接口，宽度比 5:4:5，等高独立滚动）。每栏右上角有「全部」按钮，栏内有搜索条与 GET/POST 分类筛选；点击页面卡片上的「预览接口（N 个）」会在中间列出该页面调用的全部接口，并可跳转到后端实现详解。

![接口总览页](docs/screenshot-overview.png)

### 2. 全部接口页（搜索 / 分类 / 分页）

`overview/all-interfaces.html`：聚合全部页面的接口，支持按请求方法（GET/POST/PUT/DELETE/PATCH）与一级地址（`/`、`/api`、`/rag`、`/history`…）筛选，三列小方格布局带分页；同样结构的还有 `all-pages.html` 与 `all-endpoints.html`。

![全部接口页](docs/screenshot-all-interfaces.png)

### 3. 后端接口详解页（流程图 + 调用链路 + 类与方法讲解）

每个后端接口一篇详情页，左侧是内容跳转导航栏，内容包括：

- **接口契约**：带中文注解的 JSON 请求体与返回值（SSE 事件逐个注释）；
- **实现思路流程图**：标准流程图（开始/结束胶囊、处理矩形、条件判断菱形、分支标签），按 `1-1 / 1-2 / 2-1` 编号；
- **实现链路**：按"先写什么、后写什么"的编写顺序展开，每步说明"为什么先写它"；
- **完整执行顺序**：请求从进入到返回的编号步骤 + 流程图；
- **调用链路**：从"前端哪里发起调用"到"前端拿到结果并渲染"的完整追踪表（`streamlit_rag.py:551-565` → `SSEAnswer.__iter__` → 路由 → 依赖注入 → 检索 → 事件 → 前端渲染）；
- **涉及的类与方法讲解**：`SSEAnswer`、`RagService`、`VectorRepo` 等类的设计原因与每个方法的实现要点；
- **调用示例**：可直接照抄的 curl 命令与返回示例。

![后端接口详解页](docs/screenshot-detail.png)

### 4. 独立 SVG 流程图

每个接口 3 张（实现思路 / 实现链路 / 完整执行顺序），本项目共生成 18 张，保存在 `.learn/interfaces/assets/flowcharts/`。SVG 由脚本按统一规范自动绘制：深红标题、浅灰面板、开始/结束胶囊、白底红框步骤节点、条件判断菱形与分支标签，无需任何外部生图工具。

```text
.learn/interfaces/assets/flowcharts/
├── backend-apis-01-root-1.svg          # GET /  实现思路
├── backend-apis-03-chat-1.svg          # POST /api/chat 实现思路（含条件判断菱形与是/否分支）
├── backend-apis-03-chat-2.svg          # POST /api/chat 实现链路
└── …（共 18 张）
```

---

## 四、目录

```text
project-learning/
├── SKILL.md                                # Skill 主流程（Agent 读取的指令）
├── README.md                               # 本文件：Skill 说明与效果展示
├── references/
│   ├── learning-map-template.md            # README.md（学习地图）模板
│   ├── interfaces-overview-template.md     # 接口总览模板
│   ├── frontend-page-template.md           # 前端页面详解模板
│   ├── backend-endpoint-template.md        # 后端接口详解模板（含 JSON 契约与流程图写法）
│   ├── module-template.md                  # 非接口模块补充模板
│   ├── flowchart-style.md                  # 流程图制作规范
│   └── examples/                           # 流程图示例 SVG/PNG
├── scripts/
│   ├── scan_project.py                     # 仓库结构扫描（语言统计/入口/文档/热点）
│   ├── scan_interfaces.py                  # 接口候选扫描（前后端路由/调用/页面）
│   ├── export_flowcharts.py                # flow 代码块 → 独立 SVG 流程图 → 图片引用
│   ├── build_overview.py                   # 生成 overview.html、三个"全部"页面与详情 HTML
│   └── screenshot_overview.py              # Chrome/Edge headless 全页长截图
└── docs/                                   # 本 README 使用的示例截图
```

## 五、适用场景

- 接手公司老项目、参加开源项目、新人 onboarding；
- 面试前快速吃透一个项目"从页面点击到数据落库"的完整链路；
- 团队交接：把"只有作者看得懂"的项目变成一套可点击、可检索、可续学的图文教程；
- 项目重构前梳理现状：代码变更后说"重新梳理"，文档只增量更新受影响的部分。

## 六、依赖

- 生成 HTML / SVG：仅需 **Python 3 标准库**，无第三方依赖；
- 长截图：本机装有 Chrome 或 Edge 即可（可用 `CHROME_PATH` 指定路径）；
- 学习对象项目本身的语言/框架不限（内置支持 FastAPI/Flask、Express/Koa、Go、Spring、NestJS、Django、ASP.NET、Rust 的路由识别，其余框架由 Agent 读代码核对补全）。
