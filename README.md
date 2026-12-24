# carrypigeon

[![tests](https://github.com/solomonriaz/carrypigeon/actions/workflows/tests.yml/badge.svg)](https://github.com/solomonriaz/carrypigeon/actions/workflows/tests.yml)

Two radios in a valley can talk only while they are close to each other. A message then has to be carried by someone and handed over later. This project compares five ways to decide who carries what. In a busy network, a plan made from the known meeting times delivered 93% of the messages in time. Copying everything to everyone delivered 61% and used three times as many handovers.

```python
from carrypigeon import Epidemic, Planned, post, simulate, valley

meetings = valley(people=40, hours=24)
messages = post(people=40, count=1000, until=18 * 60, patience=6 * 60)
for router in (Epidemic(), Planned()):
    result = simulate(router, meetings, messages)
    print(type(router).__name__, len(result.arrived), result.passes)
# Epidemic 594 9594
# Planned 906 2812
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/results-dark.svg">
  <img src="assets/results-light.svg" alt="Planning around known meetings delivers the most messages. direct 22%; familiar 52%; copy to all 61%; 8 copies 69%; planned 93%">
</picture>

## Inspired by Anduril

[Lattice Mesh](https://www.anduril.com/lattice/lattice-mesh) by Anduril is a decentralized network that shares data between many devices when connections are poor. I wanted to know what is left to do when there is no connection at all for most of the day. My example is a group of rescue teams in a valley without phone coverage.

This is an independent project. It is not affiliated with Anduril and uses nothing of theirs.

## Five ways to pass a message on

| Way | Who gets a copy |
|---|---|
| direct | only the receiver |
| copy to all | everyone who does not have one yet |
| 8 copies | the first few people, then each waits for the receiver (Spray and Wait, 2005) |
| familiar | whoever meets the receiver more often (PRoPHET, [RFC 6693](https://www.rfc-editor.org/rfc/rfc6693)) |
| planned | the next person on the fastest route through all future meetings |

The planned router books a place at every meeting on its route, so that a short meeting is never promised to too many messages. If a meeting does not take place, it makes a new plan. Space agencies route messages between spacecraft in a similar way, because orbits make the contacts known in advance.

## Results

From `results.json`, written by `python benchmark.py`. 40 people walk for 24 hours between camps in an area of 12 by 12 km. Every message is useless after 6 hours. Mean of 10 runs. The first number is the share of messages that arrived in time, the second one is the number of handovers per message.

| Traffic | direct | copy to all | 8 copies | familiar | planned | possible at best |
|---|---|---|---|---|---|---|
| light, 100 messages | 20%, 0.2 | 93%, 37.5 | 72%, 7.3 | 62%, 11.8 | **94%**, 3.0 | 94% |
| busy, 1,000 | 22%, 0.2 | 61%, 10.0 | 69%, 6.6 | 52%, 6.7 | **93%**, 2.9 | 94% |
| heavy, 4,000 | 22%, 0.2 | 37%, 2.7 | 44%, 2.7 | 35%, 2.3 | **69%**, 2.0 | 94% |

"Possible at best" gives every message the whole network for itself.

### When plans break

The plan needs to know who will meet whom. Here some of the meetings do not take place, and nobody knows in advance which ones.

| Traffic | Meetings missed | copy to all | 8 copies | planned |
|---|---|---|---|---|
| light | 10% | **89%** | 67% | 83% |
| light | 50% | **52%** | 37% | 31% |
| busy | 10% | 56% | 63% | **82%** |
| busy | 30% | 43% | 49% | **56%** |
| busy | 50% | 28% | **32%** | 30% |

So the answer depends on two questions. With little traffic and unsure meetings, copy everything. With a lot of traffic and meetings you can count on, make a plan.

## Run it

```
git clone https://github.com/solomonriaz/carrypigeon
cd carrypigeon
pip install -e ".[dev]"
pytest
python benchmark.py
```

## Limitations

- The movement is made up. Real people meet in less even patterns.
- The planned router is told all planned meetings at the start and hears at once when one is missed. In a real network that news would have to travel too.
- Memory is unlimited, and messages all have the same size.

## License

MIT, for the code in this repository.
