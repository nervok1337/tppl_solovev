import asyncio
import csv
import struct
from dataclasses import dataclass

from .client import packets


CONNECTIONS = 4
SERVERS = (
    (5123, struct.Struct(">Qfh"), "temp_pressure.csv", ("timestamp_us", "temperature", "pressure")),
    (5124, struct.Struct(">Qiii"), "accel.csv", ("timestamp_us", "x", "y", "z")),
)


@dataclass
class Stats:
    received: int = 0
    valid: int = 0
    saved: int = 0


async def collect(port, layout, filename, header, deadline, stats):
    seen = set()

    async def worker():
        async for packet in packets(port, layout.size + 1):
            stats.received += 1
            data = packet[:-1]
            if sum(data) % 256 != packet[-1]:
                continue
            stats.valid += 1
            if data in seen:
                continue

            rows.writerow(layout.unpack(data))
            file.flush()
            seen.add(data)
            stats.saved += 1

    with open(filename, "w", encoding="utf-8", newline="") as file:
        rows = csv.writer(file)
        rows.writerow(header)
        file.flush()
        try:
            async with asyncio.timeout_at(deadline):
                async with asyncio.TaskGroup() as group:
                    for _ in range(CONNECTIONS):
                        group.create_task(worker())
        except TimeoutError:
            pass
