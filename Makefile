.PHONY: up down simulate test

up:
	docker compose up -d

down:
	docker compose down

simulate:
	@echo "simulate: not implemented yet (simulator comes in Phase 2)"

test:
	@echo "test: not implemented yet (unit tests come in later phases)"
