import asyncio
import csv
import io
import struct
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import main
from src import client, collector


def packet(fmt, *values):
    data = struct.pack(fmt, *values)
    return data + bytes([sum(data) % 256])


class SensorTests(unittest.IsolatedAsyncioTestCase):
    async def test_parallel_collection(self):
        first = packet(">Qfh", 100, 21.5, 1000)
        second = packet(">Qfh", 100, 21.5, 1001)
        broken = first[:-1] + bytes([first[-1] ^ 1])
        accel = packet(">Qiii", 200, -1, 0, 3)
        writers = []
        attempts = {5123: 0, 5124: 0}

        async def connect(host, port):
            attempts[port] += 1
            reader = asyncio.StreamReader()
            writer = Mock(drain=AsyncMock())
            writers.append(writer)
            reader.feed_data(b"granted")
            if port == 5123:
                reader.feed_data(first + broken + second)
            elif attempts[port] == 1:
                reader.feed_data(accel[:5])
                reader.feed_eof()
            else:
                reader.feed_data(accel[:3])
                asyncio.get_running_loop().call_soon(reader.feed_data, accel[3:])
            # Следующий запрос остаётся без ответа до конца сбора.
            return reader, writer

        with tempfile.TemporaryDirectory() as folder:
            servers = [(p, fmt, Path(folder) / name, h) for p, fmt, name, h in main.SERVERS]
            output = io.StringIO()
            terminal = io.StringIO()
            terminal.isatty = lambda: True
            with (
                patch.object(main.sys, "stderr", terminal),
                patch.object(main, "SERVERS", servers),
                patch.object(collector, "CONNECTIONS", 2),
                patch.object(client, "RETRY_DELAY", 0.001),
                patch.object(asyncio, "open_connection", connect),
                redirect_stdout(output),
            ):
                await main.main(0.15)

            self.assertEqual(terminal.getvalue(), (
                "Время: 0 с\nТемпература и давление: 0\nУскорение: 0\n"
                "\033[3FВремя: 0.15 с\nТемпература и давление: 2\nУскорение: 1\n"
            ))
            self.assertEqual(output.getvalue().splitlines(), [
                "server1: received=6, valid=4, saved=2",
                "server2: received=2, valid=2, saved=1",
            ])
            with servers[0][2].open(newline="") as file:
                self.assertEqual(list(csv.reader(file)), [
                    ["timestamp_us", "temperature", "pressure"],
                    ["100", "21.5", "1000"],
                    ["100", "21.5", "1001"],
                ])
            with servers[1][2].open(newline="") as file:
                self.assertEqual(list(csv.reader(file)), [
                    ["timestamp_us", "x", "y", "z"],
                    ["200", "-1", "0", "3"],
                ])
            for writer in writers:
                self.assertEqual(writer.write.call_args_list[0].args, (b"isu_pt",))
                self.assertEqual(writer.write.call_args_list[1].args, (b"get",))
                writer.close.assert_called_once()

    async def test_retry_after_timeout_and_refused_connection(self):
        packet_data = packet(">Qiii", 123, 1, 2, 3)
        stalled = asyncio.StreamReader()
        working = asyncio.StreamReader()
        working.feed_data(b"granted" + packet_data)
        writers = [Mock(drain=AsyncMock()) for _ in range(2)]
        responses = [ConnectionRefusedError(), (stalled, writers[0]), (working, writers[1])]
        with (
            patch.object(asyncio, "open_connection", side_effect=responses),
            patch.object(client, "TIMEOUT", 0.03),
            patch.object(client, "RETRY_DELAY", 0.001),
        ):
            stream = client.packets(5124, len(packet_data))
            self.assertEqual(await asyncio.wait_for(anext(stream), 1), packet_data)
            await stream.aclose()
            for writer in writers:
                writer.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
