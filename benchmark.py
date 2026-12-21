"""Five ways to route, with plans that hold and plans that do not. Writes results.json."""

import json
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from statistics import mean

from carrypigeon import Direct, Epidemic, Familiar, Planned, Spray, earliest, post, simulate, valley

PEOPLE, HOURS, DEADLINE, SEEDS = 40, 24, 6 * 60, 10
ROUTERS = {"direct": Direct, "copy to all": Epidemic, "8 copies": Spray, "familiar": Familiar, "planned": Planned}  # fmt: skip
TRAFFIC = {"light": 100, "busy": 1000, "heavy": 4000}  # messages in 18 hours


def run(case):
    traffic, missing, seed = case
    count = TRAFFIC[traffic]
    meetings = valley(PEOPLE, HOURS, seed)
    messages = post(PEOPLE, count, HOURS * 60 - DEADLINE, seed, DEADLINE)
    rng = random.Random(seed)
    missed = frozenset(i for i in range(len(meetings)) if rng.random() < missing)
    held = [m for i, m in enumerate(meetings) if i not in missed]
    row = {}
    paths = [(m, earliest(held, m.source, m.target, m.created)) for m in messages]
    row["bound"] = (sum(bool(p) and held[p[-1]].time - m.created <= DEADLINE for m, p in paths) / count, 0)  # fmt: skip
    for name, make in ROUTERS.items():
        result = simulate(make(), meetings, messages, missed)
        row[name] = (len(result.arrived) / count, result.passes / count)
    return row


if __name__ == "__main__":
    table = []
    cases = list(product(TRAFFIC, (0.0, 0.1, 0.3, 0.5)))
    with ProcessPoolExecutor() as pool:
        jobs = [(t, x, s) for t, x in cases for s in range(SEEDS)]
        rows = list(pool.map(run, jobs))
    for number, (traffic, missing) in enumerate(cases):
        part = rows[number * SEEDS : (number + 1) * SEEDS]
        for name in part[0]:
            table.append({"traffic": traffic, "meetings_missed": missing, "router": name,
                          "in_time": round(mean(r[name][0] for r in part), 3),
                          "passes_per_message": round(mean(r[name][1] for r in part), 2)})  # fmt: skip
            print(*table[-1].values(), sep="  ")
    with open("results.json", "w") as file:
        json.dump(table, file, indent=2)
