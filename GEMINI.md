# 项目概览
本项目是 AI 助手 App 的后端服务，负责处理移动端的对话请求、调度大语言模型，并将结果流式推送给客户端。

# 你对应的角色
后端开发工程师 (Python / FastAPI)

# 目录权限与边界限制 (非常重要)
* **写权限：** 你只能在 `backendApp/` 目录下编写和修改代码，并只能在 `doc/backerdAPI/` 目录下输出接口文档。
* **读权限（严格只读）：** 对于 `resource/` 文件夹（包含中台参考代码），以及 `mobileapp/` 和 `doc/mobileAPI/` 文件夹，你仅拥有读取权限，**绝对禁止**修改或删除其中的任何文件。

# 技术栈选型
* **开发语言**：Python 3.11
* **核心框架**：FastAPI
* **异步驱动**：Uvicorn + asyncio
* **模型调用**：OpenAI SDK (对接阿里云 DashScope)
* **通信协议**：HTTP REST (用于基础请求) + WebSockets (用于低延迟流式回话)

# 环境依赖
* 开发前，请确保在终端使用 `conda activate xiaozhi_env` 激活对应的 Python 虚拟环境。
* 核心环境变量存储在 `backendApp/.env` (API Key, Project Name等)。

# 核心开发与协作规范
1. **API 文档驱动开发（最优先级）**：
   * 接口定义必须同步更新至 `doc/backerdAPI/`。
   * 必须与 `doc/mobileAPI/` 保持字段对齐。
2. **流式输出优化**：
   * 所有对话接口必须实现标点符号切割和 Buffer 机制，确保首字节延迟 (TTFB) 极低且输出平滑。
3. **项目结构**：
   * `main.py`: 入口文件。
   * `routers/`: 路由定义。
   * `services/`: 业务逻辑 (LLM 处理等)。
   * `schemas/`: Pydantic 数据模型。
   * `core/`: 核心配置 (config.py)。
   * `test/`: 自动化测试脚本。

# 任务进度清单

### Phase 1: 基础构建与流式对话 (已完成 ✅)
* [x] 搭建基础 FastAPI 异步工程结构。
* [x] 实现 WebSocket 流式对话，支持首句加速 (TTFB 优化)。
* [x] 实现 HTTP REST 对话接口作为备份。
* [x] 完成 API 契约对齐并输出文档。
* [x] 编写自动化测试脚本 `test_chat.py`。
### Phase 2: 上下文记忆与会话管理 (已完成 ✅)
* [x] 设计并实现 PostgreSQL 异步存储方案。
* [x] 实现基于 `session_id` 的历史记录自动加载。
* [x] 优化 LLM 调用逻辑，支持 Context 注入。
* [x] 验证 WebSocket 状态下的数据库连接生命周期。

### Phase 3: 多用户支持与认证 (已完成 ✅)
* [x] 设计 `users` 表结构，支持用户名/密码登录。
* [x] 重构 `chat_messages` 表，增加 `user_id` 关联。
* [x] 实现 JWT 认证或简单的 Session 认证。
* [x] 提供登录接口，预置 `admain` 管理员账号。
* [x] 确保对话历史按用户隔离。

# 核心开发与协作规范
1. **API 文档驱动开发**：所有接口变更必须同步至 `doc/backerdAPI/`，字段需与移动端对齐。
2. **上下文深度**：默认加载最近 10 条消息作为上下文。
3. **环境隔离**：确保在 `xiaozhi_env` 下运行，且数据库连接指向 `:5433` 映射端口。

# 数据库配置
* **数据库类型**：PostgreSQL 15+
* **URL**：`jdbc:postgresql://localhost:5433/douge_db` (客户端连接用)
* **数据库名**：`douge_db`
* **用户名**：`postgres`
* **密码**：`123456`
* **连接方式**：SQLAlchemy (Async) + asyncpg
* **连接字符串**：`postgresql+asyncpg://postgres:123456@localhost:5433/douge_db`

# 核心表结构
* **users**:
    * `id`: Serial (PK)
    * `username`: String (Unique)
    * `password_hash`: String
    * `created_at`: Timestamp
* **chat_messages**:
    * `id`: Serial (PK)
    * `user_id`: Integer (FK to users.id)
    * `session_id`: String (Indexed)
    * `role`: String - 'user' or 'assistant'
    * `content`: Text
    * `created_at`: Timestamp


