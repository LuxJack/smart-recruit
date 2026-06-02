# Smart-Recruit 智能招聘与面试助手

## 1. 项目简介

Smart-Recruit 是一套面向 HR 和面试官的智能招聘与面试辅助系统。项目采用 React 前端 + FastAPI 后端架构，围绕招聘流程中的岗位管理、简历解析、智能匹配、面试题生成和模型切换等场景，提供一套可本地部署、可扩展的数据智能应用。

系统通过 PostgreSQL 管理业务数据，使用 Neo4j 构建技能知识图谱，使用 Milvus 支撑向量检索和 RAG，并接入大模型完成技能抽取、匹配评价和面试题生成。

核心能力包括：

- 岗位管理：支持岗位创建、编辑、删除、查询和技能要求维护。
- 简历处理：支持简历上传、文本解析、技能抽取和简历详情查看。
- 智能匹配：结合技能图谱、向量检索和大模型评价生成匹配结果。
- 面试题生成：支持按岗位或技能生成不同难度、不同题型的面试题。
- 模型切换：支持查看可用模型，并为用户切换偏好的 AI 模型。
- 权限控制：基于 JWT 登录认证，并按 `HR`、`INTERVIEWER` 角色划分功能权限。

## 2. 技术栈

### 前端

- React 18
- TypeScript
- Vite
- Ant Design
- Zustand
- Axios

### 后端

- FastAPI
- Uvicorn
- Pydantic / pydantic-settings
- SQLAlchemy 2.x Async ORM
- asyncpg
- PyJWT
- bcrypt
- python-multipart
- httpx

### 数据与基础设施

- PostgreSQL：业务数据存储。
- Redis：缓存与扩展预留。
- Neo4j：技能知识图谱。
- Milvus：简历与题库向量检索。
- MinIO / etcd：Milvus standalone 依赖。
- Docker / Docker Compose：本地开发与全栈部署。

## 3. 系统架构

```mermaid
flowchart LR
    FE[React Frontend :3000] --> API[FastAPI Backend :8080]

    subgraph Backend[back-fastapi]
        API --> Auth[认证与用户]
        API --> Position[岗位管理]
        API --> Resume[简历解析]
        API --> Match[匹配分析]
        API --> Interview[面试题生成]
        API --> AI[模型路由]
    end

    Auth --> PG[(PostgreSQL)]
    Position --> PG
    Resume --> PG
    Match --> PG
    Interview --> PG

    Resume --> Milvus[(Milvus)]
    Interview --> Milvus
    Match --> Neo4j[(Neo4j 技能图谱)]
    Match --> AI
    Interview --> AI
    Resume --> AI
    AI --> Dashscope[阿里云百炼]
    AI --> OpenAI[OpenAI]
```

## 4. 后端模块

`back-fastapi` 使用清晰的分层结构组织接口、模型、配置和业务服务。

| 模块 | 文件位置 | 说明 |
| --- | --- | --- |
| 认证与用户 | `app/api/auth.py`、`app/core/security.py` | 登录、注册、JWT、当前用户 |
| AI 模型 | `app/api/ai.py`、`app/services/ai.py` | 模型列表、当前模型、模型切换、模型调用 |
| 岗位管理 | `app/api/hr/positions.py` | 岗位增删改查 |
| 简历管理 | `app/api/hr/resumes.py`、`app/services/document.py` | 简历上传、文本解析、技能抽取 |
| 匹配分析 | `app/api/hr/match.py`、`app/services/match.py` | 简历与岗位匹配、匹配记录 |
| 技能图谱 | `app/services/graph.py` | Neo4j 技能关系查询与图谱评分 |
| 向量检索 | `app/services/vector.py` | Milvus 文档写入、删除、相似度检索 |
| 面试题 | `app/api/interview.py`、`app/services/interview.py` | 题目生成、题库检索、历史记录 |
| 基础能力 | `app/core/*` | 配置、数据库、统一响应、异常处理 |

## 5. 目录结构

