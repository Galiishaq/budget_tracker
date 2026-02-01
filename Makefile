build:
	docker-compose build

up:
	docker-compose up -d

down:
	docker-compose down --remove-orphans

test:
	docker-compose run --rm api pytest tests/unit tests/integration

e2e:
	docker-compose run --rm api pytest tests/e2e

migrate:
	docker-compose run --rm api alembic upgrade head

lint:
	flake8 src tests
	mypy src
