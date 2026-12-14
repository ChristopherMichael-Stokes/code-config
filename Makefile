.PHONY: setup install status export-extensions check update-hooks

setup:
	uvx prek install

install:
	uv run sync.py install

status:
	uv run sync.py status

export-extensions:
	uv run sync.py export-extensions

check:
	uvx prek run --all-files

update-hooks:
	uvx prek update --cooldown-days 7
