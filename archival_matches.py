"""Render additional indexed dates only with complete, byte-verified evidence."""

import base64
from collections import defaultdict
from hashlib import sha1, sha256

from build_history import file_for, key
from build_site import body_for
from collect import alias


def location(url):
    host, path, args = key(url)
    if path == "/dic/index.cgi" and not args:
        # These seven unparameterized CGI addresses replay the frameset.
        # Reuse still requires a byte-for-byte match to each target digest.
        path = "/dic/"
    if path in ("/index.shtml", "/fc/index.shtml"):
        path = path.removesuffix("index.shtml")
    return host, path


def resolve_dates(past, rows, gif_info, cache):
    """Use a local payload for another date or query when the indexed SHA-1 matches.

    Restrict reuse to the original board script or the equivalent index path.
    An identical empty form is never evidence of a message at its URL.
    """
    choices = defaultdict(list)
    for address, (meta, _) in sorted(past.items()):
        if address not in rows or meta.get("identical_source"):
            continue
        if meta["received_sha1_base32"] == rows[address][5]:
            choices[location(meta["original_url"]), rows[address][5]].append(address)
    output = {}
    for address, row in sorted(rows.items()):
        if address in past:
            continue
        stamp, url, expected = row[1], row[2], row[5]
        site = location(url)
        if site[0] != "www.century.st":
            continue
        options = choices.get((site, expected), [])
        image = gif_info.get(expected)
        if image:
            options = [a for a in image["sources"] if location(rows[a][2]) == site]
        if not options:
            continue
        source = min(options, key=lambda a: (abs(int(rows[a][1]) - int(stamp)), a))
        meta, path = past[source]
        data = body_for((meta, path))
        method = "quotation" if "derived_from" in meta else "matching_bytes"
        if image:
            method = "gif_lf"
            data += bytes.fromhex(image["append_hex"])
            path = cache / alias(address)
            path.write_bytes(data)
        if base64.b32encode(sha1(data).digest()).decode() != expected:
            raise ValueError("Unverified payload at " + address)
        mime = meta["headers"]["content-type"]
        if mime.split(";")[0] != row[3]:
            raise ValueError("Different content types at " + address)
        # Only retain metadata relevant to rendering. The original HTTP exchange
        # belongs to the source and must never be attributed to this other date.
        view = dict(
            url=address,
            original_url=url,
            capture_utc=stamp,
            status=200,
            received_sha1_base32=expected,
            cdx_sha1=expected,
            size=len(data),
            sha256=sha256(data).hexdigest(),
            headers={"content-type": mime},
            identical_source=source,
            verified_date=method,
        )
        if "decoded_sha256" in meta:
            view["headers"]["content-encoding"] = "gzip"
            view["decoded_sha256"] = meta["decoded_sha256"]
            view["decoded_size"] = meta["decoded_size"]
        view["file"] = file_for(address, view, render_banners=True)
        past[address] = view, path
        output[address] = dict(
            source=source,
            method=method,
            cdx_sha1=expected,
            sha256=view["sha256"],
            file=view["file"],
        )
    return output
