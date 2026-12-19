#!/usr/bin/env python3
"""Initialize the configured DuckLake catalog and medallion schemas."""

from __future__ import annotations

import logging
import sys

from portable_lakehouse.config import load_config
from portable_lakehouse.ducklake import connect, ensure_medallion_schemas

logger = logging.getLogger(__name__)


def main() -> int:
    """Attach the configured DuckLake catalog and create bronze/silver/gold schemas."""
    config = load_config()
    logging.basicConfig(
        level=getattr(logging, config.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    con = connect(
        attach=config.ducklake_attach,
        data_path=config.ducklake_data_path,
        alias=config.catalog_alias,
    )
    try:
        ensure_medallion_schemas(con, alias=config.catalog_alias)
        rows = con.execute(
            "SELECT schema_name FROM information_schema.schemata "
            f"WHERE catalog_name = '{config.catalog_alias}' "
            "ORDER BY schema_name;"
        ).fetchall()
    finally:
        con.close()

    schemas = [row[0] for row in rows]
    logger.info("Bootstrapped catalog '%s' with schemas: %s", config.catalog_alias, schemas)
    sys.stdout.write(f"Catalog '{config.catalog_alias}' ready. Schemas: {', '.join(schemas)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
