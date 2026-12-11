"""BLAKE3, the hash, in the standard library's Python: enough to name a file for an upload.

Cloudflare Pages names each file of a site by a BLAKE3 hash, and Python's
`hashlib` has no BLAKE3. This is the plain hash only, with an output of 32 bytes:
no key, no derived key and no longer output. It follows the BLAKE3 paper, and the
tests hold it to the test vectors that the BLAKE3 team publishes.

It is slow, as Python is: about a second for each megabyte.
"""

from __future__ import annotations

import struct

MASK = 0xFFFFFFFF
BLOCK = 64
CHUNK = 1024
CHUNK_START = 1
CHUNK_END = 2
PARENT = 4
ROOT = 8
IV = (
    0x6A09E667,
    0xBB67AE85,
    0x3C6EF372,
    0xA54FF53A,
    0x510E527F,
    0x9B05688C,
    0x1F83D9AB,
    0x5BE0CD19,
)
PERMUTATION = (2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8)
ROUNDS = 7
WORDS = struct.Struct("<16I")
HALF = struct.Struct("<8I")

Words = tuple[int, ...]


def _schedule() -> tuple[Words, ...]:
    """Return which word of the message each step of each round takes."""
    order: Words = tuple(range(16))
    rounds = []
    for _ in range(ROUNDS):
        rounds.append(order)
        order = tuple(order[index] for index in PERMUTATION)
    return tuple(rounds)


SCHEDULE = _schedule()


def compress(value: Words, m: Words, counter: int, length: int, flags: int) -> Words:  # noqa: PLR0915  (the eight mixing steps of a round are written out, for speed)
    """Return the first eight words that the compression function gives.

    `value` is the chaining value, `m` the sixteen words of a block, `counter`
    the number of the chunk, `length` how many bytes of the block are input, and
    `flags` says where the block stands.
    """
    v0, v1, v2, v3, v4, v5, v6, v7 = value
    v8, v9, v10, v11 = IV[0], IV[1], IV[2], IV[3]
    v12, v13, v14, v15 = counter & MASK, (counter >> 32) & MASK, length, flags
    for s in SCHEDULE:
        v0 = (v0 + v4 + m[s[0]]) & MASK
        v12 ^= v0
        v12 = (v12 >> 16 | v12 << 16) & MASK
        v8 = (v8 + v12) & MASK
        v4 ^= v8
        v4 = (v4 >> 12 | v4 << 20) & MASK
        v0 = (v0 + v4 + m[s[1]]) & MASK
        v12 ^= v0
        v12 = (v12 >> 8 | v12 << 24) & MASK
        v8 = (v8 + v12) & MASK
        v4 ^= v8
        v4 = (v4 >> 7 | v4 << 25) & MASK
        v1 = (v1 + v5 + m[s[2]]) & MASK
        v13 ^= v1
        v13 = (v13 >> 16 | v13 << 16) & MASK
        v9 = (v9 + v13) & MASK
        v5 ^= v9
        v5 = (v5 >> 12 | v5 << 20) & MASK
        v1 = (v1 + v5 + m[s[3]]) & MASK
        v13 ^= v1
        v13 = (v13 >> 8 | v13 << 24) & MASK
        v9 = (v9 + v13) & MASK
        v5 ^= v9
        v5 = (v5 >> 7 | v5 << 25) & MASK
        v2 = (v2 + v6 + m[s[4]]) & MASK
        v14 ^= v2
        v14 = (v14 >> 16 | v14 << 16) & MASK
        v10 = (v10 + v14) & MASK
        v6 ^= v10
        v6 = (v6 >> 12 | v6 << 20) & MASK
        v2 = (v2 + v6 + m[s[5]]) & MASK
        v14 ^= v2
        v14 = (v14 >> 8 | v14 << 24) & MASK
        v10 = (v10 + v14) & MASK
        v6 ^= v10
        v6 = (v6 >> 7 | v6 << 25) & MASK
        v3 = (v3 + v7 + m[s[6]]) & MASK
        v15 ^= v3
        v15 = (v15 >> 16 | v15 << 16) & MASK
        v11 = (v11 + v15) & MASK
        v7 ^= v11
        v7 = (v7 >> 12 | v7 << 20) & MASK
        v3 = (v3 + v7 + m[s[7]]) & MASK
        v15 ^= v3
        v15 = (v15 >> 8 | v15 << 24) & MASK
        v11 = (v11 + v15) & MASK
        v7 ^= v11
        v7 = (v7 >> 7 | v7 << 25) & MASK
        v0 = (v0 + v5 + m[s[8]]) & MASK
        v15 ^= v0
        v15 = (v15 >> 16 | v15 << 16) & MASK
        v10 = (v10 + v15) & MASK
        v5 ^= v10
        v5 = (v5 >> 12 | v5 << 20) & MASK
        v0 = (v0 + v5 + m[s[9]]) & MASK
        v15 ^= v0
        v15 = (v15 >> 8 | v15 << 24) & MASK
        v10 = (v10 + v15) & MASK
        v5 ^= v10
        v5 = (v5 >> 7 | v5 << 25) & MASK
        v1 = (v1 + v6 + m[s[10]]) & MASK
        v12 ^= v1
        v12 = (v12 >> 16 | v12 << 16) & MASK
        v11 = (v11 + v12) & MASK
        v6 ^= v11
        v6 = (v6 >> 12 | v6 << 20) & MASK
        v1 = (v1 + v6 + m[s[11]]) & MASK
        v12 ^= v1
        v12 = (v12 >> 8 | v12 << 24) & MASK
        v11 = (v11 + v12) & MASK
        v6 ^= v11
        v6 = (v6 >> 7 | v6 << 25) & MASK
        v2 = (v2 + v7 + m[s[12]]) & MASK
        v13 ^= v2
        v13 = (v13 >> 16 | v13 << 16) & MASK
        v8 = (v8 + v13) & MASK
        v7 ^= v8
        v7 = (v7 >> 12 | v7 << 20) & MASK
        v2 = (v2 + v7 + m[s[13]]) & MASK
        v13 ^= v2
        v13 = (v13 >> 8 | v13 << 24) & MASK
        v8 = (v8 + v13) & MASK
        v7 ^= v8
        v7 = (v7 >> 7 | v7 << 25) & MASK
        v3 = (v3 + v4 + m[s[14]]) & MASK
        v14 ^= v3
        v14 = (v14 >> 16 | v14 << 16) & MASK
        v9 = (v9 + v14) & MASK
        v4 ^= v9
        v4 = (v4 >> 12 | v4 << 20) & MASK
        v3 = (v3 + v4 + m[s[15]]) & MASK
        v14 ^= v3
        v14 = (v14 >> 8 | v14 << 24) & MASK
        v9 = (v9 + v14) & MASK
        v4 ^= v9
        v4 = (v4 >> 7 | v4 << 25) & MASK
    return (v0 ^ v8, v1 ^ v9, v2 ^ v10, v3 ^ v11, v4 ^ v12, v5 ^ v13, v6 ^ v14, v7 ^ v15)


