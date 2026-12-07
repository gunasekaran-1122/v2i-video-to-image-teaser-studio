import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

from app.db.database import engine

T = TypeVar("T")


def run_async_task(coroutine: Coroutine[Any, Any, T]) -> T:
    async def run_and_dispose() -> T:
        try:
            return await coroutine
        finally:
            await engine.dispose()

    return asyncio.run(run_and_dispose())
