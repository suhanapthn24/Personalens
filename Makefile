.PHONY: up down backend-test demo seed frontend-install frontend-dev logs reset

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

backend-test:
	cd backend && python3 -m unittest discover -s tests -v

demo:
	python3 scripts/demo/run_core_loop_demo.py

seed:
	python3 scripts/seed/seed_demo_data.py

frontend-install:
	cd frontend && npm install

frontend-dev:
	cd frontend && npm run dev

reset:
	docker compose down -v
	rm -rf data/faiss/* data/uploads/* data/processed/*
