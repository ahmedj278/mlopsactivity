.PHONY: test train up down

test:
	python -m pytest -q
train:
	python -m nvda.train --data $${DATASET_PATH:-data/nvda.csv}
up:
	docker compose up --build -d
down:
	docker compose down
