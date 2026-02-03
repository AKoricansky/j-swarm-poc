import aio_pika

from registry import WorkerRegistry
from router import Router

class Publisher: # Publishes messages to correct RabbitMQ queues based on routing logic. Includes retry logic.
    def __init__(self, router: Router, registry: WorkerRegistry, connection: aio_pika.abc.AbstractRobustConnection, max_retries: int = 3, pool_size: int = 10):
        self.connection = connection
        self.router = router
        self.registry = registry
        self.max_retries = max_retries
        self.pool_size = pool_size
        self._channel_pool: aio_pika.pool.Pool | None = None

    async def start(self):
        self._channel_pool = aio_pika.pool.Pool(self.connection.channel, max_size=self.pool_size)

    async def stop(self):
        if self._channel_pool:
            await self._channel_pool.close()
            self._channel_pool = None

    async def publish(self, user_id: str, message_body: bytes) -> None:
        last_exception: Exception | None = None

        for attempt in range(self.max_retries):
            queue_name = self.router.get_worker(user_id)

            if not queue_name:
                raise RuntimeError("No active workers available for routing.")
            
            try:
                async with self._channel_pool.acquire() as channel:
                    await channel.declare_queue(queue_name, passive=True)

                    await channel.default_exchange.publish(
                        aio_pika.Message(body=message_body, 
                        delivery_mode=aio_pika.DeliveryMode.PERSISTENT),
                        routing_key=queue_name,
                    )
                    return  # Successfully published
            except Exception as e:
                await self.registry.remove_worker(queue_name)
                last_exception = e
                await self.registry.refresh()

        raise RuntimeError("Failed to publish message after retries.") from last_exception