def _blocks(chunk: bytes) -> list[tuple[Words, int]]:
    """Return the blocks of a chunk as words, each with its length, the last one padded."""
    found = []
    for start in range(0, max(len(chunk), 1), BLOCK):
        block = chunk[start : start + BLOCK]
        found.append((WORDS.unpack(block.ljust(BLOCK, b"\0")), len(block)))
    return found


def _chunk(chunk: bytes, counter: int, last: int) -> Words:
    """Return the chaining value of a chunk. `last` is ROOT for a chunk that is the whole input."""
    value: Words = IV
    blocks = _blocks(chunk)
    for index, (words, length) in enumerate(blocks):
        flags = CHUNK_START if index == 0 else 0
        if index == len(blocks) - 1:
            flags |= CHUNK_END | last
        value = compress(value, words, counter, length, flags)
    return value


def _parent(left: Words, right: Words, last: int) -> Words:
    return compress(IV, left + right, 0, BLOCK, PARENT | last)


def digest(data: bytes) -> bytes:
    """Return the BLAKE3 hash of some bytes: 32 bytes."""
    count = max(1, -(-len(data) // CHUNK))
    if count == 1:
        return HALF.pack(*_chunk(data, 0, ROOT))
    # Each finished chunk joins the subtrees before it that are as large as its own.
    stack: list[Words] = []
    for index in range(count - 1):
        value = _chunk(data[index * CHUNK : (index + 1) * CHUNK], index, 0)
        done = index + 1
        while done % 2 == 0:
            value = _parent(stack.pop(), value, 0)
            done //= 2
        stack.append(value)
    # The last chunk closes every subtree that is still open, and the last join is the root.
    value = _chunk(data[(count - 1) * CHUNK :], count - 1, 0)
    while len(stack) > 1:
        value = _parent(stack.pop(), value, 0)
    return HALF.pack(*_parent(stack.pop(), value, ROOT))


def hexdigest(data: bytes) -> str:
    """Return the BLAKE3 hash of some bytes, in hexadecimal."""
    return digest(data).hex()
