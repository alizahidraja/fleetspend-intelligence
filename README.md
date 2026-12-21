# FleetSpend Intelligence
### Evidence-Driven Fleet Fuel Transaction Auditing & Anomaly Investigation Workbench

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://fleetspend-intelligence-fleevo.streamlit.app/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Tests](https://img.shields.io/badge/tests-18%20passed-brightgreen.svg)]()
[![Code Style: Ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)

> **Portfolio Engineering Prototype by [Ali Zahid Raja](https://github.com/alizahidraja)**  
> *Built as an independent technical demonstration inspired by the core problems addressed by [Fleevo](https://www.fleevo.io).*  
> **Disclaimer:** *This is an independent prototype using 100% synthetic data. It is not affiliated with, endorsed by, or integrated with Fleevo or its commercial customers.*

---

## 1. Executive Summary & Problem Statement

Commercial fleets keep physical infrastructure operating: delivering food, maintaining utility lines, and transporting heavy freight. Fuel is often their single largest variable operating expense, running into millions of pounds annually. Yet, in most fleets, fuel-card billing statements are audited manually in spreadsheets—or paid without verification.

Traditional fuel cards and telematics systems live in separate data silos:
- **Fuel card providers** (Shell, BP, Allstar, WEX, Keyfuels) record transactions: merchant, timestamp, volume, fuel grade, and cost.
- **Telematics and CAN bus probes** (Samsara, Geotab, Webfleet) record physical reality: GPS position, engine state, odometer, and ultrasonic fuel tank levels.

When these datasets are disconnected, severe spend leaks slip through unnoticed:
1. **Ghost refuelling:** Fuel card swiped at a service station while the assigned vehicle was 20 km away on a customer job site.
2. **Fuel tank discrepancy:** Invoice billed for 80 Litres of diesel, but the vehicle’s CAN bus probe recorded zero fuel increase (fuel pumped into jerry cans or personal vehicles).
3. **Wrong fuel grades:** Commercial diesel vans charged for premium unleaded petrol.
4. **Over-capacity refuelling:** 82 Litres pumped into a nominal 70 Litre fuel tank.
5. **Rapid duplicate transactions:** Successive identical charges on the same fuel card within minutes.
6. **Card sharing & cloning:** Same card presented across distant stations with physically impossible transit velocities.

**FleetSpend Intelligence** is an evidence-grounded audit and investigation workbench that correlates fuel transactions against vehicle telemetry, enforces configurable fleet governance policies, generates transparent 0–100 risk scores with inspectable tool traces, and provides an evaluation laboratory to measure detection precision and recall.

---

## 2. The Hero Demonstration Case Study (`TXN-8821`)

To experience the platform immediately, open the **Investigation Workbench** and inspect case study **`TXN-8821`**:

```
Transaction ID:        TXN-8821
Asset:                 VH-101 (Ford Transit 350, UK Reg: LT22 CUS)
Nominal Tank Capacity: 70.0 Litres
Merchant Station:      BP Connect Wandsworth (London SW18)
Billed Amount:         £122.10 (82.0 Litres Diesel @ £1.489/L)
Timestamp:             15 March 2026, 14:22:18 UTC

Physical Evidence Findings:
├── Telematics GPS:    Vehicle confirmed in Dagenham Industrial Estate (24.2 km from station)
├── Fuel Probe Sensor: Net tank level delta: 0.0 Litres (remained flat at 18.2L)
├── Tank Capacity:     Billed 82.0L into a 70.0L tank (+17.1% physical overflow)
└── Composite Score:   75/100 (HIGH / CRITICAL EXCEPTION)

System Finding:
└── Potential Anomaly / Requires Operator Investigation
    └── Estimated Questionable Exposure: £122.10
    └── Recommended Action: Escalate to Fleet Supervisor, request pump CCTV, hold fuel card.
```

---

## 3. Architecture & Data Flow

The platform separates data ingestion, temporal/spatial correlation, deterministic rule evaluation, explainable scoring, and diagnostic tool tracing.

```mermaid
flowchart TD
    subgraph DataSilos[Fleet Data Sources]
        A[Fuel Card Invoices<br/>1,200 Transactions]
        B[Vehicle Telematics<br/>~50,000 GPS/CAN Records]
        C[Asset Specifications<br/>Tank Capacity & Powertrains]
        D[Station Directory<br/>18 UK Stations Coords]
    end

    subgraph MatchingEngine[Core Matching Engine]
        E[Indexed Temporal Matching<br/>O log N Binary Search]
        F[Haversine Great-Circle Distance]
        G[Fuel Probe Reconciliation<br/>Pre vs Post Level Delta]
        H[Cross-Station Velocity Analysis<br/>Card Sharing Detection]
    end

    subgraph RuleAndScoring[Decisioning Layer]
        I[6 Configurable Detection Rules]
        J[Explainable Risk Scoring<br/>0-100 Weighted & Capped]
        K[Data Quality & Missing Telemetry Handler]
    end

    subgraph Workbench[Operator Interface]
        L[Executive Operations Dashboard]
        M[Interactive Audit Queue]
        N[Diagnostic Tool Trace Workbench]
        O[Policy & Threshold Lab]
        P[Evaluation Lab Precision/Recall]
    end

    A & B & C & D --> E
    E --> F & G & H
    F & G & H --> I
    I --> J
    I -.-> K
    J --> L & M & N & O & P
```

---

## 4. Key Engineering Capabilities

### 1. High-Performance $O(\log N)$ Matching Engine (`engine/matching.py`)
- **No Cartesian Joins:** Naive cross-joins between 1,200 transactions and 50,000 telemetry points require 60,000,000 comparisons. Instead, telemetry is partitioned by `vehicle_id` and sorted chronologically.
- **Binary Search Temporal Index:** Uses `np.searchsorted` to locate the nearest telemetry observation in sub-millisecond $O(\log K)$ time.
- **Haversine Distance:** Calculates spherical great-circle distance between vehicle coordinates and fuel station GPS coordinates.
- **Sensor Pre/Post Window:** Retrieves observations within $[-30\text{m}, +30\text{m}]$ to calculate physical net fuel increase: $\Delta \text{fuel} = \text{fuel}_{\text{post}} - \text{fuel}_{\text{pre}}$.
- **Velocity Impossibility:** Computes implied transit speed between consecutive card swipes: $v = \frac{\Delta d}{\Delta t}$. Swipes requiring $>120\text{ km/h}$ indicate card sharing or cloning.
- **Missing Telemetry Handling:** If no telemetry exists within the search window, it is recorded as a data quality limitation (`NO_TELEMETRY_IN_SEARCH_WINDOW`), **never** automatically labeled as fraud.

### 2. Configurable Detection Rules Engine (`engine/rules.py`)
Six modular, explainable rule classes returning standardized `RuleResult` packets:
1. `LocationMismatchRule`: Flags when vehicle GPS is $>2.0\text{ km}$ from the station at purchase time.
2. `TankDiscrepancyRule`: Flags when billed volume exceeds observed sensor increase by $>12.0\text{ Litres}$.
3. `FuelTypeMismatchRule`: Flags incompatible fuel grades (e.g. Petrol billed for a Diesel commercial van; HVO is permitted for Diesel engines).
4. `CapacityViolationRule`: Flags purchases exceeding nominal tank capacity by $>5\%$.
5. `DuplicateTransactionRule`: Flags rapid successive swipes on the same card within 60 minutes.
6. `CardSharingRule`: Flags card usage on unassigned assets or physically impossible inter-station velocity.

### 3. Transparent, Explainable Risk Scoring (`engine/scoring.py`)
- Risk score is a bounded $0–100$ integer representing **prioritization urgency**, explicitly **not** a calibrated statistical probability of fraud.
- Sums weighted rule contributions and caps at 100 to prevent score inflation from correlated signals.
- Every score is 100% decomposable into its constituent rule outputs.
- Classifies risk tiers:
  - **0–29:** Low Risk (Clean / Automated Audit Passed)
  - **30–59:** Medium Risk (Batch Review)
  - **60–79:** High Risk (Route to Fleet Supervisor)
  - **80–100:** Critical Risk (Immediate Escalation & Card Hold)
- Computes **Estimated Questionable Exposure** under review, strictly avoiding premature claims of "confirmed savings."

### 4. Deterministic Diagnostic Tool Execution Trace (`engine/investigation.py`)
Every investigated transaction produces a structured execution trace of 8 deterministic tools:
1. `lookup_transaction()`
2. `lookup_vehicle()`
3. `verify_station_location()`
4. `get_nearest_telematics()`
5. `compare_tank_levels()`
6. `inspect_card_history()`
7. `evaluate_fuel_policy()`
8. `generate_investigation_report()`

Each step records `step_id`, `tool_name`, `input_summary`, `output_summary`, `execution_status`, `duration_ms`, and data citations. Total trace execution takes under **4 ms**.

### 5. Quantitative Evaluation Lab (`engine/evaluation.py`)
Evaluates detection quality against isolated synthetic ground-truth labels:
- Computes **Precision**, **Recall**, **F1 Score**, **False Positive Rate (FPR)**, and **Accuracy**.
- Interactive confusion matrix heatmap (True Positives, False Positives, True Negatives, False Negatives).
- Dynamic sensitivity curve plotting Precision, Recall, and F1 across decision thresholds from 10 to 90.
- Granular per-anomaly recall benchmarks (Ghost Refuel, Tank Discrepancy, Over-Capacity, Duplicate, Card Sharing, Fuel Mismatch).

---

## 5. Engineering Decisions & Trade-Offs

### Why Deterministic Rules over Opaque LLMs for Financial Exceptions
In commercial fleet auditing, consequential financial actions (disputing a £4,000 supplier invoice, placing a driver’s fuel card on hold, or issuing an employment disciplinary notice) require **verifiable evidence and strict auditability**.
An LLM predicting "Fraud Probability: 84%" without inspectable telemetry citations cannot withstand a union grievance or commercial billing dispute. FleetSpend Intelligence uses deterministic physical laws (time, distance, tank volume) for decisioning. LLMs are best applied as modular explanation formatters on top of verified evidence, not as the primary detection arbiter.

### Why Streamlit for this Prototype
Fleevo’s production stack runs **React, Next.js, Python, Django, Airflow, and PostgreSQL on AWS**.  
I intentionally selected Streamlit for this technical sprint to **maximize signal-per-hour on the hardest parts of the problem**: temporal indexing, spatial Haversine correlation, CAN sensor reconciliation, rule engine architecture, and model evaluation methodology. Building custom React boilerplate or Next.js route handlers would have diverted engineering time away from the data engineering and decisioning core.

### Decoupling Evidence, Scoring, and Review State
The system strictly decouples:
1. **Correlated Evidence (`MatchedEvidence`)**: Immutable physical observations.
2. **Rule Findings (`RuleResult`)**: Policy evaluation outputs.
3. **Prioritization Score (`AuditResult`)**: Weighted risk representation.
4. **Human Decisioning (`ReviewState`)**: Preserved reviewer notes and resolution states.  
This guarantees that policy threshold changes never mutate raw evidence, and reviewer decisions maintain an untampered audit trail.

---

## 6. How I Would Take This Prototype to Production at Fleevo

If joining Fleevo as Founding Full-Stack Engineer, here is how I would scale this architecture into production:

| Component | Prototype Implementation | Fleevo Production Architecture |
| :--- | :--- | :--- |
| **Frontend UI** | Streamlit Multi-Page App | **React / Next.js (TypeScript)** with Tailwind CSS, Radix UI, and Mapbox GL for high-density spatial fleet visualization. |
| **Backend API** | In-memory Python modules | **Python / Django REST Framework & FastAPI** services handling async audit requests, RBAC, and webhooks. |
| **Data Ingestion** | Deterministic CSV Generator | **Apache Airflow DAGs** orchestrating scheduled and micro-batch ingestion from 100+ fuel card APIs (WEX, Shell, BP, Allstar) and telematics providers (Samsara, Geotab). |
| **Data Storage** | Pandas in-memory DataFrames | **PostgreSQL + TimescaleDB** (hypertables partitioned by `vehicle_id` and `timestamp`), indexed with BRIN/B-tree for sub-millisecond queries across billions of telemetry pings. Raw telematics cold-archived in **AWS S3** in Parquet format. |
| **Correlation Pipeline** | Vectorized binary search | Incremental stream or windowed micro-batch processing in Celery/SQS or PySpark/DuckDB for high-throughput station co-location matching. |
| **Policy Engine** | Configurable Pydantic models | Versioned, customer-configurable JSON schema policy engine supporting depot-level and vehicle-class overrides. |
| **Review Workflow** | Streamlit session state | Persisted PostgreSQL workflow engine with audit logs, multi-tenant RBAC, and automated driver communication chasing. |
| **Evaluation Suite** | Synthetic ground-truth injection | Continuous evaluation against a versioned **Golden Evaluation Dataset** compiled from historical, customer-confirmed audit dispute outcomes. |

---

## 7. Known Limitations

In the spirit of honest founding engineering, this prototype has the following explicit boundaries:
- **Synthetic Data:** All vehicles, transactions, telematics pings, and fuel stations are synthetically generated. No real Fleevo customer data or proprietary APIs were used.
- **In-Memory Processing:** Correlation operates in-memory using Pandas and NumPy. In production at 15,000+ connected vehicles and terabytes of telemetry, correlation must be partitioned and executed in TimescaleDB or streaming micro-batches.
- **No Live Streaming:** The prototype processes batch historical windows; it does not connect to live MQTT/WebSocket telematics streams.
- **Session-State Persistence:** Reviewer notes and policy adjustments persist in Streamlit session state; they are not saved to an external PostgreSQL database.
- **Prototype Frontend:** Streamlit serves as an analytical workbench; it is not intended to replace Fleevo’s multi-tenant production React application.

---

## 8. Local Setup & Testing

### Prerequisites
- Python 3.11 or higher
- Git

### Installation

```bash
# 1. Clone repository
git clone https://github.com/alizahidraja/fleetspend-intelligence.git
cd fleetspend-intelligence

# 2. Create and activate virtual environment
python3.11 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

### Running Automated Test Suite

```bash
pytest -v
```

**Expected output:**
```
============================== 18 passed in 1.70s ==============================
```

### Launching Streamlit Application

```bash
streamlit run app.py
```

The application will be available at `http://localhost:8501`.

---

## 9. Deployment on Streamlit Community Cloud

This repository is pre-configured for one-click deployment on **Streamlit Community Cloud**:
1. Fork or push this repository to GitHub.
2. Log into [share.streamlit.io](https://share.streamlit.io).
3. Connect your GitHub account and select repository `alizahidraja/fleetspend-intelligence`.
4. Set **Branch** to `main` and **Main file path** to `app.py`.
5. Click **Deploy**. Zero API keys, secrets, or external database configurations are required.

---

## 10. License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

```
Copyright (c) 2026 Ali Zahid Raja
```
