from .clock import today as india_today
"""Deterministic calculations. All money is integer paise."""
from datetime import date, timedelta
from fractions import Fraction

def utilization(balance, limit):
    return round(balance * 100 / limit, 2) if limit else None

def due_order(account):
    return (account["due_date"] or "9999-12-31", account["id"])

def overview(accounts, today=None):
    today = today or india_today()
    cutoff = today + timedelta(days=30)
    cards = [a for a in accounts if a["kind"] == "card"]
    due = [a for a in accounts if a["due"] and a["due_date"] <= cutoff.isoformat()]
    overdue = [a for a in due if a["due_date"] < today.isoformat()]
    balance = sum(a["balance"] for a in cards)
    limit = sum(a["credit_limit"] for a in cards)
    return dict(
        total_balance=sum(a["balance"] for a in accounts),
        card_balance=balance, credit_limit=limit, utilization=utilization(balance,limit),
        due_30=sum(a["due"] for a in due), overdue=sum(a["due"] for a in overdue),
        overdue_count=len(overdue), due_accounts=sorted(due,key=due_order),
        stale_accounts=[a["id"] for a in accounts if date.fromisoformat(a["as_of"]) < today-timedelta(days=30)],
    )

def make_plan(accounts, budget, target, today=None):
    """Reserve obligations first; only allocate surplus to high-use cards.
    Card payments are assumed to reduce card balance by the same amount.
    Loan payments are not treated as reductions in principal.
    """
    today = today or india_today()
    summary = overview(accounts,today)
    left = budget
    allocations = {a["id"]: dict(account_id=a["id"], required=0, extra=0, name=a["name"],
                    kind=a["kind"], balance=a["balance"], credit_limit=a["credit_limit"],
                    due_date=a["due_date"]) for a in accounts}
    for line in allocations.values():
        line["due_in_window"] = 0
        line["unfunded"] = 0
    for a in summary["due_accounts"]:
        amount = min(left,a["due"])
        allocations[a["id"]]["required"] = amount
        allocations[a["id"]]["due_in_window"] = a["due"]
        allocations[a["id"]]["unfunded"] = a["due"] - amount
        left -= amount
    cards = [a for a in accounts if a["kind"]=="card"]
    # Prioritise the most utilised card after reserving its due; ties use id.
    def ratio(a):
        return Fraction(a["balance"]-allocations[a["id"]]["required"],a["credit_limit"])
    for a in sorted(cards,key=lambda a:(-ratio(a),a["id"])):
        line = allocations[a["id"]]
        current = a["balance"] - line["required"]
        target_balance = a["credit_limit"]*target//100
        line["extra"] = min(left,max(0,current-target_balance))
        left -= line["extra"]
    after = 0
    for a in accounts:
        line = allocations[a["id"]]
        line["total"] = line["required"]+line["extra"]
        line["projected_balance"] = a["balance"]-line["total"] if a["kind"]=="card" else None
        line["before_utilization"] = utilization(a["balance"],a["credit_limit"])
        line["after_utilization"] = utilization(line["projected_balance"],a["credit_limit"]) if a["kind"]=="card" else None
        if a["kind"]=="card": after+=line["projected_balance"]
    required_allocated=sum(a["required"] for a in allocations.values())
    return dict(budget=budget, target=target, due_30=summary["due_30"],
        required_allocated=required_allocated, shortfall=summary["due_30"]-required_allocated,
        extra_allocated=sum(a["extra"] for a in allocations.values()), unallocated=left,
        before=summary["utilization"], after=utilization(after,summary["credit_limit"]),
        projected_card_balance=after, allocations=list(allocations.values()))

def actions(accounts, stats, scores, review_date, today=None):
    today=today or india_today()
    result=[]
    if not accounts:
        result.append(dict(priority="first", title="Add your credit accounts", detail="Enter current card balances and loan dues from your statements to see a personalised plan.", link="accounts"))
    if stats["overdue"]:
        result.append(dict(priority="urgent",title="Address overdue repayments",detail="Review the overdue obligations below and contact your lender if repayment is difficult.",amount=stats["overdue"],link="accounts"))
    upcoming=stats["due_30"]-stats["overdue"]
    if upcoming:
        result.append(dict(priority="next",title="Reserve your upcoming repayments",detail="Set aside funds for obligations due in the next 30 days before planning extra card repayments.",amount=upcoming,link="plan"))
    if stats["card_balance"]:
        result.append(dict(priority="next",title="Review revolving credit use",detail="Explore affordable card repayments; lower utilisation can support a healthier credit profile.",link="plan"))
    if stats["stale_accounts"]:
        result.append(dict(priority="next",title="Refresh older account balances",detail="Some account balances are more than 30 days old. Check current statements before planning.",link="accounts"))
    if not review_date or date.fromisoformat(review_date) < today-timedelta(days=90):
        result.append(dict(priority="review",title="Review your credit report",detail="Check for unfamiliar accounts, incorrect repayment records and recent enquiries. Contact the bureau or lender to correct errors.",link="progress"))
    if not scores:
        result.append(dict(priority="review",title="Record your reported credit score",detail="Use a score and date from your credit report to start tracking change.",link="progress"))
    if accounts and not stats["due_30"] and not stats["card_balance"]:
        result.append(dict(priority="review",title="Keep your repayment routine",detail="Check new statements and update due dates when they arrive.",link="accounts"))
    return result
