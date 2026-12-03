"""Read the GGUF v3 identifiers used to compare local pilot model metadata."""
import hashlib
import struct

FIXED_SIZE = {0:1, 1:1, 2:2, 3:2, 4:4, 5:4, 6:4, 7:1, 10:8, 11:8, 12:8}


def read_exact(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError('Incomplete GGUF header')
    return data


def integer(stream, fmt):
    return struct.unpack(fmt, read_exact(stream, struct.calcsize(fmt)))[0]


def string(stream):
    return read_exact(stream, integer(stream,'<Q'))


def skip_value(stream, value_type):
    if value_type in FIXED_SIZE:
        stream.seek(FIXED_SIZE[value_type], 1)
    elif value_type == 8:
        stream.seek(integer(stream,'<Q'), 1)
    elif value_type == 9:
        element_type = integer(stream,'<I')
        count = integer(stream,'<Q')
        if element_type in FIXED_SIZE:
            stream.seek(count*FIXED_SIZE[element_type], 1)
        elif element_type == 8:
            for _ in range(count):
                stream.seek(integer(stream,'<Q'), 1)
        else:
            raise ValueError(f'Unsupported GGUF array type {element_type}')
    else:
        raise ValueError(f'Unsupported GGUF metadata type {value_type}')


def identifiers(path):
    with path.open('rb') as stream:
        if read_exact(stream,4) != b'GGUF' or integer(stream,'<I') != 3:
            raise ValueError('Expected GGUF v3 in little-endian format')
        integer(stream,'<Q')  # Tensor count, independent of metadata entry count.
        count = integer(stream,'<Q')
        metadata = {}
        for _ in range(count):
            key = string(stream).decode()
            value_type = integer(stream,'<I')
            start = stream.tell()
            skip_value(stream,value_type)
            end = stream.tell()
            if key == 'general.file_type' or key.startswith('tokenizer.'):
                if key in metadata:
                    raise ValueError(f'Duplicate GGUF metadata key {key}')
                stream.seek(start)
                raw = read_exact(stream,end-start)
                metadata[key] = (struct.unpack('<I',raw)[0] if key == 'general.file_type'
                                 else hashlib.sha256(struct.pack('<I',value_type)+raw).hexdigest())
        return metadata
