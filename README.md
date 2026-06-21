# API Contract Mock Server

OpenAPI 契约托管 + Mock 服务，解决前后端协作痛点。前端先按契约打 Mock 联调，后端实现完再切真接口。

## 技术栈

- Python 3.11 + FastAPI
- SQLAlchemy 2.0 + PostgreSQL
- Alembic 数据库迁移
- openapi-spec-validator 契约校验
- JWT 鉴权

## 功能特性

- 项目与契约多版本管理，标记"当前生效"版本
- 根据 OpenAPI 契约自动生成 Mock 路由，动态注册无需重启
- Mock 响应支持 example / schema 生成，支持按 query/header 条件匹配
- 请求录制（含 method/path/参数摘要/状态码/耗时，不记录完整 body 防敏感数据泄露）
- 契约版本 diff（新增/删除/改动的 path 和字段）
- 管理类 API 需 JWT 鉴权，Mock 端点免鉴权方便联调

## 快速开始

### Docker Compose 一键启动

```bash
docker compose up --build
```

服务启动后访问：
- 首页 + Swagger UI: http://localhost:8000
- 管理 API 文档: http://localhost:8000/api/docs
- ReDoc: http://localhost:8000/api/redoc

### 手动启动（开发环境）

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 确保 PostgreSQL 已启动，配置 DATABASE_URL 环境变量

# 3. 运行数据库迁移
alembic upgrade head

# 4. 启动服务
uvicorn app.main:app --reload --port 8000
```

### Alembic 迁移命令

```bash
# 升级到最新版本
alembic upgrade head

# 降级到上一版本
alembic downgrade -1

# 生成新的迁移脚本（根据模型变化自动生成）
alembic revision --autogenerate -m "description"

# 查看当前版本
alembic current

# 查看历史
alembic history
```

## 完整流程演示

### 1. 注册用户并获取 Token

```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "email": "admin@example.com",
    "password": "admin123"
  }'
```

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin123" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

echo "Token: $TOKEN"
```

### 2. 创建项目

```bash
curl -X POST http://localhost:8000/api/projects \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "name": "用户中心服务",
    "slug": "user-center",
    "description": "用户中心 API 契约"
  }'
```

### 3. 上传 OpenAPI 契约

保存以下契约为 `openapi-demo.json`：

```json
{
  "openapi": "3.0.0",
  "info": {
    "title": "User Center API",
    "version": "1.0.0"
  },
  "paths": {
    "/users": {
      "get": {
        "summary": "获取用户列表",
        "parameters": [
          {
            "name": "role",
            "in": "query",
            "schema": { "type": "string" }
          }
        ],
        "responses": {
          "200": {
            "description": "用户列表",
            "content": {
              "application/json": {
                "examples": {
                  "default": {
                    "value": [
                      { "id": 1, "name": "张三", "role": "user" },
                      { "id": 2, "name": "李四", "role": "user" }
                    ]
                  },
                  "admin": {
                    "value": [
                      { "id": 100, "name": "超级管理员", "role": "admin" }
                    ]
                  }
                },
                "schema": {
                  "type": "array",
                  "items": {
                    "type": "object",
                    "properties": {
                      "id": { "type": "integer" },
                      "name": { "type": "string" },
                      "role": { "type": "string" }
                    }
                  }
                }
              }
            }
          },
          "404": {
            "description": "未找到",
            "content": {
              "application/json": {
                "example": { "error": "Not Found", "code": 404 }
              }
            }
          }
        }
      }
    },
    "/users/{id}": {
      "get": {
        "summary": "获取单个用户",
        "parameters": [
          {
            "name": "id",
            "in": "path",
            "required": true,
            "schema": { "type": "integer" }
          }
        ],
        "responses": {
          "200": {
            "description": "用户信息",
            "content": {
              "application/json": {
                "example": { "id": 1, "name": "张三", "email": "zhangsan@example.com" },
                "schema": {
                  "type": "object",
                  "properties": {
                    "id": { "type": "integer" },
                    "name": { "type": "string" },
                    "email": { "type": "string", "format": "email" }
                  }
                }
              }
            }
          }
        }
      },
      "put": {
        "summary": "更新用户",
        "parameters": [
          { "name": "id", "in": "path", "required": true, "schema": { "type": "integer" } }
        ],
        "responses": {
          "200": {
            "description": "更新成功",
            "content": {
              "application/json": {
                "example": { "success": true, "message": "用户更新成功" }
              }
            }
          }
        }
      }
    }
  }
}
```

上传契约：

```bash
curl -X POST "http://localhost:8000/api/projects/1/contracts/upload-file" \
  -H "Authorization: Bearer $TOKEN" \
  -F "version=v1" \
  -F "title=用户中心 v1" \
  -F "file=@openapi-demo.json"
```

### 4. 激活契约版本（自动生成 Mock 路由）

```bash
curl -X POST http://localhost:8000/api/projects/1/contracts/1/activate \
  -H "Authorization: Bearer $TOKEN"
```

### 5. 查看自动生成的 Mock 路由列表

```bash
curl http://localhost:8000/api/projects/1/contracts/active/routes \
  -H "Authorization: Bearer $TOKEN"
```

### 6. 调用 Mock 端点

