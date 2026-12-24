import random
from itertools import permutations

import pytest

from carrypigeon import (
    Direct,
    Epidemic,
    Familiar,
    Meeting,
    Message,
    Planned,
    Spray,
    earliest,
    post,
    simulate,
    valley,
)

ALL = [Direct, Epidemic, Spray, Familiar, Planned]


def small(seed, people=5, count=9, room=3):
    rng = random.Random(seed)
    return sorted(Meeting(t, *sorted(rng.sample(range(people), 2)), rng.randint(1, room)) for t in rng.sample(range(100), count))  # fmt: skip


def every_way(meetings, source, target):
    """All chains of meetings in the order of time, tried one by one."""
    best = None
    for length in range(1, 5):
        for chain in permutations(range(len(meetings)), length):
            if list(chain) != sorted(chain):
                continue
            person = source
            for number in chain:
                _, a, b, _ = meetings[number]
                if person not in (a, b):
                    break
                person = b if person == a else a
            else:
                if person == target and (best is None or chain[-1] < best):
                    best = chain[-1]
    return best


@pytest.mark.parametrize("seed", range(40))
def test_the_earliest_way_against_every_way(seed):
    meetings = small(seed)
    path = earliest(meetings, 0, 1, 0)
    assert (path[-1] if path else None) == every_way(meetings, 0, 1)


@pytest.mark.parametrize("seed", range(20))
def test_with_unlimited_room_copying_and_planning_are_both_as_fast_as_possible(seed):
    meetings = [m._replace(room=10**6) for m in valley(15, hours=8, seed=seed)]
    messages = post(15, 30, 240, seed)
    copied = simulate(Epidemic(), meetings, messages).arrived
    planned = simulate(Planned(), meetings, messages).arrived
    best = {}
    for m in messages:
        path = earliest(meetings, m.source, m.target, m.created)
        if path:
            best[m.id] = meetings[path[-1]].time
    assert copied == planned == best and len(best) > 5


@pytest.mark.parametrize("make", ALL)
@pytest.mark.parametrize("seed", range(5))
def test_nobody_beats_the_bound_and_no_meeting_is_overfull(make, seed):
    meetings, messages = valley(20, hours=10, seed=seed, per_minute=0.3), post(20, 80, 300, seed)
    router, used = make(), {}
    choose = router.choose

    def watch(number, meeting, held):
        found = choose(number, meeting, held)
        used[number] = len(found[: meeting.room]) if make is not Planned else len(found)
        return found

    router.choose = watch
    result = simulate(router, meetings, messages)
    assert all(n <= meetings[i].room for i, n in used.items())
    assert sum(used.values()) == result.passes
    for m in messages:
        if m.id in result.arrived:
            path = earliest(meetings, m.source, m.target, m.created)
            assert result.arrived[m.id] >= meetings[path[-1]].time >= m.created


def test_spray_never_makes_more_copies_than_it_says():
    meetings, messages = valley(20, hours=10, seed=1), post(20, 40, 100, 1)
    result = simulate(Spray(4), meetings, messages)
    assert result.passes <= 40 * 4


def test_a_new_plan_after_a_missed_meeting():
    meetings = [Meeting(1, 0, 1, 1), Meeting(2, 1, 2, 1), Meeting(3, 0, 3, 1), Meeting(4, 2, 3, 1)]
    message = Message(0, 0, 2, 0)
    assert simulate(Planned(), meetings, [message]).arrived == {0: 2}
    assert simulate(Planned(), meetings, [message], missed=frozenset({0})).arrived == {0: 4}
    # Stuck with person 1, whose only later meeting is gone too.
    assert simulate(Planned(), meetings, [message], missed=frozenset({1})).arrived == {}


def test_a_message_without_a_chance_does_not_take_a_seat():
    meetings = [Meeting(1, 0, 1, 1), Meeting(9, 1, 2, 1)]
    late, fine = Message(0, 0, 2, 0, expires=5), Message(1, 0, 1, 0)
    assert simulate(Planned(), meetings, [late, fine]).arrived == {1: 1}
    assert simulate(Epidemic(), meetings, [late]).arrived == {}


def test_a_full_meeting_sends_the_second_message_another_way():
    meetings = [Meeting(1, 0, 1, 1), Meeting(5, 0, 1, 1)]
    messages = [Message(0, 0, 1, 0), Message(1, 0, 1, 0)]
    assert simulate(Planned(), meetings, messages).arrived == {0: 1, 1: 5}


def test_nothing_is_handed_over_that_the_receiver_already_has():
    # 2 carries message 0 and then message 1. By the time 2 meets the receiver 3, person 1 has
    # brought message 0, so the only place in that meeting is free for message 1.
    pairs = [(0, 2), (0, 2), (0, 1), (1, 3), (2, 3)]
    meetings = [Meeting(time, a, b, 1) for time, (a, b) in enumerate(pairs, 1)]
    result = simulate(Epidemic(), meetings, [Message(0, 0, 3, 0), Message(1, 0, 3, 0)])
    assert result.arrived == {0: 4, 1: 5} and result.passes == 5
