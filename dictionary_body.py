"""Read local length-prefixed XML records from observed macOS dictionary bundles."""
import struct
import zlib

NS = "{http://www.apple.com/DTDs/DictionaryService-1.0.rng}"


def blocks(file):
    file.seek(0x40)
    end = 0x40 + struct.unpack("<I", file.read(4))[0]
    file.seek(0x60)
    while file.tell() < end:
        start = file.tell()
        yield start, read_block(file, end)


def read_block(file, end):
    size, compressed = struct.unpack("<II", file.read(8))
    if size < 8 or file.tell() + size - 4 > end:
        raise ValueError("Invalid Body.data block boundary")
    header = file.read(4)
    # Localized Apple Dictionary records contain one uncompressed entry.
    if header == b"<d:e" and compressed == size - 4 and compressed <= 33554432:
        xml = header + file.read(compressed - 4)
        if len(xml) != compressed or not xml.startswith(b"<d:entry"):
            raise ValueError("Invalid uncompressed entry")
        return struct.pack("<I", len(xml)) + xml
    length, = struct.unpack("<I", header)
    if size != compressed + 4 or not 4 < compressed <= 16777216 or length > 33554432:
        raise ValueError("Unsupported Body.data block")
    decoder = zlib.decompressobj()
    data = decoder.decompress(file.read(size - 8), length + 1)
    if len(data) != length or not decoder.eof:
        raise ValueError("Invalid compressed data")
    return data


def entries(data):
    offset = 0
    while offset < len(data):
        xml, offset = entry_at(data, offset)
        yield offset - len(xml) - 4, xml


def entry_at(data, offset):
    n, = struct.unpack_from("<I", data, offset)
    offset += 4
    xml = data[offset:offset+n]
    if len(xml) != n or not xml.startswith(b"<d:entry"):
        raise ValueError("Unsupported dictionary record")
    return xml, offset + n


def records(file):
    for _, data in blocks(file):
        for _, xml in entries(data):
            yield xml
