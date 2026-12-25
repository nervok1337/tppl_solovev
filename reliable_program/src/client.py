import asyncio
import struct
import sys


HOST = "84.237.21.36"
TIMEOUT = 1.1
RETRY_DELAY = 0.1
LAYOUTS = {
    5123: struct.Struct(">Qfh"),
    5124: struct.Struct(">Qiii"),
}


async def read_packet(reader, size):
    packet = bytearray()
    while len(packet) < size:
        chunk = await reader.read(4096)
        if not chunk:
            raise asyncio.IncompleteReadError(bytes(packet), size)
        packet.extend(chunk)

    if len(packet) == size and packet[-1] == packet[-2]:
        try:
            async with asyncio.timeout(0.01):
                packet.extend(await reader.read(4096))
        except TimeoutError:
            pass

    long_size = 2 * size - 1
    while size < len(packet) < long_size:
        chunk = await reader.read(4096)
        if not chunk:
            break
        packet.extend(chunk)
    return bytes(packet)


def describe(port, packet):
    values = LAYOUTS[port].unpack_from(packet)
    if port == 5123:
        timestamp, temperature, pressure = values
        return f"t={timestamp}, температура={temperature:.8g}, давление={pressure}"
    timestamp, x, y, z = values
    return f"t={timestamp}, x={x}, y={y}, z={z}"


async def packets(port, size):
    tag = f"[{asyncio.current_task().get_name()}]"
    while True:
        writer = None
        try:
            async with asyncio.timeout(TIMEOUT):
                reader, writer = await asyncio.open_connection(HOST, port)
                writer.write(b"isu_pt")
                await writer.drain()
                reply = await reader.readexactly(7)
                print(tag, "Авторизация:", reply, file=sys.stderr)
                if reply != b"granted":
                    raise ConnectionError("Доступ отклонён")

            while True:
                async with asyncio.timeout(TIMEOUT):
                    writer.write(b"get")
                    await writer.drain()
                    packet = await read_packet(reader, size)

                info = f"{tag} {len(packet)} байт | {describe(port, packet)}"
                data = packet[:size - 1]
                mirrored = len(packet) == 2 * len(data) + 1
                checksum = sum(data) % 256
                if len(packet) != size and not mirrored:
                    print(info, "| Неверная длина. Переподключение", file=sys.stderr)
                elif mirrored and packet[len(data):-1] != data[::-1]:
                    print(info, "| Зеркальная копия повреждена. Переподключение", file=sys.stderr)
                elif checksum != packet[-1]:
                    print(info, f"| Битый пакет: сумма {packet[-1]}, ожидалась {checksum}. Переподключение", file=sys.stderr)
                else:
                    print(info, "| OK, копия отброшена" if mirrored else "| OK", file=sys.stderr)
                    yield data + packet[-1:]
                    continue
                yield None
                break
            continue
        except asyncio.IncompleteReadError as error:
            print(tag, f"Обрыв: получено {len(error.partial)} из {error.expected} байт. Переподключение", file=sys.stderr)
        except TimeoutError:
            print(tag, "Тайм-аут. Переподключение", file=sys.stderr)
        except OSError as error:
            print(tag, error, "| Переподключение", file=sys.stderr)
        finally:
            if writer is not None:
                writer.close()
        await asyncio.sleep(RETRY_DELAY)
