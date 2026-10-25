"""One shared event loop for in-process async tests: motor binds to the first loop it's used on."""
import asyncio

LOOP = asyncio.new_event_loop()
