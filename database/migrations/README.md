# Migrations

`database/init/001_init_schema.sql` is auto-applied by the official Postgres
Docker image on first container start (anything in
`/docker-entrypoint-initdb.d/` runs once, against a fresh empty data volume).
That gives a working schema immediately after `docker compose up`, with no
manual migration step -- satisfying "reproducible from a fresh installation".

For schema evolution after the MVP, initialise Alembic against the same
models:

    cd backend
    alembic init database/migrations/alembic
    # edit database/migrations/alembic/env.py to import app.models.orm.Base
    # and set target_metadata = Base.metadata
    alembic revision --autogenerate -m "describe your change"
    alembic upgrade head

This repo ships the SQL-file bootstrap rather than a pre-generated Alembic
history because Alembic's autogenerate must run against a live
SQLAlchemy+Postgres connection to produce correct migration files, and no
live Postgres instance was reachable in the environment this project was
authored in (see README.md "What was and wasn't verified"). The ORM models
in `backend/app/models/orm.py` and the SQL in `001_init_schema.sql` are
kept in sync by hand for the MVP; treat `orm.py` as the source of truth if
they ever diverge, and re-run the sync before your first real deployment.
