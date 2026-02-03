import asyncio
from redis.asyncio import Redis

class WorkerRegistry:
    """
    Maintains a local cache of active workers, synchronized with redis.

    Workers register themselves in redis upon creation.
    """
    def __init__(self, redis: Redis, poll_interval: float = 5.0):
        self.redis = redis
        self.poll_interval = poll_interval
        self._workers: set[str] = set()
        self._poll_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

    @property
    def workers(self) -> set[str]:
        return self._workers
    
    async def remove_worker(self, worker_id: str):
        async with self._lock:
            await self.redis.srem("active_workers", worker_id)
            self._workers.discard(worker_id)
    
    async def refresh(self):
        async with self._lock:
            try:
                workers = await self.redis.smembers("active_workers")
                self._workers = {w.decode() if isinstance(w, bytes) else w for w in workers}
            except Exception as e:
                pass

    async def _poll_loop(self):
        while True:
            await asyncio.sleep(self.poll_interval)
            await self.refresh()

    async def start(self):
        await self.refresh()
        self._poll_task = asyncio.create_task(self._poll_loop())

    async def stop(self):
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass
            self._poll_task = None
