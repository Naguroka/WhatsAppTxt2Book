from __future__ import annotations

import asyncio

from ..db import init_db
from ..utils.logging import configure_logging


async def _run() -> None:
    configure_logging()
    await init_db()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
