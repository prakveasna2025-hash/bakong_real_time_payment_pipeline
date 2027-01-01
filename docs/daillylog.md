# create topics:

cd ~/project1/bakong_real_time_payment_pipeline
docker compose exec redpanda rpk topic create payments.raw -p 3 -r 1
docker compose exec redpanda rpk topic create payments.dlq -p 1 -r 1
docker compose exec redpanda rpk topic list

# Proposed Makefile content — approve or adjust
.PHONY: up down simulate test

up:
	docker compose up -d

down:
	docker compose down

simulate:
	@echo "simulate: not implemented yet (simulator comes in Phase 2)"

test:
	@echo "test: not implemented yet (unit tests come in later phases)"


    
# Adding uv library:
uv init --no-package
uv add pyaml

# Check topic in Redpanda:
docker compose exec redpanda rpk topic list

