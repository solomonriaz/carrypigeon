"""Send messages through a network whose members rarely meet.

Picture rescue teams in a valley without phone coverage. Two radios can talk only while they are
close to each other, and there may never be a moment when sender and receiver are connected, not even
through others. A message then has to be carried: someone takes it along, and hands it over later.

The question at every meeting is who should get a copy. Too few copies arrive late or never, and too
many fill up the short time a meeting lasts.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import NamedTuple

import numpy as np


class Meeting(NamedTuple):
    time: float
    a: int
    b: int
    room: int  # how many messages can change hands, both directions together


class Message(NamedTuple):
    id: int
    source: int
    target: int
    created: float
    expires: float = float("inf")  # nobody needs it after this, so everyone throws it away


class Pass(NamedTuple):
    giver: int
    message: Message
    keep: bool = True  # does the giver keep a copy?


@dataclass
class Result:
    arrived: dict[int, float] = field(default_factory=dict)  # message id -> time
    passes: int = 0


def simulate(router: Router, meetings: Sequence[Meeting], messages: Iterable[Message], missed: frozenset[int] = frozenset()) -> Result:  # fmt: skip
    """Runs through the meetings in order. `missed` has the numbers of meetings that do not take
    place although a plan may have counted on them."""
    result, held = Result(), defaultdict(dict)  # person -> message id -> message
    waiting = sorted(messages, key=lambda m: (m.created, m.id), reverse=True)
    router.start(meetings)
    for number, meeting in enumerate(meetings):
        while waiting and waiting[-1].created <= meeting.time:
            message = waiting.pop()
            held[message.source][message.id] = message
            router.created(message)
        for person in (meeting.a, meeting.b):
            for message in [m for m in held[person].values() if m.expires < meeting.time]:
                del held[person][message.id]
        if number in missed:
            router.missed(number, meeting, held)
            continue
        room, a, b = meeting.room, meeting.a, meeting.b
        router.met(meeting)
        for giver, taker in ((a, b), (b, a)):  # the receiver may have it already, from someone else
            for message in list(held[giver].values()):
                if message.target == taker and message.id in result.arrived:
                    del held[giver][message.id]
        for giver, message, keep in router.choose(number, meeting, held):
            if room == 0:
                break
            taker = b if giver == a else a
            if message.id not in held[giver] or message.id in held[taker]:
                raise ValueError(f"{giver} cannot pass message {message.id} to {taker}")
            room -= 1
            result.passes += 1
            if not keep:
                del held[giver][message.id]
            router.passed(message, giver, taker, keep)
            if taker == message.target:
                result.arrived.setdefault(message.id, meeting.time)
                held[giver].pop(message.id, None)
            else:
                held[taker][message.id] = message
    return result


def earliest(meetings: Sequence[Meeting], source: int, target: int, created: float, room: Sequence[int] | None = None, after: int = 0) -> list[int] | None:  # fmt: skip
    """The meetings that bring a message to its target as early as possible, or None.

    One pass over the meetings in order of time is enough: whoever has the message by then can hand
    it over. Meetings without room are skipped.
    """
    via: dict[int, int | None] = {source: None}  # person -> the meeting where they got it
    for number in range(after, len(meetings)):
        time, a, b, size = meetings[number]
        if time < created or (size if room is None else room[number]) <= 0 or (a in via) == (b in via):  # fmt: skip
            continue
        taker = b if a in via else a
        via[taker] = number
        if taker == target:
            path, person = [], target
            while (step := via[person]) is not None:
                path.append(step)
                person = meetings[step].a if meetings[step].b == person else meetings[step].b
            return path[::-1]
    return None


class Router:
    """Gives a message only to the person it is for."""

    def start(self, meetings: Sequence[Meeting]) -> None: ...
    def created(self, message: Message) -> None: ...
    def met(self, meeting: Meeting) -> None: ...
    def missed(self, number: int, meeting: Meeting, held: dict) -> None: ...
    def passed(self, message: Message, giver: int, taker: int, keep: bool) -> None: ...

    def choose(self, number: int, meeting: Meeting, held: dict) -> list[Pass]:
        """What should change hands, the most important first."""
        a, b = meeting.a, meeting.b
        new = [
            (g, t, m) for g, t in ((a, b), (b, a)) for m in held[g].values() if m.id not in held[t]
        ]
        direct = [Pass(g, m, keep=False) for g, t, m in new if m.target == t]
        others = [(g, t, m) for g, t, m in new if m.target != t]
        return direct + self.spread(others)

    def spread(self, others: list[tuple[int, int, Message]]) -> list[Pass]:
        return []


Direct = Router


class Epidemic(Router):
    """Copies everything to everyone, as in Vahdat and Becker (2000)."""

    def start(self, meetings: Sequence[Meeting]) -> None:
        self.given: dict[tuple[int, int], int] = defaultdict(int)

    def passed(self, message: Message, giver: int, taker: int, keep: bool) -> None:
        self.given[giver, message.id] += 1

    def spread(self, others: list[tuple[int, int, Message]]) -> list[Pass]:
        # First what this person has handed out the least, so that every message gets its turn.
        order = sorted(others, key=lambda x: (self.given[x[0], x[2].id], x[2].id))
        return [Pass(giver, message) for giver, _, message in order]


class Spray(Router):
    """Starts with a fixed number of copies and halves them at every meeting. The last copy waits
    for the target. This is binary spray and wait by Spyropoulos et al. (2005)."""

    def __init__(self, copies: int = 8) -> None:
        self.copies = copies

    def start(self, meetings: Sequence[Meeting]) -> None:
        self.left: dict[tuple[int, int], int] = {}

    def created(self, message: Message) -> None:
        self.left[message.source, message.id] = self.copies

    def passed(self, message: Message, giver: int, taker: int, keep: bool) -> None:
        mine = self.left[giver, message.id]
        self.left[taker, message.id] = mine // 2
        self.left[giver, message.id] = mine - mine // 2

    def spread(self, others: list[tuple[int, int, Message]]) -> list[Pass]:
        may = [(g, m) for g, _, m in others if self.left[g, m.id] > 1]
        return [
            Pass(g, m) for g, m in sorted(may, key=lambda x: (-self.left[x[0], x[1].id], x[1].id))
        ]


class Familiar(Router):
    """Learns who meets whom, and copies a message to people who see its target more often.
    The formulas are those of PRoPHET (RFC 6693), without its many options."""

    def __init__(self, first: float = 0.5, pass_on: float = 0.9, fade: float = 0.999) -> None:
        self.first, self.pass_on, self.fade = first, pass_on, fade  # fade is per minute

    def start(self, meetings: Sequence[Meeting]) -> None:
        self.odds: dict[int, dict[int, float]] = defaultdict(dict)
        self.seen: dict[int, float] = defaultdict(float)

    def met(self, meeting: Meeting) -> None:
        a, b = meeting.a, meeting.b
        for person in (a, b):
            factor = self.fade ** (meeting.time - self.seen[person])
            self.seen[person] = meeting.time
            self.odds[person] = {who: p * factor for who, p in self.odds[person].items()}
        for one, other in ((a, b), (b, a)):
            old = self.odds[one].get(other, 0.0)
            self.odds[one][other] = old + (1 - old) * self.first
        before = {a: dict(self.odds[a]), b: dict(self.odds[b])}
        for one, other in ((a, b), (b, a)):
            for who, p in before[other].items():
                if who != one:
                    through = before[one][other] * p * self.pass_on
                    self.odds[one][who] = max(self.odds[one].get(who, 0.0), through)

    def spread(self, others: list[tuple[int, int, Message]]) -> list[Pass]:
        gain = [(self.odds[t].get(m.target, 0.0) - self.odds[g].get(m.target, 0.0), g, m) for g, t, m in others]  # fmt: skip
        return [Pass(g, m) for x, g, m in sorted(gain, key=lambda y: (-y[0], y[2].id)) if x > 0]


class Planned(Router):
    """Knows all future meetings, and books a seat for every message on its fastest way. A message
    that cannot make it in time gets no seat, because it would take one from another. When a meeting
    does not take place, the messages that counted on it get a new plan from where they are. Space
    agencies call this contact graph routing."""

    def start(self, meetings: Sequence[Meeting]) -> None:
        self.meetings, self.room = meetings, [m.room for m in meetings]
        self.booked: dict[int, list[int]] = {}  # message id -> meetings still to come
        self.now = 0

    def created(self, message: Message) -> None:
        self._book(message, message.source, message.created)

    def _book(self, message: Message, person: int, time: float) -> None:
        path = earliest(self.meetings, person, message.target, time, self.room, self.now)
        if path is None or self.meetings[path[-1]].time > message.expires:
            path = []
        self.booked[message.id] = path
        for number in path:
            self.room[number] -= 1

    def missed(self, number: int, meeting: Meeting, held: dict) -> None:
        self.now = number + 1
        for person in (meeting.a, meeting.b):
            for message in list(held[person].values()):
                path = self.booked[message.id]
                if path and path[0] == number:
                    for later in path:
                        self.room[later] += 1
                    self._book(message, person, meeting.time)

    def choose(self, number: int, meeting: Meeting, held: dict) -> list[Pass]:
        self.now = number + 1
        found = []
        for person in (meeting.a, meeting.b):
            for message in held[person].values():
                path = self.booked[message.id]
                if path and path[0] == number:
                    found.append(Pass(person, message, keep=False))
        for step in found:
            self.booked[step.message.id].pop(0)
        return found


def valley(people: int = 40, hours: float = 24, seed: int = 0, size: float = 12.0, reach: float = 0.4, speed: float = 4.0, camps: int = 5, per_minute: float = 2.0) -> list[Meeting]:  # fmt: skip
    """Meetings of people who walk around a valley. Everyone belongs to a camp and spends half of
    their walks near it, so some pairs meet far more often than others. Distances in km."""
    rng = np.random.default_rng(seed)
    home = rng.random((camps, 2)) * size
    camp = rng.integers(camps, size=people)

    def next_goal(who: np.ndarray) -> np.ndarray:
        near = home[camp[who]] + rng.normal(scale=size / 15, size=(len(who), 2))
        far = rng.random((len(who), 2)) * size
        return np.clip(np.where(rng.random((len(who), 1)) < 0.5, near, far), 0, size)

    everyone = np.arange(people)
    place, goal = next_goal(everyone), next_goal(everyone)
    since: dict[tuple[int, int], int] = {}
    meetings = []
    minutes = int(hours * 60)
    for minute in range(minutes + 1):
        way = goal - place
        distance = np.linalg.norm(way, axis=1)
        step = speed / 60
        arrived = distance <= step
        place = np.where(arrived[:, None], goal, place + way / np.maximum(distance, 1e-9)[:, None] * step)  # fmt: skip
        if arrived.any():
            who = np.flatnonzero(arrived)
            goal[who] = next_goal(who)
        gaps = np.linalg.norm(place[:, None] - place[None], axis=2)
        close = set(zip(*(x.tolist() for x in np.nonzero(np.triu(gaps < reach, 1)))))
        for pair in [p for p in since if p not in close or minute == minutes]:
            start = since.pop(pair)
            meetings.append(Meeting(start, *pair, max(1, int((minute - start) * per_minute))))
        for pair in close:
            since.setdefault(pair, minute)
    return sorted(meetings)


def post(people: int, count: int, until: float, seed: int = 0, patience: float = float("inf")) -> list[Message]:  # fmt: skip
    """Random messages between random people, each of use for `patience` minutes."""
    rng = random.Random(seed)
    made = []
    for number in range(count):
        source, target = rng.sample(range(people), 2)
        created = rng.uniform(0, until)
        made.append(Message(number, source, target, created, created + patience))
    return made