```text
smart-recruit/
├── back-fastapi/
│   ├── app/
│   │   ├── api/          # API 路由
│   │   ├── core/         # 配置、数据库、安全、响应、异常
│   │   ├── models/       # SQLAlchemy 数据模型
│   │   ├── schemas/      # Pydantic 请求与响应模型
│   │   └── services/     # 业务服务、AI、图谱、向量、文档解析
│   ├── Dockerfile
│   └── requirements.txt
├── front/                # React 前端
├── docker/               # Docker Compose、数据库初始化、图谱与题库脚本
├── docs/                 # 项目文档
└── README.md
```

## 6. 功能模块

### 通用认证

- 用户注册、登录、刷新 Token、退出登录。
- JWT 鉴权。
- 当前用户信息查询。
- 基于角色的接口权限控制。

### HR 工作台

- 岗位创建、编辑、删除和列表查询。
- 简历上传、文本解析和技能抽取。
- 按岗位匹配简历，或按简历匹配岗位。
- 查看匹配结果、匹配分数、缺失技能和大模型分析报告。
- 查询匹配历史记录。

### 面试官工作台

- 根据岗位生成面试题。
- 根据技能列表生成面试题。
- 支持难度、题型、题量等参数。
- 查看和删除题目生成历史。
- 通过 Milvus 题库检索增强生成质量。

### AI 模型管理

- 查看可用模型。
- 查看当前模型。
- 切换当前用户偏好的模型。
- 支持阿里云百炼和 OpenAI 调用方式。

## 7. 环境要求

- Python 3.12+
- Node.js 18+
- Docker Desktop / Docker Compose

## 8. 环境变量

后端配置位于 `back-fastapi/app/core/config.py`。本地运行时可以在 `back-fastapi/.env` 中配置环境变量，也可以直接通过系统环境变量注入。

示例配置：

```env
APP_NAME=smart-recruit

DB_HOST=localhost
DB_PORT=15432
DB_NAME=smarthr
DB_USER=smarthr
DB_PASSWORD=smarthr123

REDIS_HOST=localhost
REDIS_PORT=6379

NEO4J_HOST=localhost
NEO4J_PORT=7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=neo4j123

MILVUS_HOST=localhost
MILVUS_PORT=19530
MILVUS_COLLECTION_NAME=smart_hr_resumes
MILVUS_QUESTION_COLLECTION_NAME=smart_hr_questions
MILVUS_EMBEDDING_DIMENSION=1536

STORAGE_PATH=./uploads

JWT_SECRET=please-change-this-secret
JWT_EXPIRATION_MS=86400000
JWT_REFRESH_EXPIRATION_MS=604800000

DEFAULT_MODEL=aliyun
DASHSCOPE_API_KEY=你的阿里云百炼_API_KEY
OPENAI_API_KEY=你的_OPENAI_API_KEY
OPENAI_BASE_URL=https://api.openai.com/v1
```

如果只使用阿里云百炼，可以只配置 `DASHSCOPE_API_KEY`。如果需要 OpenAI 模型，再配置 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL`。

## 9. 本地开发启动

### 9.1 启动基础设施

```bash
cd docker
docker-compose -f docker-compose.dev.yml up -d
```

该命令会启动 PostgreSQL、Redis、Neo4j、Milvus、MinIO、etcd、Attu，并运行一次面试题库种子脚本。

Neo4j 技能图谱脚本位于：

- `docker/neo4j/init.cypher`
- `docker/neo4j/init-skills-extended.cypher`

如图谱数据未自动导入，可以在 Neo4j Browser 或 `cypher-shell` 中手动执行。

### 9.2 启动 FastAPI 后端

macOS / Linux：

```bash
cd back-fastapi
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

Windows PowerShell：

```powershell
cd back-fastapi
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

后端启动后可访问：

- 健康检查：http://localhost:8080/actuator/health
- API 文档：http://localhost:8080/docs
- OpenAPI JSON：http://localhost:8080/openapi.json

### 9.3 启动前端

```bash
cd front
npm install
npm run dev
```

前端开发端口为 `3000`，并通过 Vite 将 `/api` 代理到 `http://localhost:8080`。

访问地址：

- http://localhost:3000

## 10. Docker 全栈启动

```bash
cd docker
docker-compose up -d --build
```

全栈启动后：

