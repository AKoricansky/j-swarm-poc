import aio_pika
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from redis.asyncio import Redis

import os
from dotenv import load_dotenv
from time import time

from models import Message
from registry import WorkerRegistry
from router import Router
from publisher import Publisher

load_dotenv()

# Config
RABBITMQ_URL = os.getenv("RABBITMQ_URL")
REDIS_URL = os.getenv("REDIS_URL")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Setup Redis connection
    redis = Redis.from_url(REDIS_URL)

    # Setup RabbitMQ connection
    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    registry = WorkerRegistry(redis, poll_interval=5.0)
    router = Router(registry)
    publisher = Publisher(router, registry, connection, max_retries=3, pool_size=10)

    # Start components
    await registry.start()
    await publisher.start()

    app.state.publisher = publisher

    yield
    await publisher.stop()
    await registry.stop()
    await connection.close()
    await redis.close()

app = FastAPI(title="Jarvis Endpoint", lifespan=lifespan)

# All messages arrive at this endpoint
@app.post("/chat")
async def chat_endpoint(message: Message) -> None:
    message.ts_seq = {"endpoint": time()}
    try:
        body = message.model_dump_json().encode()
        await app.state.publisher.publish(message.user_id, body)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
