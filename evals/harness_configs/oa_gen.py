# #!/usr/bin/env python3
# oa_gen.py — generateur deterministe de l'OA(18, 3^5, 2) Kuro.
# Utilise uniquement pour reproduire la table figee dans max_axes.json.
# Algorithme: greedy force-2 + interchange local (voir historique).
import itertools

levels = [0, 1, 2]

def dev_of(selected):
    dev = 0
    for a in range(5):
        for lvl in levels:
            cnt = sum(1 for c in selected if c[a] == lvl)
            dev += abs(cnt - 6)
    for a, b in itertools.combinations(range(5), 2):
        for la in levels:
            for lb in levels:
                cnt = sum(1 for c in selected if c[a] == la and c[b] == lb)
                dev += abs(cnt - 2)
    return dev

def greedy(start):
    selected = [start]
    cand = [c for c in itertools.product(levels, repeat=5) if c != start]
    while len(selected) < 18:
        def step(s, c):
            s2 = s + [c]
            n = len(s2)
            dev = 0.0
            for a in range(5):
                for lvl in levels:
                    cnt = sum(1 for c2 in s2 if c2[a] == lvl)
                    dev += abs(cnt - n / 3)
            for a, b in itertools.combinations(range(5), 2):
                for la in levels:
                    for lb in levels:
                        cnt = sum(1 for c2 in s2 if c2[a] == la and c2[b] == lb)
                        dev += abs(cnt - n / 9)
            return (dev, c)
        best = min(cand, key=lambda c: step(selected, c))
        selected.append(best)
        cand.remove(best)
    return selected

def interchange(best):
    best_dev = dev_of(best)
    pairs = list(itertools.combinations(range(18), 2))
    improved = True
    it = 0
    while improved and best_dev > 0 and it < 30:
        improved = False
        it += 1
        for axis in range(5):
            for i, j in pairs:
                if best[i][axis] == best[j][axis]:
                    continue
                cand = list(best)
                li = list(cand[i])
                lj = list(cand[j])
                li[axis], lj[axis] = lj[axis], li[axis]
                cand[i] = tuple(li)
                cand[j] = tuple(lj)
                if len(set(cand)) != 18:
                    continue
                d = dev_of(cand)
                if d < best_dev:
                    best = cand
                    best_dev = d
                    improved = True
                    if d == 0:
                        break
            if best_dev == 0:
                break
    return best, best_dev

if __name__ == "__main__":
    import random
    rng = random.Random(2610)
    all_cfgs = list(itertools.product(levels, repeat=5))
    global_best, global_dev = None, float("inf")
    for trial in range(60):
        start = rng.choice(all_cfgs)
        s = greedy(start)
        s, d = interchange(s)
        if d < global_dev:
            global_dev = d
            global_best = s
            if d == 0:
                break
    if global_dev != 0:
        raise SystemExit("no OA found")
    for i, c in enumerate(global_best):
        print(f" cfg{i:02d}: {list(c)}")
