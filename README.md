# AirCargo Light Index

轻量化航空货运指数计算系统 —— 支持多格式数据输入、AI智能分析、指数可视化展示。

## 功能特性

- **数据输入分析**：支持文本粘贴、PDF/Word/Excel/CSV 文件上传，AI 自动抽取货运数据
- **数据管理**：查看、删除归一化数据记录，批量操作
- **指数呈现变化**：7大货运指数（PI/CI/LFI/CSI/DI/ULDI/CEI）卡片展示 + 趋势折线图 + 航线指数表格

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | FastAPI + SQLAlchemy + SQLite |
| 前端 | Vue 3 + Vite + Element Plus + ECharts |
| AI | OpenAI API（可配置，无密钥时自动 fallback 到规则解析） |

## 快速启动

### 本地开发

```bash
# 1. 启动后端
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 2. 启动前端（新终端）
cd frontend
npm install
npm run dev

# 3. 访问 http://localhost:5173
```

### Docker 一键部署

```bash
# 复制环境变量模板
cp .env.example .env
# 编辑 .env 填入 OpenAI API Key（可选）

# 启动全部服务
docker-compose up -d

# 访问 http://localhost
```

## API 文档

启动后端后访问：`http://localhost:8000/docs`

## 环境变量

| 变量 | 说明 | 必填 |
|------|------|------|
| `OPENAI_API_KEY` | OpenAI API 密钥 | 否（留空使用 fallback） |
| `OPENAI_BASE_URL` | API 基础地址 | 否 |
| `OPENAI_MODEL` | 模型名称 | 否 |

## 项目结构

```
.
├── backend/          # FastAPI 后端
│   ├── app/
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── routers/
│   │   └── services/
│   └── Dockerfile
├── frontend/         # Vue 3 前端
│   ├── src/
│   │   ├── views/
│   │   ├── components/
│   │   └── stores/
│   └── Dockerfile
└── docker-compose.yml
```
