
# MLOps Batch Job — Rolling Mean Signal Pipeline

Minimal MLOps-style batch job demonstrating **reproducibility**, **observability**, and **deployment readiness**. Inspired by trading-signal data pipelines commonly used in quantitative and MLOps workflows.

---

## Goal

Build a reproducible batch-processing pipeline that:

* Loads configuration from YAML
* Validates and processes OHLCV market data
* Computes rolling mean signals
* Generates structured metrics
* Produces detailed logs
* Runs locally and in Docker

---

## Features

| Feature           | Description                                                   |
| ----------------- | ------------------------------------------------------------- |
| Reproducibility   | Deterministic runs using configuration and fixed random seed  |
| Observability     | Detailed logging and machine-readable metrics                 |
| Validation        | Handles missing files, invalid data, and configuration errors |
| Deployment Ready  | Dockerized execution with one-mmand run                     |
| Metrics Reporting | Success and error metrics written to JSON                     |

---

## Project Structure

```text
mlops-batch-job/
├── run.py
├── config.yaml
├── data.csv
├── requirements.txt
├── Dockerfile
├── README.md
├── metrics.json
└── run.log
```

---

## Processing Pipeline

### 1. Configuration Validation

The application loads and validates:

```yaml
seed: 42
window: 5
version: "v1"
```

Required fields:

* seed
* window
* version

A fixed random seed ensures reproducible execution.

---

### 2. Dataset Validation

The pipeline validates:

* Input file exuired column `close` exists

Supported error handling:

* Missing input file
* Invalid CSV format
* Empty dataset
* Missing `close` column
* Invalid configuration

---

### 3. Rolling Mean Calculation

A rolling mean is computed on the `close` column using the configured window size.

Example:

```text
window = 5
```

The first `window - 1` rows naturally produce NaN values and are excluded from signal calculations.

---

### 4. Signal Generation

Signal logic:

```python
signal = 1 if close > rolling_mean else 0
```

The signal rate is computed as:

```text
mean(signal)
```

using valid signal rows only.

---

## Local Execution

Install dependencies:

```bash
pip install -r requirements.txt
```

Run:

```bash
python run.py \
  --input data.csv \
  --config config.yaml \
  --output metrics.json \
  --log-file run.log
```

---

## Docker Execution

Build image:

```bash
docker build -t mlops-task .
```

Run container:

```bash
docker run --rm mlops-task
```

Expected behavior:

* metrics.json generated
* run.log generated
* metrics printed to stdout
* Exit code 0 on success

---

## Example Success Output

### metrics.json

```json
{
  "version": "v1",
  "rows_processed": 10000,
  "metric": "signal_rate",
  "value": 0.505802,
  "latency_ms": 10.046,
  "seed": 42,
  "status": "success"
}
```

---

## Example Error Output

### error_metrics.json

```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Input file not found: missing.csv"
}
```

---

## Logging

The pipeline records:

* Job start
* Configuration validation
* Dataset loading
* Rolling mean computation
* Signal generation
* Metrics generation
* Job completion
* Validation failures and exceptions

Example:

```text
INFO | Loaded config version=v1 seed=42 window=5
INFO | Set random seed to 42
INFO | Loaded dataset rows=10000
INFO | Computed rolling mean (window=5)
INFO | Wrote metrics to metrics.json
INFO | Run complete rows_processed=10000 signal_rate=0.5058
```

---

## Reproducibility

The pipeline uses:

```python
numpy.random.seed(seed)
```

With the same:

* data.csv
* config.yaml

the generated signal values remain deterministic across runs.

---

## Deliverables

* run.py
* config.yaml
* data.csv
* requirements.txt
* Dockerfile
* README.md
* metrics.json
* run.log

---

## Author

Jeevanshu Gupta

MLOps • Data Engineing • AI Engineering


