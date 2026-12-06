from pathlib import Path

from db import connect

# Run every file of the sql folder in name order: 01_..., 02_...
with connect() as connection:
    connection.autocommit = True   # every file is saved at once: the extension must be there before the tables
    for path in sorted(Path("sql").glob("*.sql")):
        connection.execute(path.read_text(encoding="utf-8"))
        print("applied", path.name)
