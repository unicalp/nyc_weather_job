import os
import tomllib

import psycopg


def connect():
    # The connection string has the database password in it, so it is not written in the code.
    # On GitHub it comes from a repository secret. On my computer it is in secrets.toml (not in git).
    url = os.environ.get("DATABASE_URL")
    if not url:
        with open("secrets.toml", "rb") as file:
            url = tomllib.load(file)["DATABASE_URL"]
    return psycopg.connect(url)
