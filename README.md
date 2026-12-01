# Fraud Detection Agent
Built by Muhammad Abdullah Asim · [LinkedIn](http://www.linkedin.com/in/muhammad-abdullah-asim-0417972a9) · [Website](http://muhammadasim.dev)


A credit card fraud detection system that pairs a machine learning model with an AI review agent. The model scores every transaction. For each flagged charge, a Claude agent looks into the card's history with its own tools, then decides to approve, review, or alert and explains why using specific numbers. Reviewers confirm or reject each decision in a web app, and their answers are saved as labels for retraining.

![Review queue showing an agent alert](docs/screenshot-review.png)

## How it works

```mermaid
flowchart LR
    A[Transactions] --> B[Random Forest model<br/>scores every charge]
    B -->|high score| C[Review queue<br/>React + TypeScript]
    C -->|Run review| D[FastAPI backend]
    D --> E[Claude agent]
    E <-->|tool calls| F[Tools<br/>model score<br/>card history<br/>duplicate charges<br/>merchant history]
    E -->|action, risk, reason| G[(SQLite)]
    C -->|Fraud / Not fraud| G
```

1. **The model scores.** A Random Forest gives every transaction a fraud probability. It needs only four fields: card ID, amount, timestamp, and category.
2. **The agent investigates.** Claude receives a flagged transaction ID and picks which tools to call. The tools return facts only, with no rules or thresholds built in. Claude weighs the evidence and returns JSON with an action, a risk level, and a reason that quotes the numbers it relied on.
3. **A reviewer decides.** The frontend shows the queue sorted by score, the agent's verdict, and Fraud and Not fraud buttons. Each answer is stored as a label.

## Model results

Trained on the [Sparkov simulated credit card dataset](https://www.kaggle.com/datasets/kartik2112/fraud-detection): 1.3M training transactions and 555K test transactions. The test file was split by date. The first half was used to compare models. The second half was scored once, by the final model only.

| Model | Scored on | Precision | Recall | F1 |
| --- | --- | --- | --- | --- |
| Isolation Forest (no labels) | Full test file | 0.47 | 0.39 | 0.42 |
| XGBoost, cutoff tuned to 0.98 | Test, first half | 0.86 | 0.76 | 0.80 |
| Random Forest, all features | Test, first half | 0.93 | 0.73 | 0.82 |
| **Random Forest, portable features (final)** | **Test, second half** | **0.90** | **0.73** | **0.81** |

On the 277,860-transaction holdout, the final model flagged 746 charges. 675 were fraud, and 71 were false alarms.

What mattered most:
- **Reading the data before tuning.** The mean transaction hour hid a pattern: about 85% of fraud happens between 10pm and 3am, while those hours hold only about 24% of all transactions. A single `is_night` feature nearly doubled the unsupervised baseline's F1.
- **Removing weak features.** Distance, day of week, age, and city size looked the same for fraud and normal charges. Dropping them raised Isolation Forest's F1 from 0.17 to 0.43 across the tuning rounds.
- **Making it portable.** Real transaction feeds rarely include age, city size, or location, so I replaced those with card-relative features: amount compared with the card's own average, and the card's share of night charges. F1 moved only from 0.82 to 0.81, and the model now runs on any feed with the four basic fields.
- **Choosing the simpler model.** XGBoost matched Random Forest after cutoff tuning, but it didn't beat it, and its result was less stable between validation and test. I kept Random Forest.

The full write-up, with every tuning round, is in [`docs/report.md`](docs/report.md). The training code is in [`notebooks/01_model_training.ipynb`](notebooks/01_model_training.ipynb).

## Agent tools

| Tool | Returns |
| --- | --- |
| `score_transaction` | The model's fraud probability |
| `get_transaction_facts` | Amount compared with the card's average and largest past charge, night activity, category share, hours since the last charge, and charges in the past 24 hours |
| `check_duplicates` | Same-amount charges on the card within 24 hours |
| `check_merchant` | Whether the card has used this merchant before, and how many times |

Every tool only looks at charges made before the transaction under review, so the agent never sees future data.

## Agent evaluation

On a 20-transaction labeled sample (10 fraud, 10 legitimate), the agent approved all 10 legitimate charges and escalated 8 of 10 fraud cases to review or alert. It missed 2. To rerun it, use [`eval_agent.py`](eval_agent.py). A larger sample is needed for a reliable rate.

## Tech stack 
- **Model:** Python, pandas, scikit-learn, XGBoost (for comparison)
- **Agent:** Anthropic API (Claude Opus) with tool calling
- **Backend:** FastAPI, Pydantic, SQLite
- **Frontend:** React, TypeScript, Vite

## Project structure

```
FraudAgent/
├── backend/          FastAPI app, Pydantic schemas, SQLite storage
├── src/              Agent tools (tools.py) and the agent loop (agent.py)
├── models/           Trained model, column order, and card statistics
├── notebooks/        Data exploration and model training
├── frontend/         React and TypeScript review queue
└── data/             Kaggle CSVs (not committed)
```

## Running it locally

**Requirements:** Python 3.11+, Node 18+, and an [Anthropic API key](https://console.anthropic.com).

1. Clone the repo, then download `fraudTrain.csv` and `fraudTest.csv` from [Kaggle](https://www.kaggle.com/datasets/kartik2112/fraud-detection) into `data/`.

2. Set up Python:
   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. Create a `.env` file in the project root:
   ```
   ANTHROPIC_API_KEY=your-key-here
   ```

4. Start the backend. The first start takes about 30 seconds while the data loads and every transaction is scored.
   ```bash
   python -m uvicorn backend.main:app --reload
   ```
   API docs: http://127.0.0.1:8000/docs

5. In a second terminal, start the frontend:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   App: http://localhost:5173

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/transactions/flagged?threshold=0.8&limit=50` | Highest-scoring transactions |
| GET | `/transactions/{trans_num}` | One transaction and its score |
| POST | `/transactions/{trans_num}/review` | Run the agent and save its decision |
| GET | `/transactions/{trans_num}/review` | Saved decision, without calling Claude again |
| POST | `/transactions/{trans_num}/feedback` | Save a reviewer label: `{"is_fraud": true}` |

## Limits

- **Simulated data.** Sparkov is generated data. Real fraud is messier, so scores on real transactions will likely be lower.
- **Fixed card statistics.** Each card's average spend comes from the training period. A live system should update it after every charge.
- **Random validation split.** The validation set was a random sample, so validation scores ran slightly high. The test scores above come from date-separated data and are the reliable ones.

## Next steps
- Retrain on reviewer labels collected through the feedback endpoint
- Tune the Random Forest's probability cutoff
- Add velocity features, such as charges per card in the past hour
