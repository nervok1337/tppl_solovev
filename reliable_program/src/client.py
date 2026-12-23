import asyncio


HOST = "84.237.21.36"
TIMEOUT = 5
RETRY_DELAY = 0.1


async def packets(port, size):
    while True:
        writer = None
        try:
            async with asyncio.timeout(TIMEOUT):
                reader, writer = await asyncio.open_connection(HOST, port)
                writer.write(b"isu_pt")
                await writer.drain()
                if await reader.readexactly(7) != b"granted":
                    raise ConnectionError("Доступ отклонён")

            while True:
                async with asyncio.timeout(TIMEOUT):
                    writer.write(b"get")
                    await writer.drain()
                    packet = await reader.readexactly(size)
                yield packet
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            if writer is not None:
                writer.close()
        await asyncio.sleep(RETRY_DELAY)
