include .env

SRC_DIR := src

migration:
	alembic revision --autogenerate

migrate:
	alembic upgrade head

set_hook:
	curl --request POST --url https://api.telegram.org/bot${BOT_TOKEN}/setWebhook --header 'content-type: application/json' --data '{"url": "${API_URL}/webhook", "secret_token": "${TG_SECRET}"}'

delete_hook:
	curl --request POST --url 'https://api.telegram.org/bot${BOT_TOKEN}/deleteWebhook'

test:
	uv run pytest -n 1 tests

# One-time setup per clone: installs pre-commit and enables the git hooks from .pre-commit-config.yaml (ruff, gitleaks).
# Not related to set_hook/delete_hook, those are Telegram webhooks.
git_hooks:
	uv tool install pre-commit
	pre-commit install

# This is a phony target, meaning it doesn't represent a file
.PHONY: migration migrate set_hook delete_hook test git_hooks
