"""One in-memory performance loop. InstrumentSession serializes access."""
from __future__ import annotations

from bisect import bisect_left
from dataclasses import replace
from operator import itemgetter
from typing import Callable

from .events import Bend, InstrumentEvent, NoteOn


class NoteLoop:
    MAX_MS = 60_000

    def __init__(self) -> None:
        self.state = "empty"
        self._events: list[tuple[float, NoteOn | Bend]] = []
        self._voices: set[int] = set()
        self._start = self._duration = 0.0
        self._cursor = self._cycle = 0

    def record(self, now: float) -> None:
        if self.state == "empty":
            self.state = "recording"
            self._start = now

    def capture(self, event: InstrumentEvent, now: float) -> None:
        offset = now - self._start
        if self.state != "recording" or not 0 <= offset < self.MAX_MS:
            return
        # Negative string indices keep loop re-plucks independent of live strings.
        # Negative voice IDs below -4 are separate from both live notes and the test tone.
        if isinstance(event, NoteOn):
            self._voices.add(event.note_id)
            replay = replace(event, string=-1 - event.string, note_id=-5 - event.note_id, t_ms=float("nan"))
        elif isinstance(event, Bend) and event.voice in self._voices:
            replay = replace(event, voice=-5 - event.voice, t_ms=float("nan"))
        else:
            return
        self._events.append((offset, replay))

    def stop(self, now: float) -> None:
        if self.state == "recording":
            self._duration = max(1.0, min(self.MAX_MS, now - self._start))
        self.state = "ready" if self._events else "empty"

    def play(self, now: float) -> None:
        if self.state == "recording":
            self.stop(now)
        if self.state == "ready":
            self.state = "playing"
            self._start = self._last_tick = now
            self._cursor = self._cycle = 0

    def clear(self) -> None:
        self._events.clear()
        self._voices.clear()
        self.state = "empty"

    def tick(self, now: float, send: Callable[[InstrumentEvent], None]) -> None:
        elapsed = now - self._start
        if self.state == "recording" and elapsed >= self.MAX_MS:
            self.stop(now)
        if self.state != "playing":
            return
        cycle, phase = divmod(elapsed, self._duration)
        if now - self._last_tick > 150:
            # Resume at the current beat after a suspended or blocked GUI.
            self._cursor = bisect_left(self._events, phase, key=itemgetter(0))
            self._cycle = int(cycle)
        elif cycle != self._cycle:
            # A timer tick can straddle the seam. After a long stall skip missed cycles.
            if cycle == self._cycle + 1:
                self._emit_until(self._duration, send)
            self._cycle, self._cursor = int(cycle), 0
        self._emit_until(phase, send)
        self._last_tick = now

    def _emit_until(self, offset: float, send: Callable[[InstrumentEvent], None]) -> None:
        while self._cursor < len(self._events):
            when, event = self._events[self._cursor]
            if when > offset:
                break
            send(event)
            self._cursor += 1
