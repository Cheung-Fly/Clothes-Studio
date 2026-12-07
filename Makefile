API_DIR := services/api
PY := $(API_DIR)/.venv/bin/python

.PHONY: help install lint format type test cov check run up down

help: ## 显示可用命令
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

install: ## 安装后端依赖（含 dev）
	cd $(API_DIR) && python -m venv .venv && .venv/bin/python -m pip install -e ".[dev]"

lint: ## Ruff 静态检查
	cd $(API_DIR) && .venv/bin/ruff check .

format: ## Ruff 格式化
	cd $(API_DIR) && .venv/bin/ruff format .

type: ## mypy 类型检查
	cd $(API_DIR) && .venv/bin/mypy app

test: ## 运行测试
	cd $(API_DIR) && .venv/bin/pytest

cov: ## 测试并统计覆盖率
	cd $(API_DIR) && .venv/bin/pytest --cov=app --cov-report=term-missing

check: lint type cov ## 本地完整门禁（与 CI 一致）

run: ## 本地启动 API
	cd $(API_DIR) && .venv/bin/uvicorn app.main:app --reload --port 8000

up: ## 启动本地依赖栈
	docker compose -f deploy/compose/docker-compose.yml up --build -d

down: ## 停止本地依赖栈
	docker compose -f deploy/compose/docker-compose.yml down
