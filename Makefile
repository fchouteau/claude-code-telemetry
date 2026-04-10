.PHONY: up down logs status clean setup

up: setup ## Start the stack and configure Claude Code telemetry
	docker compose up -d

setup: ## Configure Claude Code to send telemetry to the local collector
	@bash scripts/setup-claude-settings.sh

down: ## Stop the stack (data is preserved)
	docker compose down

logs: ## Tail all service logs
	docker compose logs -f

status: ## Show service status and health
	@docker compose ps
	@echo ""
	@echo "Grafana:    http://localhost:3000"
	@echo "Prometheus: http://localhost:9090"
	@echo "Loki:       http://localhost:3100"

clean: ## Stop the stack and delete all data
	docker compose down -v

help: ## Show this help
	@grep -E '^[a-z][a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

.DEFAULT_GOAL := help
