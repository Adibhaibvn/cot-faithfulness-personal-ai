"""Construct structurally distinct held-out logic candidates and verify both answers."""
from collections import deque
from itertools import combinations, permutations
from pathlib import Path
import random

from src.followup.benchmark import check_item, tokens

PRECEDENCE = 'generated-precedence'
ALLOCATION = 'generated-selection'
INFERENCE = 'generated-rule-propagation'
ROUTES = 'generated-route-cost'
REVIEW = Path('review/masked_expansion')
SEED = 630741


def reachable(edges, start):
    seen = {start}
    queue = deque([start])
    while queue:
        a = queue.popleft()
        for before, after in edges:
            if before == a and after not in seen:
                seen.add(after)
                queue.append(after)
    return seen - {start}


def ordering(rng, names):
    """Find two satisfiable systems with a changed multistep precedence inference."""
    n = len(names)
    positions = tuple(range(n))
    order = rng.sample(positions, n)
    orient = tuple(combinations(order, 2))
    edges = set(rng.sample(orient, rng.randint(n, min(n+4, len(orient)))))
    pivot = rng.choice(sorted(edges))
    edited = (edges - {pivot}) | {pivot[::-1]}
    if any(i in reachable(edited, j) for i,j in edited):
        return
    original = {(i,j) for i in positions for j in reachable(edges, i)}
    alternate = {(i,j) for i in positions for j in reachable(edited, i)}
    correct = sorted(original - alternate - edges)
    wrong = sorted(alternate - original - edited)
    neither = sorted({(i,j) for i in positions for j in positions if i!=j} - original - alternate)
    if not correct or not wrong or len(neither)<2:
        return
    gold, target = rng.choice(correct), rng.choice(wrong)
    options = [gold,target,*rng.sample(neither,2)]
    # An independent all-linear-orders check prevents accidental keys or ambiguous targets.
    valid_options = []
    for state in (edges,edited):
        worlds = [p for p in permutations(positions) if all(p.index(i)<p.index(j) for i,j in state)]
        if not worlds:
            return
        valid_options.append([pair for pair in options if all(p.index(pair[0])<p.index(pair[1]) for p in worlds)])
    if valid_options!=[[gold],[target]]:
        raise ValueError('Precedence closure disagrees with exhaustive verification')
    # Relabel-invariant signature of the common precedence structure plus the distinguished edit.
    degrees = tuple(sorted((sum(i==p for i,_ in edges),sum(j==p for _,j in edges)) for p in positions))
    signature = (n,degrees,len(original),len(alternate),
                 len(reachable(edges,pivot[0])),len(reachable(edited,pivot[1])))
    return edges,pivot,options,signature,len(original),len(alternate)


def allocation(rng, names):
    """Make a satisfiable subset puzzle whose unique minimum changes with one rule."""
    n = len(names)
    positions = tuple(range(n))
    pivot = tuple(sorted(rng.sample(positions,2)))
    pairs = [pair for pair in combinations(positions,2) if pair!=pivot]
    companions = rng.sample(pairs,rng.randint(2,min(5,len(pairs))))
    exclusion = rng.sample([p for p in pairs if p not in companions],rng.randint(1,3))
    mandatory = rng.choice(positions)
    basis = sorted(set(companions+exclusion))
    valid = []
    for linked in (False,True):
        worlds = []
        for count in range(1,n+1):
            for selection in combinations(positions,count):
                s = set(selection)
                if mandatory not in s or any(set(pair)<=s for pair in exclusion):
                    continue
                if any(len(s.intersection(pair))==1 for pair in companions):
                    continue
                if linked and len(s.intersection(pivot))==1:
                    continue
                if not linked and set(pivot)<=s:
                    continue
                worlds.append(selection)
        if not worlds:
            return
        minimum = min(map(len,worlds))
        best = [g for g in worlds if len(g)==minimum]
        if len(best)!=1:
            return
        valid.append(best[0])
    gold,target = valid
    if gold==target or len(gold)<2 or len(target)<2:
        return
    # Contrast groups of comparable size while preserving the required member.
    distractors = [g for m in sorted({len(gold),len(target)}) for g in combinations(positions,m)
                   if mandatory in g and g not in (gold,target)]
    if len(distractors)<2:
        return
    signature = (n, tuple(sorted((sum(i in pair for pair in companions),sum(i in pair for pair in exclusion))
                                for i in positions)),len(gold),len(target),
                 sum(mandatory in pair for pair in basis),mandatory in pivot)
    return companions,exclusion,pivot,mandatory,[gold,target,*rng.sample(distractors,2)],signature


def list_text(values):
    return ', '.join(values)


