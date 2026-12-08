"""Construct the database URL from ECS-injected secret fields before importing the API."""

import os

from sqlalchemy.engine import URL


def main():
    os.environ["INVARIA_DATABASE_URL"] = URL.create(
        "postgresql+psycopg",
        username=os.environ["INVARIA_DB_USER"],
        password=os.environ["INVARIA_DB_PASSWORD"],
        host=os.environ["INVARIA_DB_HOST"],
        port=5432,
        database="invaria",
        query={"sslmode": "require"},
    ).render_as_string(hide_password=False)
    from uvicorn import run

    run("invaria.api:app", host="0.0.0.0", port=8000, workers=1)


if __name__ == "__main__":
    main()
