import argparse
import asyncio
import math
import sys

from src.collector import SERVERS, Stats, collect


async def main(duration):
    loop = asyncio.get_running_loop()
    start = loop.time()
    deadline = start + duration
    stats = [Stats() for _ in SERVERS]
    collection = asyncio.gather(
        *(collect(*server, deadline, s) for server, s in zip(SERVERS, stats))
    )
    # if sys.stderr.isatty():
    #     while True:
    #         elapsed = duration if collection.done() else int(loop.time() - start)
    #         print(
    #             f"Время: {elapsed:g} с\n"
    #             f"Температура и давление: {stats[0].saved}\n"
    #             f"Ускорение: {stats[1].saved}",
    #             file=sys.stderr, flush=True,
    #         )
    #         if collection.done():
    #             break
    #         await asyncio.wait([collection], timeout=1)

    #         print("\033[3F", end="", file=sys.stderr)
    await collection

    for number, s in enumerate(stats, start=1):
        print(f"server{number}: received={s.received}, valid={s.valid}, saved={s.saved}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сбор показаний двух датчиков")
    parser.add_argument("--duration", type=float, default=60, help="время сбора в секундах (по умолчанию 60)")
    args = parser.parse_args()
    if not math.isfinite(args.duration) or args.duration <= 0:
        parser.error("--duration должно быть конечным положительным числом")
    asyncio.run(main(args.duration))
