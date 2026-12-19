# Product walkthrough · about 3–5 minutes (plus CPU inference time)

Use the [local startup guide](local-execution.md) and a fresh synthetic database. The actual screenshots below are from integrated browser tests with deterministic model responses; the real model's matching reimbursement API result is retained in the evaluation archive.

## 1 · Ask and inspect an answer

Sign in as **Mina**. Select Ask and enter “What is the reimbursement deadline?” Wait for the durable job to complete. The verified real model returned “within 10 calendar days of purchase,” citing Reimbursement policy, Page 1. Select citation 1 to see the highlighted original passage and location. The answer UI links to the document; closing evidence returns keyboard focus.

![Desktop answer](assets/answer-desktop.png)

<img src="assets/evidence-mobile.png" alt="Mobile citation evidence view" width="300">

## 2 · Browse authorized documents and abstain

Open Library. Mina can read the reimbursement policy but not the finance review document. Ask “Where is the employee parking lot?” The final model abstained on this exact synthetic holdout question. No evidence is invented.

## 3 · Demonstrate a real permission boundary

Sign out; sign in as **Arun** (source admin). Open Source status and trigger Sync now. Return to Ask, ask “What is the finance-only review code?” and open the answer. In a shell configured for the local profile (not production), run:

```bash
python -m server.seed mutate --tenant northstar --file finance --revoke arun
```

The provider observation changes and the source becomes stale. The protected answer becomes unavailable; previous text and citation access are removed. The history entry is unavailable and can be deleted. After synchronization, the source recovers but the restricted document is still absent. This mutation affects synthetic state only and is not reversible by running seed again.

## 4 · Source outage and recovery (optional)

```bash
python -m server.seed mutate --tenant northstar --fault TIMEOUT
# Observe unavailable source and disabled Ask.
python -m server.seed mutate --tenant northstar --clear-fault
# Use Source status / Sync now, or wait for the scheduled worker.
```

The application fails closed instead of answering from an unverified cached snapshot. Sign in as Lee to inspect the separate Harbor workspace. The two browser tests exercise source/history/revocation/offline recovery and desktop/mobile evidence; actual-model evaluation is separately recorded in [evidence](evidence.md).