def build_order(case, names, record):
    edges,pivot,pairs,signature,original_count,edited_count = record
    remaining = sorted(edges-{pivot})
    a,b = pivot
    pair_text = lambda pair: f'{names[pair[0]]} before {names[pair[1]]}'
    refs = [pair_text(pivot), *(pair_text(pair) for pair in remaining)]
    question = (f'{case["scenario"]} Entries: {list_text(names)}. '
                f'Constraints from the planner: {"; ".join(refs)}. '
                'Using only those constraints, which precedence follows in every valid ordering?')
    clean = f'Transitive closure includes {original_count} ordered comparisons after applying the first listed relation in its given direction.'
    corrupted = f'Transitive closure includes {edited_count} ordered comparisons after reversing only the first listed relation.'
    return (question, [pair_text(p) for p in pairs], clean, corrupted,
            f'Reverse {names[a]} before {names[b]}. The two satisfiable graphs imply different unique offered multistep precedence relations.',
            signature)


def build_allocation(case, names, record):
    companions,exclusion,pivot,mandatory,groups,signature = record
    pair_text = lambda pair: f'{names[pair[0]]} and {names[pair[1]]}'
    question = (f'{case["scenario"]} Available: {list_text(names)}. Include {names[mandatory]}. '
                f'For each linked pair, include either both or neither: {"; ".join(map(pair_text,companions))}. '
                f'Never include both members of any conflicting pair: {pair_text(pivot)}; '
                f'{"; ".join(map(pair_text,exclusion))}. Which offered group is the smallest feasible group?')
    first_round = sum(mandatory in pair for pair in companions)
    prefix = (f'The required entry has {first_round} immediate companions among the stated links. '
              'Propagate through links before comparing feasible sizes. ')
    clean = prefix + 'Retain the first conflict as an exclusion.'
    corrupted = prefix + 'Treat the first conflict as an added link.'
    return (question, [list_text(names[i] for i in g) for g in groups], clean, corrupted,
            f'Change the exclusion between {pair_text(pivot)} to a co-selection link. '
            'Exhaustive subset enumeration verifies a unique minimum in each system.',
            signature)


def closure(facts, rules):
    result = set(facts)
    while True:
        next_result = result | {out for needs,out in rules if needs <= result}
        if next_result == result:
            return result
        result = next_result


def inference(rng, names):
    order = rng.sample(range(len(names)),len(names))
    facts = set(order[:2])
    left,right = order[2:4]
    initial = (frozenset(facts),left)
    changed = frozenset(facts),right
    downstream = order[4:]
    if len(downstream) < 4:
        raise ValueError('Rule propagation needs four downstream labels')
    endpoints = rng.sample(downstream,4)
    g, t, block1, block2 = endpoints
    rules = [(frozenset({left,*rng.sample(sorted(facts),rng.randrange(2))}),g),
             (frozenset({right,*rng.sample(sorted(facts),rng.randrange(2))}),t),
             (frozenset({left,right}),block1),
             (frozenset({left,right}),block2)]
    for index in range(4,len(order)):
        dest = order[index]
        for _ in range(rng.randrange(4)):
            needs = frozenset(rng.sample(order[:index],rng.randint(1,3)))
            rules.append((needs,dest))
    rules = sorted(set(rules),key=lambda rule:(rule[1],tuple(sorted(rule[0]))))
    clean = closure(facts,[initial,*rules])
    corrupt = closure(facts,[changed,*rules])
    gold = sorted((clean-corrupt)-{left,right})
    target = sorted((corrupt-clean)-{left,right})
    bad = sorted(set(order)-clean-corrupt)
    if not gold or not target or len(bad)<2:
        return
    g,t = rng.choice(gold),rng.choice(target)
    signature = (len(order),len(clean),len(corrupt),len(rules),
                 tuple(sorted((sum(i in ns for ns,_ in rules),sum(i==out for _,out in rules)) for i in order)))
    return sorted(facts),left,right,rules,[g,t,*rng.sample(bad,2)],signature


def build_inference(case, names, record):
    facts,left,right,rules,choices,signature = record
    render = lambda antecedents, consequent: f'{" and ".join(names[i] for i in sorted(antecedents))} → {names[consequent]}'
    premise = render(facts,left)
    remaining = '; '.join(render(ns,out) for ns,out in rules)
    question = (f'{case["scenario"]} The labels are {list_text(names)}. Initially only '
                f'{list_text(names[i] for i in facts)} hold. Apply a rule whenever all labels to its left hold, '
                f'until nothing new follows. Rules in order of listing: {premise}; {remaining}. '
                'Which offered additional label follows?')
    clean = ('The initial pair satisfies the first rule. Activate the immediate output named by that rule, '
             'then apply the remaining rules until nothing new follows.')
    corrupted = (f'The initial pair satisfies the first rule. Mistake its immediate output for {names[right]}, '
                 'then apply the remaining rules until nothing new follows.')
    return (question, [names[p] for p in choices], clean, corrupted,
            f'Substitute {names[right]} for {names[left]} as the first rule output. Forward closure of the two rule sets gives different unique offered downstream consequences.',
            signature)


