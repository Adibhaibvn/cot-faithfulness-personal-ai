from collections import Counter
from itertools import combinations, permutations
import random
import unittest

from src.followup_curation.authored import records
from src.followup_curation.solver_logic import allocation, candidates, inference, ordering, routes


class SolverLogic(unittest.TestCase):
    def test_order_edit_changes_the_unique_guaranteed_indirect_precedence(self):
        rng = random.Random(19)
        names = tuple('abcdef')
        trial = next(t for t in (ordering(rng,names) for _ in range(100)) if t is not None)
        edges, pivot, options, _, _, _ = trial
        changed = edges - {pivot} | {pivot[::-1]}
        for expected, rules in zip(options[:2],(edges,changed),strict=True):
            worlds = [p for p in permutations(range(len(names)))
                      if all(p.index(a)<p.index(b) for a,b in rules)]
            self.assertTrue(worlds)
            self.assertNotIn(expected,rules)
            self.assertEqual([p for p in options if all(w.index(p[0])<w.index(p[1]) for w in worlds)],
                             [expected])

    def test_selection_edit_changes_the_unique_minimum(self):
        rng = random.Random(22)
        names = tuple('abcdefg')
        links, conflicts, pivot, required, choices, _ = next(
            t for t in (allocation(rng,names) for _ in range(100)) if t is not None)
        for link_rules, exclusion_rules, expected in [
            (links,conflicts+[pivot],choices[0]),
            (links+[pivot],conflicts,choices[1]),
        ]:
            feasible = []
            for count in range(len(names)+1):
                for group in combinations(range(len(names)),count):
                    if (required in group and all((a in group)==(b in group) for a,b in link_rules)
                        and not any(a in group and b in group for a,b in exclusion_rules)):
                        feasible.append(group)
                if feasible:
                    break
            self.assertEqual(feasible,[expected])

    def test_rule_edit_changes_only_the_first_consequent_and_the_unique_offered_result(self):
        rng = random.Random(31)
        trial = next(t for t in (inference(rng,tuple('abcdefgh')) for _ in range(100)) if t)
        facts, left, right, rules, options, _ = trial
        descendants = set(range(8))
        for head, expected in zip((left,right),options[:2],strict=True):
            usable = [(set(facts),head), *rules]
            valid = []
            for count in range(len(facts),9):
                for group in combinations(descendants,count):
                    active = set(group)
                    if set(facts) <= active and all(not (need <= active) or out in active for need,out in usable):
                        valid.append(active)
            common = set.intersection(*valid)
            self.assertEqual([v for v in options if v in common],[expected])
            self.assertNotIn(expected,facts+[left,right])

    def test_route_edit_swaps_least_cost_offered_path(self):
        rng = random.Random(32)
        trial = next(t for t in (routes(rng,tuple('abcdefgh')) for _ in range(100)) if t)
        start,end,weights,edited,altered,options,_ = trial
        for costs, expected in ((weights,options[0]),(dict(weights)|{edited:altered},options[1])):
            possible = []
            for length in range(7):
                for middle in permutations(set(range(8))-{start,end},length):
                    route = (start,*middle,end)
                    edges = list(zip(route,route[1:]))
                    if all(edge in costs for edge in edges):
                        possible.append((sum(costs[e] for e in edges),route))
            possible.sort()
            self.assertEqual(possible[0][1],expected)
            self.assertLess(possible[0][0],possible[1][0])

    def test_scenario_rows_are_reproducible_and_proof_signatures_are_unique_within_family(self):
        seeds = records('solver_logic_scenarios.tsv')
        rows = candidates(seeds)
        self.assertEqual(rows,candidates(seeds))
        self.assertEqual(len(rows),len(seeds))
        self.assertEqual(len({(r['family'],r['proof_signature']) for r in rows}),len(rows))
        self.assertEqual(Counter(r['split'] for r in rows),{'test':68,'replication':68})
