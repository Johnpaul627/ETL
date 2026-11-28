# Lab 5 — Loading

Run from repository root. Create a separate PostgreSQL database named `cignalcare_warehouse` using pgAdmin or psql. Never use the operational source URL. Run `pipeline/loading/schema.sql` on that database as its owner. Configure `WAREHOUSE_DATABASE_URL` in the local ignored `.env` or in the current shell. Install existing requirements. Execute `python -m unittest discover -s tests -v` and `python pipeline/loading/load_s01.py`. Rerun once to check idempotency. Check `state/loading/` for actual results. See `docs/loading/README.md` for limitations and complete specification.
