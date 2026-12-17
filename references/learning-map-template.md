# <项目名> 学习地图

## 一句话定位

<用两三句完整的话说明这个项目解决什么问题、给谁用。>

## 技术栈与运行方式

| 项目内容说明 | 具体内容说明 | 信息来源位置 |
| --- | --- | --- |
| 语言与主要框架 | 使用 Python 与 FastAPI 构建后端服务 | `pyproject.toml` |
| 依赖安装命令 | 执行 `pip install -r requirements.txt` 安装全部依赖 | README（已验证或未验证） |
| 启动运行命令 | 执行 `uvicorn app.main:app --reload` 启动本地服务 | README（已验证或未验证） |
| 测试验证命令 | 执行 `pytest` 运行全部测试用例 | `pyproject.toml` |

## 架构全景

<只写大概脉络，不要写具体接口；用编号分点，不用箭头。>

1. 表现层：由前端页面组件与前端接口封装模块组成，负责界面展示、用户交互和发起请求。
2. 接口层：由后端路由与处理函数组成，负责接收请求、校验参数并组织响应数据。
3. 业务层：由服务函数组成，负责封装核心业务规则、流程编排和异常处理。
4. 数据层：由数据模型与数据访问函数组成，负责数据持久化、查询和事务管理。

## 项目目录树状图

<用树状字符画出完整目录结构：仓库里每一个文件夹都要出现，按父子递推关系嵌套；每个文件夹写明总体作用，并且把文件夹里面的文件也列出来，每个文件后面用一句话说明它的功能。不要删掉任何源码目录，只排除 .venv、.git、.idea、__pycache__ 等与源码无关的目录并单独注明。>

```text
project-name/
├── main.py                         项目启动入口，读取配置并启动服务进程
├── server/                         后端服务目录，承载全部接口实现代码
│   ├── main.py                     创建应用实例并在启动时注册全部路由
│   ├── routers/                    HTTP 路由目录，存放各接口处理函数
│   │   └── chat.py                 流式对话接口处理函数
│   └── services/                   业务服务目录，负责编排核心业务流程
│       └── rag_service.py          实现检索与流式生成主流程
└── frontend/                       前端工程目录，负责页面展示与用户交互
    └── src/                        前端源码目录，包含页面与接口封装模块
        └── api.js                  封装前端请求函数供页面调用
```

## 实现链路总览（按从零实现顺序）

<不要“依赖”列；关键文件和对应学习文档不挤在一起，每个文件或文档单独一行（用 `<br>` 分隔）。>

| 阶段顺序说明 | 先写什么内容 | 关键文件清单 | 对应学习文档 |
| --- | --- | --- | --- |
| 阶段 1：项目骨架 | 编写应用入口并加载配置项与依赖清单 | `backend/main.py`<br>`backend/config.py` | 暂无对应学习文档 |
| 阶段 2：数据层 | 设计数据模型与表结构并准备数据库迁移脚本 | `backend/models/user.py`<br>`backend/models/base.py` | 暂无对应学习文档 |
| 阶段 3：基础设施 | 封装数据库连接、鉴权中间件与公共异常处理 | `backend/core/db.py`<br>`backend/core/security.py` | 暂无对应学习文档 |
| 阶段 4：后端接口 | 按领域依赖顺序实现业务服务与接口处理函数 | `backend/api/auth.py`<br>`backend/services/user.py` | [登录接口实现](interfaces/backend-apis/01-login.md) |
| 阶段 5：前端接口层 | 封装请求客户端与各业务模块的 API 调用函数 | `frontend/src/api/auth.js`<br>`frontend/src/utils/request.js` | 暂无对应学习文档 |
| 阶段 6：前端页面 | 配置页面路由并实现页面组件与交互逻辑 | `frontend/src/views/Login.vue`<br>`frontend/src/router/index.js` | [登录页详解](interfaces/frontend-pages/01-login.md) |
| 阶段 7：联调测试 | 启动前后端服务并完成联调与测试用例补充 | `docker-compose.yml`<br>`backend/tests/test_auth.py` | 暂无对应学习文档 |