- 前端：http://localhost:3000
- 后端：http://localhost:8080
- API 文档：http://localhost:8080/docs
- Neo4j Browser：http://localhost:7474
- Milvus Attu：http://localhost:3300
- MinIO Console：http://localhost:9001

Docker Compose 中后端连接容器内服务时使用：

```env
DB_HOST=postgres
DB_PORT=5432
REDIS_HOST=redis
NEO4J_HOST=neo4j
MILVUS_HOST=milvus
```

## 11. 主要 API

所有业务 API 统一以 `/api` 为前缀。

### 认证

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/login` | 登录 |
| POST | `/api/auth/register` | 注册 |
| POST | `/api/auth/refresh` | 刷新 Token |
| GET | `/api/auth/me` | 当前用户信息 |
| POST | `/api/auth/logout` | 退出登录 |

### AI 模型

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/ai/models` | 可用模型列表 |
| GET | `/api/ai/current` | 当前模型 |
| POST | `/api/ai/switch` | 切换模型 |

### 岗位

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/hr/positions/all` | 获取全部岗位 |
| GET | `/api/hr/positions` | 分页查询岗位 |
| POST | `/api/hr/positions` | 创建岗位 |
| GET | `/api/hr/positions/{position_id}` | 岗位详情 |
| PUT | `/api/hr/positions/{position_id}` | 更新岗位 |
| DELETE | `/api/hr/positions/{position_id}` | 删除岗位 |

### 简历

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/hr/resumes/all` | 获取全部简历 |
| GET | `/api/hr/resumes` | 分页查询简历 |
| POST | `/api/hr/resumes/upload` | 上传简历 |
| GET | `/api/hr/resumes/{resume_id}` | 简历详情 |
| DELETE | `/api/hr/resumes/{resume_id}` | 删除简历 |

### 匹配

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/hr/match` | 指定简历和岗位进行匹配 |
| POST | `/api/hr/match/resume/{resume_id}/positions` | 将简历匹配多个岗位 |
| POST | `/api/hr/match/position/{position_id}/resumes` | 将岗位匹配多个简历 |
| GET | `/api/hr/match` | 查询匹配记录 |
| GET | `/api/hr/match/{record_id}` | 匹配详情 |
| GET | `/api/hr/match/resume/{resume_id}/history` | 简历匹配历史 |
| GET | `/api/hr/match/position/{position_id}/history` | 岗位匹配历史 |

### 面试题

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/interview/generate` | 通用面试题生成 |
| POST | `/api/interview/generate/position/{position_id}` | 根据岗位生成题目 |
| POST | `/api/interview/generate/skills` | 根据技能生成题目 |
| GET | `/api/interview/records` | 查询生成记录 |
| GET | `/api/interview/records/{record_id}` | 记录详情 |
| DELETE | `/api/interview/records/{record_id}` | 删除记录 |

## 12. 数据表

后端使用 SQLAlchemy 定义领域模型，并在应用启动时执行基础 Schema 创建。

主要表包括：

- `users`：用户、角色、偏好模型。
- `positions`：岗位信息、技能要求、软删除标记。
- `resumes`：简历文件、文本内容、抽取技能。
- `match_records`：匹配得分、匹配技能、缺失技能、大模型报告。
- `interview_records`：面试题生成记录。

## 13. 开发提示

- 后端服务端口为 `8080`，前端开发端口为 `3000`。
- 前端通过 `/api` 代理访问后端，代理目标为 `http://localhost:8080`。
- 后端 CORS 已允许 `http://localhost:3000` 和 `http://127.0.0.1:3000`。
- 上传文件默认保存到 `back-fastapi/uploads`，Docker 全栈模式下映射为 `backend_uploads` volume。
- Milvus 简历集合默认为 `smart_hr_resumes`，面试题集合默认为 `smart_hr_questions`。
- 大模型 API Key 未配置时，技能抽取、匹配评价、题目生成等 AI 能力可能无法完整运行。
- Neo4j 技能图谱未导入时，匹配流程仍可运行，但图谱评分和相关技能补全能力会受影响。

## 14. 许可证

本项目使用 Apache License 2.0。  
