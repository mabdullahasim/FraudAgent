import pandas as pd
from src.agent import review_transaction
from src.tools import history

sample = pd.concat([
    history[history["is_fraud"] == 1].sample(10, random_state=1),
    history[history["is_fraud"] == 0].sample(10, random_state=1),
])

rows = []
for i, (_, r) in enumerate(sample.iterrows(), start=1):
    d = review_transaction(r["trans_num"])
    rows.append({
        "trans_num": r["trans_num"],
        "is_fraud": int(r["is_fraud"]),
        "amt": r["amt"],
        "action": d["action"],
        "risk": d["risk"],
        "reason": d["reason"],
    })
    print(f"{i}/20  fraud={int(r['is_fraud'])}  ->  {d['action']}")

results = pd.DataFrame(rows)
results.to_csv("agent_eval.csv", index=False)

print()
print(pd.crosstab(results["is_fraud"], results["action"]))