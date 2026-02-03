import asyncio
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.memory import InMemorySaver

import psycopg
from psycopg_pool import AsyncConnectionPool

class HybridSaver(InMemorySaver):
    def __init__(self, pg_pool: AsyncConnectionPool, conn_str: str = ""):
        super().__init__()
        self.pool = pg_pool
        self.conn_str = conn_str
        self._write_queue: asyncio.Queue | None = None
        self._write_task: asyncio.Task | None = None
        self.pg_saver: AsyncPostgresSaver | None = None
    
    async def setup(self):
        async with await psycopg.AsyncConnection.connect(self.conn_str, autocommit=True) as conn:
            self.pg_saver = AsyncPostgresSaver(conn)
            try:
                await self.pg_saver.setup()
            except Exception as e:
                pass

        self.pg_saver = AsyncPostgresSaver(self.pool)

        self._write_queue = asyncio.Queue(maxsize=1000)
        self._write_task = asyncio.create_task(self._write_loop())

    async def _write_loop(self):
        while True:
            config, checkpoint, metadata, new_versions = await self._write_queue.get()
            try:
                await self.pg_saver.aput(config, checkpoint, metadata, new_versions)
            except Exception as e:
                pass

    async def aget_tuple(self, config):
        result = await super().aget_tuple(config)
        if result:
            return result
        
        # Postgres fallback
        result = await self.pg_saver.aget_tuple(config)
        if result:
            # Cache in memory for future requests
            await super().aput(result.config, result.checkpoint, result.metadata, result.checkpoint.get("channel_versions", {}))
            return result
        
        return None

    async def aput(self, config, checkpoint, metadata, new_versions):
        result = await super().aput(config, checkpoint, metadata, new_versions)
        try:
            self._write_queue.put_nowait((config, checkpoint, metadata, new_versions))
        except asyncio.QueueFull:
            pass
        return result
        