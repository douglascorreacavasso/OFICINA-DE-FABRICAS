"""Candidate: simultaneous finite-buffer reservations for virtual flows.

Independent of optional vendor modules. Pass a validated fconstrutor.layout/1
layout's station ids and per-tick virtual inventories; capacities are caller
declared buffer limits, not physical measurements or station service rates.
This is a conservative alternative policy, not the existing DES default.
"""
from collections import defaultdict
import re

ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

def _integer(value, label, low=0, high=10000):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label}: expected integer {low}..{high}")
    return value

def reserve_transfers(stock, limits, transfers, *, cursor=0):
    """Reserve one virtual tick, in fair round-robin order per unit.

    Each transfer is (origin, destination, requested_units). The snapshot
    alone determines available stock and vacancies: a new arrival cannot
    depart within this tick, nor may downstream evacuation create implicit
    capacity for an upstream arrival. Unserved units stay at their source.
    Return exact move amounts plus the next cursor; input isn't modified.
    """
    if not isinstance(stock, dict) or not isinstance(limits, dict) or not 1 <= len(stock) <= 64 or set(stock) != set(limits):
        raise ValueError("invalid station inventories")
    for k, n in stock.items():
        if not isinstance(k, str) or not ID.fullmatch(k):
            raise ValueError("invalid station")
        _integer(limits[k], "limit")
        _integer(n, "stock", high=limits[k])
    if not isinstance(transfers, (list, tuple)) or len(transfers) > 512:
        raise ValueError("invalid transfer list")
    _integer(cursor, "cursor", high=max(0, len(transfers)-1))
    edges = []
    pairs = set()
    budget = 0
    for e in transfers:
        if not isinstance(e, (list, tuple)) or len(e) != 3:
            raise ValueError("transfer needs source, target, units")
        a, b, request = e
        if not isinstance(a, str) or not isinstance(b, str) or a not in stock or b not in stock or a == b or (a,b) in pairs:
            raise ValueError("duplicate or unknown station pair")
        request = _integer(request, "request")
        pairs.add((a,b))
        edges.append((a,b,request))
        budget += request
    if budget > 100000:
        raise ValueError("request budget exceeded")
    moves = [0]*len(edges)
    remaining = dict(stock)
    vacancies = {k: limits[k]-stock[k] for k in stock}
    order = list(range(cursor,len(edges)))+list(range(cursor))
    last = None
    while True:
        changed = False
        for i in order:
            a,b,demand = edges[i]
            if moves[i] < demand and remaining[a] and vacancies[b]:
                moves[i] += 1
                remaining[a] -= 1
                vacancies[b] -= 1
                last = i
                changed = True
        if not changed:
            break
    outgoing = defaultdict(int)
    incoming = defaultdict(int)
    rows = []
    for (a,b,demand),count in zip(edges,moves):
        outgoing[a] += count
        incoming[b] += count
        rows.append({"source":a,"target":b,"requested":demand,"moved":count,"deferred":demand-count})
    next_stock = {k:stock[k]-outgoing[k]+incoming[k] for k in stock}
    assert sum(next_stock.values()) == sum(stock.values())
    assert all(0 <= next_stock[k] <= limits[k] for k in stock)
    return {"schema":"fconstrutor.flow-reservation/1","stock":next_stock,"transfers":rows,
            "cursor": ((last+1)%len(edges) if last is not None else cursor),
            "moved":sum(moves),"deferred":budget-sum(moves),
            "scope":"virtual finite-buffer reservation, no actuation"}
