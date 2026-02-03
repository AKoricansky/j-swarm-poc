import asyncio
import aio_pika
import aiohttp
import orjson
import os
import uuid
import time
from redis.asyncio import Redis

from dotenv import load_dotenv

from psycopg_pool import AsyncConnectionPool

from chat_models import FakeListToolChatModel
from swarm import SwarmConfigStore, SwarmFactory
from checkpoint import HybridSaver

# Testing with a real model
# from langchain_google_genai import ChatGoogleGenerativeAI
# from google.oauth2 import service_account

load_dotenv()

RABBITMQ_URL = os.environ.get("RABBITMQ_URL")
POSTGRES_URL = os.environ.get("POSTGRES_URL")
REDIS_URL = os.environ.get("REDIS_URL")
CALLBACK_URL = os.environ.get("CALLBACK_URL")

WORKER_ID = os.environ.get("HOSTNAME", str(uuid.uuid4()))
QUEUE_NAME = f"worker-{WORKER_ID}"

async def register_worker(redis: Redis):
    await redis.sadd("active_workers", QUEUE_NAME)

async def unregister_worker(redis: Redis):
    await redis.srem("active_workers", QUEUE_NAME)

async def heartbeat(redis: Redis, interval: float = 10.0):
    while True:
        await asyncio.sleep(interval)
        try:
            await redis.sadd("active_workers", QUEUE_NAME)
        except Exception as e:
            pass

async def process_message(message: aio_pika.IncomingMessage, factory: SwarmFactory, config_store: SwarmConfigStore, http_session: aiohttp.ClientSession):
    async with message.process():
        t_arrived = time.time()
        t_arrived_perf = time.perf_counter()

        data = orjson.loads(message.body.decode())
        user_id = data["user_id"]
        thread_id = data["thread_id"]
        message_text = data["content"]
        message_id = data["message_id"]
        ts_seq = data.get("ts_seq", {}) 

        # Fetch swarm config
        t0 = time.perf_counter()
        config = await config_store.get_config(user_id)
        t_config = time.perf_counter() - t0
        if not config:
            return
        
        t0 = time.perf_counter()
        swarm = await factory.build(config)
        t_build = time.perf_counter() - t0
        t0 = time.perf_counter()
        result = await swarm.ainvoke(                                                                                                                                                          
            {"messages": [{"role": "user", "content": message_text}]},                                                                                                                         
            {"configurable": {"thread_id": thread_id}}                                                                                                                                         
        )
        t_invoke = time.perf_counter() - t0

        response = result["messages"][-1].content

        t_total = time.perf_counter() - t_arrived_perf

        ts_seq["core_arrived"] = t_arrived                                                          
        ts_seq["core_config"] = t_config                                                            
        ts_seq["core_build"] = t_build                                                              
        ts_seq["core_invoke"] = t_invoke                                                            
        ts_seq["core_total"] = t_total

        # Send response to callback URL
        if CALLBACK_URL:
            try:
                async with http_session.post(
                    CALLBACK_URL,
                    json={
                        "user_id": user_id,
                        "thread_id": thread_id,
                        "message_id": message_id,
                        "response": response,
                        "ts_seq": ts_seq,
                    }
                ) as resp:
                    resp.raise_for_status()
            except Exception as e:
                pass

async def main():
    # Connect to Redis
    redis = Redis.from_url(REDIS_URL)
    # Connect to PostgreSQL
    pool = AsyncConnectionPool(conninfo=POSTGRES_URL, min_size=1, max_size=5, open=False)
    await pool.open()

    config_store = SwarmConfigStore(pool=pool, cache_enabled=True, cache_max_items=10000, cache_ttl_seconds=300.0)
    saver = HybridSaver(pg_pool=pool, conn_str=POSTGRES_URL)
    await saver.setup()

    # Optionally use fake llm
    llm = FakeListToolChatModel(tool_call_probability=0.3, sleep_time=0.5)
    
    factory = SwarmFactory(pool=pool, cache_enabled=True, cache_max_items=1000, cache_ttl_seconds=300.0, llm=llm, checkpointer=saver)

    # Connect to RabbitMQ
    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    channel = await connection.channel()
    queue = await channel.declare_queue(QUEUE_NAME, durable=False, auto_delete=True)
    # Set prefetch - subject to tuning
    await channel.set_qos(prefetch_count=50)

    await register_worker(redis)
    heartbeat_task = asyncio.create_task(heartbeat(redis))

    http_session = aiohttp.ClientSession()

    await queue.consume(lambda message: process_message(message, factory, config_store, http_session))

    try:
        await asyncio.Future()  # Run forever
    finally:
        heartbeat_task.cancel()
        try:
            await heartbeat_task
        except asyncio.CancelledError:
            pass
        await unregister_worker(redis)  
        await http_session.close()
        await connection.close()
        await pool.close()
        await redis.close()

if __name__ == "__main__":
    asyncio.run(main())