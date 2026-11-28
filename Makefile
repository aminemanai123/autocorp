# Windows without make: copy the commands after each target.
.PHONY: setup check demo demo-ollama board packs ablation dashboard scenarios

setup:
	uv sync

check:
	uv run ruff check . && uv run pytest -q

demo:
	AUTOCORP_LLM=fake uv run python -m core.run --days 30 --seed 1

demo-ollama:
	AUTOCORP_LLM=ollama uv run python -m core.run --days 30 --seed 1

board:            # live demo: 20 s per simulated day, answer escalations in the dashboard console
	AUTOCORP_LLM=ollama uv run python -m core.run --days 30 --seed 1 --pace 20 --out runs/live

scenarios:
	uv run python -m eval.generate_scenarios --seed 7 --variants 2

packs: scenarios
	uv run python -m eval.run_packs

ablation:
	uv run python -m eval.ablation --seeds 1 2 3

dashboard:
	uv run streamlit run dashboard/app.py
