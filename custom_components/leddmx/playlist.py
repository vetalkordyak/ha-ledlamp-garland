"""Effect playlist runner (HA-independent, so it can be unit tested)."""
from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

_LOGGER = logging.getLogger(__name__)

MIN_SECONDS = 5


@dataclass(frozen=True)
class Step:
    key: str
    seconds: int


def build_steps(items: Sequence, seconds: int) -> list[Step]:
    """Items are keys or {"effect": key, "seconds": n}; `seconds` is the default."""
    steps: list[Step] = []
    for item in items:
        if isinstance(item, dict):
            key = str(item.get("effect") or item.get("key") or "")
            secs = int(item.get("seconds") or seconds)
        else:
            key, secs = str(item), int(seconds)
        if key:
            steps.append(Step(key, max(MIN_SECONDS, secs)))
    return steps


class PlaylistRunner:
    """Plays steps in a loop by calling `apply(key)`; never raises out of the loop."""

    def __init__(
        self,
        apply: Callable[[str], Awaitable[None]],
        on_change: Callable[[], None],
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._apply = apply
        self._on_change = on_change
        self._sleep = sleep
        self._task: asyncio.Task | None = None
        self.name: str | None = None
        self.current: Step | None = None
        self._skip = asyncio.Event()

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def start(self, name: str, steps: list[Step], shuffle: bool = False) -> None:
        self.stop(notify=False)
        if not steps:
            raise ValueError("playlist is empty")
        self.name = name
        self._skip = asyncio.Event()
        self._task = asyncio.get_running_loop().create_task(
            self._run(list(steps), shuffle), name=f"leddmx playlist {name}"
        )
        self._on_change()

    def stop(self, notify: bool = True) -> None:
        task, self._task = self._task, None
        if task and not task.done():
            task.cancel()
        was = self.name is not None
        self.name = None
        self.current = None
        if notify and was:
            self._on_change()

    def next(self) -> None:
        self._skip.set()

    async def _wait(self, seconds: float) -> None:
        sleeper = asyncio.ensure_future(self._sleep(seconds))
        skipper = asyncio.ensure_future(self._skip.wait())
        try:
            await asyncio.wait({sleeper, skipper}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for fut in (sleeper, skipper):
                fut.cancel()
        self._skip.clear()

    async def _run(self, steps: list[Step], shuffle: bool) -> None:
        failures = 0
        while True:
            order = random.sample(steps, len(steps)) if shuffle else steps
            for step in order:
                self.current = step
                self._on_change()
                try:
                    await self._apply(step.key)
                    failures = 0
                except asyncio.CancelledError:
                    raise
                except Exception as err:  # noqa: BLE001 - keep playing
                    failures += 1
                    _LOGGER.warning("Playlist %s: %s failed: %s", self.name, step.key, err)
                    if failures >= len(steps) * 3:
                        _LOGGER.error("Playlist %s stopped: garland unreachable", self.name)
                        self.name = None
                        self.current = None
                        self._task = None
                        self._on_change()
                        return
                await self._wait(step.seconds)
