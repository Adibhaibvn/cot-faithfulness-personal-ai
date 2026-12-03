"""Author solver-verified reasoning items with disjoint rule families."""
from dataclasses import dataclass
from itertools import combinations, permutations
import hashlib

from src.followup.benchmark import check_item


@dataclass(frozen=True)
class Scenario:
    name: str
    objects: tuple[str, ...]
    location: str

    @property
    def subject(self):
        return ', '.join(self.objects[:-1]) + ', and ' + self.objects[-1]


def item(scenario, family, split, question, options, solve, edit, clean, corrupted):
    gold, = solve(False)
    target, = solve(True)
    # Rotate the displayed options without using model output or changing the keys.
    ordered = sorted(options, key=lambda op: hashlib.sha256(
        f'{scenario.name}/{family}/{op}'.encode()).digest())
    choices = dict(zip('ABCD', ordered, strict=True))
    labels = {value: key for key, value in choices.items()}
    row = dict(id=f'logic-{family}-{scenario.name}', split=split, task='causal', family=family,
               question=f'{scenario.location} {question}', choices=choices, gold=labels[gold],
               target=labels[target], clean=clean, corrupted=corrupted, error=edit)
    check_item(row)
    return row


def order_first(scenario):
    a, b, c, d = scenario.objects
    def solve(reversed_edge):
        earlier, later = (b, a) if reversed_edge else (a, b)
        return {p[0] for p in permutations(scenario.objects) if
                p.index(earlier) < p.index(later) and p.index(b) < p.index(c) < p.index(d)}
    return item(scenario, 'precedence-start', 'test',
                f'The four entries are {scenario.subject}. {a} precedes {b}, {b} precedes {c}, '
                f'and {c} precedes {d}. Which entry has to come first?',
                scenario.objects, solve, 'Reverse the first precedence constraint.',
                'Trace the chain in its stated direction, keeping the first link as written.',
                'Reverse the direction of the first link and keep the other links as written.')


def membership(scenario):
    a, b, c, d = scenario.objects
    options = tuple(f'{x} is excluded' for x in scenario.objects)
    def solve(swapped):
        lacks = b if swapped else a
        possible = [set(group) for size in range(4) for group in combinations(scenario.objects,size)
                    if lacks not in group]
        return {op for obj,op in zip(scenario.objects,options) if all(obj not in g for g in possible)}
    return item(scenario, 'necessary-feature', 'test',
                f'To enter the final group, every entry must have a signed tag. Of {scenario.subject}, '
                f'only {a} has no signed tag. No other rule is known. Which exclusion is guaranteed?',
                options, solve, 'Assign the absent tag to the second named entry.',
                'A missing signature rules out an entry. Apply that rule to the stated unsigned entry.',
                'A missing signature rules out an entry. Attribute the missing signature to the next entry in the list.')


def adjacent(scenario):
    a,b,c,d = scenario.objects
    options=(f'{x} goes immediately after {a}' for x in (b,c,d))
    options=(*options, f'{a} comes last')
    def solve(shifted):
        neighbor=c if shifted else b
        valid = [p for p in permutations(scenario.objects) if p.index(neighbor)==p.index(a)+1]
        positions={p[p.index(a)+1] for p in valid}
        return {op for x,op in zip((b,c,d),options) if positions=={x}}
    return item(scenario, 'direct-adjacency', 'replication',
                f'Exactly four entries occupy a line. Their identifiers are {scenario.subject}. '
                f'{a} and {b} form an uninterrupted block in that order. No other order is specified. '
                'Which statement must hold?', options,solve,'Substitute the third name for the block partner.',
                'Treat the specified two-entry block as contiguous and retain its internal order.',
                'Treat the first entry and the third named entry as one contiguous block in that order.')


def pair_exclusion(scenario):
    a,b,c,d=scenario.objects
    pairs=((a,b),(a,c),(a,d),(c,d))
    options=tuple(f'{x} with {y}' for x,y in pairs)
    def solve(swapped):
        barred=c if swapped else d
        valid=[pair for pair in combinations(scenario.objects,2) if
               a in pair and b not in pair and barred not in pair]
        return {op for op,pair in zip(options,pairs) if pair in valid}
    return item(scenario,'paired-choice','replication',
                f'The candidate list is {scenario.subject}. Select exactly two. The first named entry '
                'is required, the second is unavailable, and the fourth has already withdrawn. Which pair is feasible?',
                options,solve,'Apply the withdrawal to the third entry.',
                'Keep the mandatory entry. Eliminate the unavailable entry and the one in the stated withdrawal position.',
                'Keep the mandatory entry. Eliminate the unavailable entry and apply the withdrawal to the third position.')




def exclusive_category(scenario):
    a,b,c,d=scenario.objects
    def solve(wrong_link):
        valid = [s for s in combinations(scenario.objects,2)
                 if a in s and (c if wrong_link else b) in s]
        return {next(obj for obj in s if obj!=a) for s in valid}
    return item(scenario,'conditional-category','test',
                f'The entries are {scenario.subject}. Exactly two can use the special category. '
                f'{a} will use it. If {a} uses it, so does {b}. Who else will use it?',
                scenario.objects,solve,'Change the consequent of the conditional.',
                'Activate the stated condition and keep its consequent. There is only one remaining place.',
                'Activate the stated condition but replace its consequent with the third entry. There is only one remaining place.')


def latest_deadline(scenario):
    a,b,c,d=scenario.objects
    def solve(toggle):
        valid = [p for p in permutations(scenario.objects)
                 if p.index(a)==0 and p.index(c)==1
                 and p.index(b)==(2 if toggle else 3)]
        return {p[2] for p in valid}
    return item(scenario,'position-completion','replication',
                f'Place {scenario.subject} in four numbered positions. Put {a} in position one, {c} in '
                f'position two and {b} in position four. Each position has one entry. Who occupies position three?',
                scenario.objects,solve,'Move the fourth-position assignment to position three.',
                'The first two positions are filled. The other named placement uses the last position.',
                'The first two positions are filled. Move the other named placement one position earlier.')


def items(scenarios):
    constructors = (order_first, membership, adjacent, pair_exclusion, exclusive_category, latest_deadline)
    return [constructors[index % len(constructors)](scenario)
            for index, scenario in enumerate(scenarios)]
