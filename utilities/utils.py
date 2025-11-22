# import logging
# from loguru import logger
# import httpx
# import asyncio

# # Configure loguru (and route to standard logging)
# logger.add(
#     "logs/agent-{time:YYYY-MM-DD}.log",
#     rotation="10 MB",
#     retention="14 days",
#     level="DEBUG",
# )

# # Async HTTP client to call agents
# async_client = httpx.AsyncClient()


# # Graceful close function (call on shutdown)
# async def close_clients():
#     await async_client.aclose()
