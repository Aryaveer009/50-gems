"""How Half B connects to Upstox: the price loader's safe connection, plus our program's name.

Upstox's front door (Cloudflare) answers HTTP 403, "Error 1010", to Python's default name, before
it looks at the key. A request that names the program is let through.
"""

from collections.abc import Callable

from gems.upstox_prices import _NO_REDIRECTS, BASE_URL, http_fetch

PROGRAM = "50-gems"  # sent as the User-Agent. It says nothing about who is running it.


def _named_open(request, timeout):
    request.add_header("User-Agent", PROGRAM)
    return _NO_REDIRECTS.open(request, timeout=timeout)  # a redirect is still refused


def named_fetch(token: str, base_url: str = BASE_URL) -> Callable[[str], str]:
    return http_fetch(token, opener=_named_open, base_url=base_url)