```bash
# 普通用户列表
curl http://localhost:8000/mock/user-center/users

# 按条件匹配（role=admin）
curl "http://localhost:8000/mock/user-center/users?role=admin"

# 获取单个用户
curl http://localhost:8000/mock/user-center/users/1

# 更新用户
curl -X PUT http://localhost:8000/mock/user-center/users/1

# 未命中路径返回契约定义的 404
curl http://localhost:8000/mock/user-center/nonexistent
```

### 7. 查看请求录制记录

```bash
curl "http://localhost:8000/api/projects/1/recordings?limit=10" \
  -H "Authorization: Bearer $TOKEN"
```

### 8. 契约 Diff 对比

先上传 v2 版本契约，再对比：

```bash
# 假设 v2 契约 ID 是 2
curl "http://localhost:8000/api/projects/1/contracts/diff?contract_a_id=1&contract_b_id=2" \
  -H "Authorization: Bearer $TOKEN"
```

### 9. 切换生效版本（路由自动重建）

```bash
# 激活 v2 版本（假设 ID 为 2）
curl -X POST http://localhost:8000/api/projects/1/contracts/2/activate \
  -H "Authorization: Bearer $TOKEN"

# 查看新的 Mock 路由
curl http://localhost:8000/api/projects/1/contracts/active/routes \
  -H "Authorization: Bearer $TOKEN"
```

## 新增文件清单

| 文件路径 | 作用说明 |
|---------|---------|
| `app/main.py` | FastAPI 主应用入口，包含 Swagger UI 首页、生命周期管理、路由注册 |
| `app/core/config.py` | 配置管理，从环境变量读取配置 |
| `app/core/database.py` | SQLAlchemy 引擎、会话工厂、Base 模型 |
| `app/models/user.py` | 用户数据模型 |
| `app/models/project.py` | 项目数据模型 |
| `app/models/contract.py` | 契约数据模型 |
| `app/models/recording.py` | 请求录制数据模型（含项目+时间联合索引） |
| `app/schemas/user.py` | 用户相关 Pydantic Schema |
| `app/schemas/project.py` | 项目相关 Pydantic Schema |
| `app/schemas/contract.py` | 契约相关 Pydantic Schema |
| `app/schemas/recording.py` | 录制相关 Pydantic Schema |
| `app/services/auth_service.py` | JWT 鉴权服务：密码哈希、token 生成、用户认证 |
| `app/services/project_service.py` | 项目与契约 CRUD 服务 |
| `app/services/mock_generator.py` | Mock 响应生成器：按 example/schema 生成响应、条件匹配、404 生成 |
| `app/services/mock_router.py` | 动态 Mock 路由管理器：动态注册/重建路由、录制回调 |
| `app/services/contract_diff.py` | 契约 diff 服务：对比两个版本契约的结构变化 |
| `app/services/recording_service.py` | 请求录制服务：摘要化存储（防敏感数据泄露） |
| `app/dependencies/auth.py` | 鉴权依赖：get_current_user FastAPI Dependency |
| `app/routes/auth.py` | 认证 API 路由（注册、登录、当前用户） |
| `app/routes/projects.py` | 项目管理 API 路由 |
| `app/routes/contracts.py` | 契约管理 API 路由（上传、激活、diff、路由列表） |
| `app/routes/recordings.py` | 录制查询与导出 API 路由 |
| `alembic.ini` | Alembic 配置文件 |
| `alembic/env.py` | Alembic 环境配置 |
| `alembic/versions/0001_initial.py` | 初始迁移脚本（含 up/down） |
| `Dockerfile` | Docker 镜像构建文件 |
| `docker-compose.yml` | Docker Compose 编排配置（PostgreSQL + App） |
| `wait_for_db.py` | 启动前数据库等待+自动运行迁移脚本 |
| `requirements.txt` | Python 依赖清单 |
| `.env.example` | 环境变量示例 |

## 架构说明

### 目录分层

- **routes/**: 只做参数校验和调度，不包含业务逻辑
- **services/**: 核心业务逻辑封装
  - `mock_generator.py`: Mock 响应生成算法
  - `mock_router.py`: 动态路由注册/重建
- **models/**: SQLAlchemy ORM 模型
- **schemas/**: Pydantic 请求/响应 Schema
- **core/**: 配置、数据库连接等基础设施
- **dependencies/**: FastAPI 依赖注入（鉴权等）

### 动态路由原理

切换"当前生效"版本时，`MockRouterManager._rebuild_project_routes()` 会：
1. 移除该项目旧的所有 Mock 路由
2. 解析新契约的所有 paths
3. 为每个 path+method 动态创建 FastAPI Route 并挂到 router
4. 添加一个 fallback 路由处理未命中的路径（返回契约定义的 404）

全程无需重启服务。

### 录制设计

- 仅存储 method、path、query 参数摘要、headers 摘要（敏感字段脱敏）、状态码、响应体摘要、耗时
- 不记录完整请求/响应 body，防止敏感数据泄露
- `recordings` 表按 `project_slug + created_at` 建联合索引保证查询性能

## 环境变量

| 变量名 | 默认值 | 说明 |
|-------|-------|------|
| `DATABASE_URL` | `postgresql+psycopg2://postgres:postgres@db:5432/mock_server` | 数据库连接串 |
| `SECRET_KEY` | `change-me-in-production-...` | JWT 签名密钥，生产环境必须修改 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `10080` (7天) | Token 过期时间（分钟） |
| `DEBUG` | `false` | 调试模式 |
