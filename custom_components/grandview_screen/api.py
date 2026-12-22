"""Client for the HTTP API built into Grandview projector screens."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import json
from typing import Any

import aiohttp
from yarl import URL

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=10)


class GrandviewError(Exception):
    """The screen could not be reached or gave an unexpected answer."""


@dataclass(frozen=True)
class ScreenInfo:
    """What the screen reports about itself."""

    id: str
    name: str
    version: str | None
    status: str


class GrandviewClient:
    """Talk to one screen."""

    def __init__(self, session: aiohttp.ClientSession, host: str) -> None:
        """Initialise the client."""
        self._session = session
        self._host = host
        # The controller is a small embedded device: one request at a time.
        self._lock = asyncio.Lock()

    async def get_info(self) -> ScreenInfo:
        """Read the identity and current status of the screen."""
        data = await self._get("GetDevInfoList.js")
        # Error messages must not include the payload: it contains the
        # screen's passwords in clear text.
        try:
            # The list can include other screens, so pick the one we asked.
            device = next(
                dev for dev in data["devInfo"] if dev["ip"] == data["currentIp"]
            )
            return ScreenInfo(
                id=str(device["id"]),
                name=device.get("name") or "Grandview Screen",
                version=device.get("ver"),
                status=str(device["status"]),
            )
        except (KeyError, TypeError, AttributeError, StopIteration) as err:
            raise GrandviewError("Unexpected device information") from err

    async def open(self) -> str:
        """Open the screen and return the new status."""
        return await self._command("Open.js")

    async def close(self) -> str:
        """Close the screen and return the new status."""
        return await self._command("Close.js")

    async def stop(self) -> str:
        """Stop the screen and return the new status."""
        return await self._command("Stop.js")

    async def _command(self, path: str) -> str:
        data = await self._get(path, {"a": "100"})
        try:
            return str(data["status"])
        except (KeyError, TypeError) as err:
            raise GrandviewError(f"Unexpected answer to {path}") from err

    async def _get(self, path: str, query: dict[str, str] | None = None) -> Any:
        try:
            url = URL.build(
                scheme="http", host=self._host, path=f"/{path}", query=query
            )
            async with (
                self._lock,
                self._session.get(url, timeout=REQUEST_TIMEOUT) as response,
            ):
                response.raise_for_status()
                # JSON is served as text/html, so decode it ourselves.
                body = await response.read()
            return json.loads(body.decode("utf-8", errors="replace"))
        except (aiohttp.ClientError, TimeoutError) as err:
            raise GrandviewError(
                f"Cannot reach screen at {self._host}: {type(err).__name__}"
            ) from err
        except ValueError as err:
            raise GrandviewError(f"Invalid address or answer for {path}") from err
