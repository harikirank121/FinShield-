# Financial Fraud Research & Problem Definition (`RESEARCH.md`)

## 1. Purpose

This document synthesizes documented financial fraud incidents, official regulatory and law enforcement statistics, peer-reviewed machine learning detection challenges, and public benchmark dataset characteristics. All figures below are drawn directly from published institutional reports and academic literature; no statistics are extrapolated or fabricated.

---

## 2. Documented Financial Fraud Landscape (Credible Sources)

### 2.1 U.S. Federal Trade Commission (FTC) — Consumer Sentinel Network

- **2024 Consumer Sentinel Data:** Consumers reported **\$12.5 billion** in total fraud losses across roughly **2.6 million** fraud reports (up from \$10 billion in 2023), with **38%** of filers reporting a monetary loss (up from 27% in 2023). Investment scams accounted for **\$5.7 billion** and imposter scams accounted for **\$2.95 billion**; bank transfers and cryptocurrency accounted for more reported losses than all other payment methods combined, and text-message scams reached **\$470 million**.
- **2025 Consumer Sentinel Data:** Total reported fraud losses rose to approximately **\$15.8–\$16 billion** across roughly **3 million** fraud complaints (plus **1,358,253** identity theft reports, led by credit card abuse). Imposter scams accounted for **\$3.5 billion** (nearly one in three fraud reports), including ~\$1 billion to business/bank impersonators and ~\$920 million to government impersonators. Online shopping scams generated over **419,000** complaints, while median loss per fraud case shifted to **\$414** (from \$498 in 2024), illustrating simultaneous growth in both high-volume lower-ticket scams and targeted high-value fraud.

### 2.2 FBI Internet Crime Complaint Center (IC3) — Annual Reports

- **2023 IC3 Report:** Recorded **880,418** complaints and reported losses exceeding **\$12.5 billion**, led by Investment Fraud (**\$4.57 billion**) and Business Email Compromise / BEC (**\$2.9 billion** across 21,489 complaints), alongside impersonation and tech-support scams exceeding **\$1.3 billion**.
- **2024 IC3 Report:** Recorded **859,532** complaints with reported losses exceeding **\$16.6 billion** (a **33% increase** in financial losses year-over-year despite slightly fewer complaints, showing higher loss per incident). Top loss categories were Investment Fraud (**>\$6.57 billion**), BEC (**\$2.77 billion**), Tech Support Scams (**\$1.46 billion**), Personal Data Breaches (**\$1.45 billion**), and Non-Payment/Non-Delivery (**\$785.4 million**). Phishing/Spoofing led complaint volume (**193,407** complaints). Victims aged 60+ suffered nearly **\$4.8 billion** in losses across ~147,000 complaints (up from >\$3.4 billion in 2023).
- **Recovery Window Pressure:** Through the FBI Financial Fraud Kill Chain (FFKC), the IC3 Recovery Asset Team attempted freezes on 3,008 incidents (\$758.05M) in 2023 (freezing \$538.39M, ~71%) and ~3,020 incidents (\$848.4M) in 2024 (freezing \$561.6M, ~66%). Rapid detection and alert triage directly impact whether funds can be intercepted before settlement.

### 2.3 UK Finance & European Oversight (EBA / ECB)

- **UK Finance (2023 & H1 2024):** Across major UK institutions in 2023, criminals stole **£1.17 billion** across nearly 3 million cases, including **£459.7 million** in Authorized Push Payment (APP) fraud across **232,429** cases (with **76%** originating online and **16%** via telecommunications, and 62% / £287.3M reimbursed). In H1 2024, total payment fraud stood at **£571.7 million**, alongside new October 2024 UK Payment Systems Regulator (PSR) mandatory APP reimbursement rules splitting liability between sending and receiving providers.
- **European Banking Authority (EBA) & European Central Bank (ECB):** Joint EEA payment fraud reports recorded **€4.3 billion** in 2022 and roughly **€3.5–€4.2 billion** across 2023–2024 (~**0.002%** of total transaction value, with card fraud near **0.031%** of card value). While Strong Customer Authentication (SCA) under PSD2 significantly reduced traditional unauthorized remote card fraud, EBA/ECB noted a marked shift toward **payer manipulation / social engineering**, where legitimate credentials are used under deception.

---

## 3. Public Benchmark Datasets Analyzed

Because proprietary bank logs cannot be published due to privacy regulations, academic and industry research relies on public and synthetic benchmarks:

| Dataset | Domain | Key Characteristics | Primary Challenges |
| :--- | :--- | :--- | :--- |
| **ULB Credit Card Fraud** | European credit card transactions (Sept 2013) | 284,807 transactions; **492 frauds (0.172%)**; `Time`, `Amount`, and 28 PCA components (`V1`–`V28`) | Extreme class imbalance; opaque PCA latent features with no entity IDs |
| **PaySim** | Synthetic mobile money / P2P transfers | 744 hourly steps (30 days); explicit `nameOrig`/`nameDest` account IDs, balances, `TRANSFER`/`CASH-OUT` types | Sequential fund-draining patterns; account-velocity modeling |
| **IEEE-CIS Fraud Detection** | E-commerce payments (Vesta Corp.) | Joined `Transaction` + `Identity` tables; `TransactionAMT`, `TransactionDT`, card metadata, email domains, device traits | High dimensionality, missing values, sparse categorical fields, temporal drift |

FinShield supports ingesting **public CSV datasets** (e.g., ULB/PaySim-compatible schemas) as well as a **configurable synthetic transaction generator** modeling realistic legitimate baselines and known fraud typologies (card-testing bursts, velocity spikes, high-amount anomalies, geographic/device mismatches, balance-draining transfers).

---

## 4. Documented Detection Challenges in ML Literature

IEEE systematic surveys (*IEEE Access*, *IEEE TNNLS*, *IEEE TIFS*) identify five persistent failure modes in production fraud detection:

1. **Severe Class Imbalance & Misleading Metrics:** Fraud frequently constitutes <0.2% of transaction volume. Naive models achieve >99.8% accuracy by predicting all transactions as legitimate. Literature requires **PR-AUC (AUPRC)**, **F1-score**, **Precision@K**, and **Matthews Correlation Coefficient (MCC)** evaluated on **untouched natural test distributions** rather than resampled test sets.
2. **Data Leakage During Resampling & Feature Engineering:** Applying oversampling (e.g., SMOTE) or scaling/target encoding *before* train/test splitting leaks test distribution statistics into training, inflating offline scores while failing in production. Temporal ordering and fit-on-train-only transformers are mandatory.
3. **Concept Drift & Verification Latency:** Fraud tactics adapt continuously (adversarial drift), and true fraud labels arrive with delay (chargeback/verification latency). Static rules and unmonitored models decay rapidly without pipeline monitoring, versioning, and analyst feedback loops.
4. **High False Positive Costs:** Overly aggressive thresholds create customer friction, declined legitimate payments, and analyst alert fatigue. Cost-sensitive thresholds and tiered risk actions (**Low / Medium / High**) reduce unnecessary disruptions.
5. **Lack of Explainability (Black-Box Alerts):** Alert reviewers cannot safely escalate or clear flagged activity if a model outputs an opaque probability. Explainable feature attributions and triggered rule rationales allow analysts to verify *why* a transaction scored high.

---

## 5. Specific Problem FinShield Addresses

Existing academic prototypes train standalone classifiers on static CSV files without streaming ingestion, schema resilience, deduplication, or analyst workflows, while legacy rule engines suffer from brittle thresholds and high false positives.

**FinShield** addresses this gap by combining:
1. **Resilient Data Engineering:** Schema validation, missing-value imputation, idempotent deduplication, dead-letter queue (DLQ) isolation, retry handling, and lineage tracking across real-time Kafka streams and Spark/Airflow batch pipelines.
2. **Hybrid Explainable Risk Intelligence:** Combining transparent configurable business rules with leakage-free, imbalance-aware Scikit-learn classifiers to produce a calibrated **0–100 risk score**, **Low / Medium / High** severity tier, and human-readable risk drivers—**without claiming automated flags are confirmed fraud**.
3. **Human-in-the-Loop Operations:** Routing Medium/High alerts to a live analyst dashboard supporting investigation notes, disposition feedback (`confirmed_fraud`, `false_positive`, `escalated`, `under_review`), model performance monitoring, pipeline health visibility, and audit-logged reporting.

---

## 6. References

- U.S. Federal Trade Commission (FTC), *Consumer Sentinel Network Data Book* (2024 & 2025 summary releases).
- Federal Bureau of Investigation (FBI), *Internet Crime Complaint Center (IC3) Annual Reports* (2023 & 2024).
- UK Finance, *Annual Fraud Report* (2024 covering 2023 data) & *Half Year Fraud Update* (H1 2024).
- European Banking Authority (EBA) & European Central Bank (ECB), *Joint Report on Payment Fraud* (2023–2024 cycles).
- Dal Pozzolo et al., ULB Machine Learning Group Credit Card Fraud Benchmark; Lopez-Rojas et al., *PaySim: A Financial Mobile Money Simulator for Fraud Detection*; IEEE-CIS / Vesta Fraud Detection Benchmark.
- IEEE Surveys on Credit Card Fraud Detection: Class Imbalance, Concept Drift, Evaluation Bias, and Explainable AI (XAI).
