.PHONY: up down logs status clean setup report test-report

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
	@echo "Data:    ./data/"
	@echo "Reports: ./reports/"

clean: ## Stop the stack and delete all data
	docker compose down -v

report: ## Generate the latest HTML usage report
	@cd report && uv run python -m claude_report
	@echo ""
	@echo "Report: $(PWD)/reports/latest.html"

test-report: ## Run unit tests for the report tool
	@cd report && uv run pytest -v

help: ## Show this help
	@grep -E '^[a-z][a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

.DEFAULT_GOAL := help
