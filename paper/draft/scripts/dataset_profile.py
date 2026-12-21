"""Descriptive coverage of the frozen synthetic users (reviewer comment 3). Reads data/synthetic/users.json only."""
import json
from collections import Counter
from pathlib import Path
R = Path(__file__).resolve().parents[3]
u = json.load(open(R / "data/synthetic/users.json", encoding="utf-8"))["users"]
n = len(u)
def band(v, edges, labels):
    for e, l in zip(edges, labels):
        if v < e: return l
    return labels[-1]
age = Counter(band(x["age"], [30, 45, 60], ["18-29", "30-44", "45-59", "60+"]) for x in u)
inc = Counter(band(x["monthly_income"], [20000, 50000, 100000], ["<20k", "20k-50k", "50k-100k", ">=100k"]) for x in u)
exp_ratio = Counter(band(x["monthly_expenses"] / x["monthly_income"], [0.6, 0.8, 1.0], ["<0.6", "0.6-0.8", "0.8-1.0", ">=1.0"]) for x in u)
ef = Counter(band(x["savings"] / x["monthly_expenses"], [1, 3, 6], ["<1 month", "1-3", "3-6", ">=6"]) for x in u)
loans = Counter(len(x["loans"]) for x in u)
dti = Counter(band(sum(l["balance"] for l in x["loans"]) / (12 * x["monthly_income"]), [0.01, 1, 3], ["no loans", "<1x annual income", "1-3x", ">=3x"]) for x in u)
cross = Counter((band(x["age"], [60], ["<60", "60+"]), band(x["monthly_income"], [20000], ["low(<20k)", "other"])) for x in u)
out = {"n": n, "age": age, "monthly_income": inc, "expense_to_income": exp_ratio, "savings_in_months_of_expenses": ef,
       "number_of_loans": loans, "loan_balance_to_annual_income": dti, "age60plus_x_lowincome": {f"{a}|{b}": c for (a, b), c in cross.items()},
       "negative_cash_flow_share": sum(x["monthly_expenses"] > x["monthly_income"] for x in u) / n,
       "fields_absent_from_schema": ["employment type (salaried/self-employed)", "household size or dependants", "region or urban/rural", "pension or insurance", "irregular income"]}
json.dump(out, open(R / "paper/draft/analysis/dataset_profile.json", "w", encoding="utf-8"), indent=2, default=dict)
for k, v in out.items(): print(k, dict(v) if isinstance(v, Counter) else v)
