import hashlib
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from src.followup.gguf import identifiers


def string(text):
    raw = text.encode()
    return struct.pack('<Q',len(raw))+raw


class GgufMetadata(unittest.TestCase):
    def test_reads_weight_type_and_hashes_tokenizer_values(self):
        metadata = b'GGUF' + struct.pack('<IQQ',3,0,3)
        metadata += string('general.file_type') + struct.pack('<II',4,7)
        metadata += string('general.name') + struct.pack('<I',8) + string('test')
        token_data = struct.pack('<IIQ',9,8,2) + string('cat') + string('dog')
        metadata += string('tokenizer.ggml.tokens') + token_data
        with TemporaryDirectory() as temp:
            path = Path(temp)/'weights.gguf'
            path.write_bytes(metadata)
            self.assertEqual(identifiers(path), {
                'general.file_type':7,
                'tokenizer.ggml.tokens':hashlib.sha256(token_data).hexdigest()
            })
            path.write_bytes(metadata[:-11])
            with self.assertRaisesRegex(ValueError,'Incomplete'):
                identifiers(path)
