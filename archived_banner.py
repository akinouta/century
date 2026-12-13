"""Read the embedded still from the archived 2006 campaign banner without running Flash."""

import zlib
from hashlib import sha256
from urllib.parse import urlsplit

BANNERS = {
    "c7932001a5015c21dd4ab8cee854acacf46a9b94b50997956692c442b937e3b9": (
        "17b4c16acbaf76936c1cdb412f92151d167c23bc1ba61aefcb28b12794807f80",
        "サンキュー！",
    ),
    "fd841e316800bad1aa7aba1eb6b96caa9de5982a6429b63982fc5dd1b87e5240": (
        "c0057f11e842864e6edb6478379a78f801479b1382cc7acaf8b8626a9eb33245",
        "大切な約束／もう1つの約束",
    ),
}


def is_banner(url):
    parts = urlsplit(url)
    return (
        parts.hostname == "www.kawashimaai.com"
        and parts.path == "/campaign/thankyou_banner/img/250x250.swf"
    )


def banner_bitmap(raw):
    """Combine the SWF JPEGTables and DefineBits records without recompression."""
    source = sha256(raw).hexdigest()
    if source not in BANNERS or raw[:3] != b"CWS":
        raise ValueError("Unrecognized banner")
    size = int.from_bytes(raw[4:8], "little")
    movie = raw[:8] + zlib.decompressobj().decompress(raw[8:], size)
    if len(movie) != size:
        raise ValueError("Unexpected SWF length")
    # Skip the variable-length RECT, frame rate and frame count.
    offset = 8 + (5 + 4 * (movie[8] >> 3) + 7) // 8 + 4
    tags = {}
    while offset + 2 <= len(movie):
        header = int.from_bytes(movie[offset : offset + 2], "little")
        offset += 2
        kind, length = divmod(header, 64)
        if length == 63:
            length = int.from_bytes(movie[offset : offset + 4], "little")
            offset += 4
        if kind in (6, 8):
            tags[kind] = movie[offset : offset + length]
        offset += length
        if kind == 0:
            break
    # Drop the first record's EOI and the second record's character ID and SOI.
    image = tags[8][:-2] + tags[6][4:]
    if sha256(image).hexdigest() != BANNERS[source][0]:
        raise ValueError("Invalid embedded campaign image")
    return image, BANNERS[source][1]
