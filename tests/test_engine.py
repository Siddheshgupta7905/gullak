import random
import unittest
from datetime import date,timedelta
from gullak.engine import make_plan,overview,actions

TODAY=date(2026,12,22)
def account(id, balance, limit, due, days, kind="card"):
    return dict(id=id,name=f"Test account {id}",kind=kind,balance=balance,credit_limit=limit,due=due,
                due_date=(TODAY+timedelta(days=days)).isoformat() if days is not None else None,
                as_of=TODAY.isoformat(),version=1)

class EngineTests(unittest.TestCase):
    def test_empty_and_no_cards(self):
        self.assertIsNone(overview([],TODAY)["utilization"])
        p=make_plan([],12345,30,TODAY)
        self.assertEqual(p["unallocated"],12345)
        self.assertIsNone(p["after"])
        self.assertTrue(actions([],overview([],TODAY),[],None,TODAY))
    def test_overdue_boundary_and_30_days(self):
        ac=[account(1,100,1000,10,-1),account(2,200,1000,20,0),account(3,300,1000,30,30),account(4,300,1000,40,31)]
        s=overview(ac,TODAY)
        self.assertEqual(s["due_30"],60)
        self.assertEqual(s["overdue"],10)
        self.assertEqual([a["id"] for a in s["due_accounts"]],[1,2,3])
    def test_weighted_utilization_and_overlimit(self):
        ac=[account(1,200,100,0,None),account(2,0,900,0,None)]
        self.assertEqual(overview(ac,TODAY)["utilization"],20)
        p=make_plan(ac,0,30,TODAY)
        self.assertEqual(p["allocations"][0]["after_utilization"],200)
    def test_shortfall_prioritises_due_date(self):
        ac=[account(1,9000,10000,300,2),account(2,9000,10000,400,-1),account(3,10000,None,500,0,"loan")]
        p=make_plan(ac,600,30,TODAY)
        self.assertEqual([a["required"] for a in p["allocations"]],[0,400,200])
        self.assertEqual(p["shortfall"],600)
        self.assertEqual([a["unfunded"] for a in p["allocations"]],[300,0,300])
        self.assertEqual(p["extra_allocated"],0)
        self.assertIsNone(p["allocations"][2]["projected_balance"])
    def test_surplus_target_and_exact_currency(self):
        ac=[account(1,7500000,10000000,500000,2)]
        p=make_plan(ac,4500000,30,TODAY)
        self.assertEqual(p["required_allocated"],500000)
        self.assertEqual(p["extra_allocated"],4000000)
        self.assertEqual(p["after"],30.0)
        self.assertEqual(p["unallocated"],0)
        ac=[account(1,101,101,0,None)]
        p=make_plan(ac,200,30,TODAY)
        self.assertEqual(p["projected_card_balance"],30)
        self.assertEqual(p["unallocated"],129)
    def test_priority_largest_ratio(self):
        ac=[account(1,600,1000,0,None),account(2,1000,1000,0,None)]
        p=make_plan(ac,400,30,TODAY)
        self.assertEqual([a["extra"] for a in p["allocations"]],[0,400])
    def test_stale_date(self):
        a=account(1,100,1000,0,None);a["as_of"]=(TODAY-timedelta(days=31)).isoformat()
        self.assertEqual(overview([a],TODAY)["stale_accounts"],[1])
    def test_randomised_invariants(self):
        rng=random.Random(104)
        for _ in range(400):
            ac=[]
            for i in range(rng.randrange(10)):
                bal=rng.randrange(100000);lim=rng.randrange(1,100000);due=rng.randrange(bal+1)
                ac.append(account(i,bal,lim,due,rng.randrange(-10,40)))
            budget=rng.randrange(500000);target=rng.randrange(1,101)
            p=make_plan(ac,budget,target,TODAY)
            self.assertEqual(p["required_allocated"]+p["extra_allocated"]+p["unallocated"],budget)
            self.assertEqual(p["required_allocated"]+p["shortfall"],p["due_30"])
            self.assertEqual(sum(a["unfunded"] for a in p["allocations"]),p["shortfall"])
            self.assertGreaterEqual(p["projected_card_balance"],0)
            if p["shortfall"]:self.assertEqual(p["extra_allocated"],0)
            for a in p["allocations"]:
                self.assertGreaterEqual(a["projected_balance"],0)
                self.assertEqual(a["balance"]-a["total"],a["projected_balance"])