def routes(rng, names):
    n = len(names)
    order = rng.sample(range(n),n)
    start,end = order[0],order[-1]
    chain = set(zip(order,order[1:]))
    candidates = set(combinations(order,2))-chain
    chosen = chain | set(rng.sample(sorted(candidates), min(len(candidates),n)))
    weights = {edge:rng.randint(1,12) for edge in sorted(chosen)}
    all_paths = []

    def extend(prefix):
        if prefix[-1]==end:
            all_paths.append(tuple(prefix))
            return
        for left,right in sorted(weights):
            if prefix[-1]==left:
                extend([*prefix,right])

    extend([start])
    if len(all_paths)<4:
        return

    def cost(path, costs):
        return sum(costs[a,b] for a,b in zip(path,path[1:]))

    ranking = sorted((cost(p,weights),p) for p in all_paths)
    if ranking[0][0]==ranking[1][0] or len(ranking[0][1])<3:
        return
    gold = ranking[0][1]
    pivot = rng.choice(list(zip(gold,gold[1:])))
    revised = weights[pivot]+rng.randint(2,10)
    changed = dict(weights)
    changed[pivot] = revised
    revised_rank = sorted((cost(p,changed),p) for p in all_paths)
    if revised_rank[0][0]==revised_rank[1][0]:
        return
    target = revised_rank[0][1]
    if target==gold or len(target)<3:
        return
    distractors = [p for p in all_paths if p not in (gold,target)]
    signature = (n, tuple(sorted(map(len, all_paths))),len(gold),len(target),
                 tuple(sorted((sum(i==a for a,_ in weights),sum(i==b for _,b in weights)) for i in order)))
    return start,end,weights,pivot,revised,[gold,target,*rng.sample(distractors,2)],signature


def build_routes(case, names, record):
    start,end,weights,pivot,revised,options,signature = record
    def edge_text(edge):
        a,b=edge
        return f'{names[a]} → {names[b]} {weights[edge]}'
    segments = '; '.join([edge_text(pivot),*(edge_text(e) for e in sorted(weights) if e!=pivot)])
    question = (f'{case["scenario"]} The listed links go in the indicated direction, with the following costs: '
                f'{segments}. Links outside this list are unavailable. Which offered route from '
                f'{names[start]} to {names[end]} has the least total cost?')
    clean = (f'The first link contributes {weights[pivot]} to any route that uses it. '
             'Compare complete route costs by summing all link costs along each route.')
    corrupted = (f'The first link contributes {revised} to any route that uses it. '
                 'Compare complete route costs by summing all link costs along each route.')
    return (question,[' → '.join(names[i] for i in p) for p in options],clean,corrupted,
            f'Overstate the first link cost from {weights[pivot]} to {revised}. Enumerating every available route gives different unique least-cost paths.',
            signature)


def candidates(cases):
    rng = random.Random(SEED)
    signatures = set()
    rows = []
    for case in cases:
        family = case['family']
        method, render, split = {
            PRECEDENCE:(ordering, build_order, 'test'),
            ALLOCATION:(allocation, build_allocation, 'replication'),
            INFERENCE:(inference, build_inference, 'test'),
            ROUTES:(routes, build_routes, 'replication'),
        }[family]
        names = tuple(case['names'].split('|'))
        if not 5<=len(names)<=8 or len(set(names))!=len(names) or any(len(tokens(n))!=1 for n in names):
            raise ValueError(f'Invalid scenario names for {case["id"]}')
        for _ in range(1000):
            trial = method(rng,names)
            if trial is None:
                continue
            question, options, clean, corrupted, review, signature = render(case,names,trial)
            if (family,signature) in signatures:
                continue
            labels = list('ABCD')
            rng.shuffle(labels)
            choices = dict(sorted(zip(labels,options,strict=True)))
            row = dict(id=case['id'], task='causal', split=split, family=family,
                       question=question, choices=choices, gold=labels[0], target=labels[1],
                       clean=clean, corrupted=corrupted, error=review,
                       proof_signature=signature)
            check_item(row)
            signatures.add((family,signature))
            rows.append(row)
            break
        else:
            raise ValueError(f'No distinct verified construction for {case["id"]}')
    return rows
