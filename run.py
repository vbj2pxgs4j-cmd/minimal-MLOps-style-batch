

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

REQUIRED_CONFIG_FIELDS = ("seed", "window", "version")
REQUIRED_COLUMN = "close"


class PipelineError(Exception):
    """Raised when config or input validation fails."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute rolling-mean signals from OHLCV data."
    )
    parser.add_argument("--input", required=True, help="Path to input CSV file")
    parser.add_argument("--config", required=True, help="Path to YAML config file")
    parser.add_argument(
        "--output", required=True, help="Path to write metrics JSON"
    )
    parser.add_argument("--log-file", required=True, help="Path to write log file")
    return parser.parse_args()


def setup_logging(log_file: Path) -> logging.Logger:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("batch_job")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    return logger


def load_config(config_path: Path, logger: logging.Logger) -> dict[str, Any]:
    if not config_path.exists():
        raise PipelineError(f"Config file not found: {config_path}")

    try:
        with config_path.open("r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh)
    except yaml.YAMLError as exc:
        raise PipelineError(f"Invalid YAML in config: {exc}") from exc

    if not isinstance(raw, dict):
        raise PipelineError(
            "Invalid config structure: expected a YAML mapping at the top level"
        )

    missing = [field for field in REQUIRED_CONFIG_FIELDS if field not in raw]
    if missing:
        raise PipelineError(
            f"Config missing required field(s): {', '.join(missing)}"
        )

    seed = raw["seed"]
    window = raw["window"]
    version = raw["version"]

    if not isinstance(seed, int):
        raise PipelineError("Config field 'seed' must be an integer")
    if not isinstance(window, int) or window < 1:
        raise PipelineError("Config field 'window' must be a positive integer")
    if not isinstance(version, str) or not version.strip():
        raise PipelineError("Config field 'version' must be a non-empty string")

    config = {
        "seed": seed,
        "window": window,
        "version": version.strip(),
    }
    logger.info(
        "Loaded config version=%s seed=%s window=%s",
        config["version"],
        config["seed"],
        config["window"],
    )
    return config


def load_dataset(input_path: Path, logger: logging.Logger) -> pd.DataFrame:
    if not input_path.exists():
        raise PipelineError(f"Input file not found: {input_path}")

    if input_path.stat().st_size == 0:
        raise PipelineError(f"Input file is empty: {input_path}")

    try:
        df = pd.read_csv(input_path)
    except pd.errors.EmptyDataError as exc:
        raise PipelineError(f"Input file is empty: {input_path}") from exc
    except pd.errors.ParserError as exc:
        raise PipelineError(f"Invalid CSV format: {exc}") from exc

    if df.empty:
        raise PipelineError(f"Input file contains no data rows: {input_path}")

    if REQUIRED_COLUMN not in df.columns:
        raise PipelineError(
            f"Input missing required column '{REQUIRED_COLUMN}'. "
            f"Found columns: {list(df.columns)}"
        )

    logger.info("Loaded dataset rows=%s columns=%s", len(df), list(df.columns))
    return df


def compute_signals(
    df: pd.DataFrame, window: int, logger: logging.Logger
) -> tuple[pd.Series, pd.Series]:
    """Rolling mean with NaNs for the first window-1 rows; signal only where mean is valid."""
    rolling_mean = df[REQUIRED_COLUMN].rolling(window=window, min_periods=window).mean()
    signal = (df[REQUIRED_COLUMN] > rolling_mean).astype(float)
    signal = signal.where(rolling_mean.notna(), other=np.nan)

    valid_signals = signal.dropna()
    logger.info(
        "Computed rolling mean (window=%s); valid signal rows=%s/%s",
        window,
        len(valid_signals),
        len(df),
    )
    return rolling_mean, signal


def build_metrics(
    df: pd.DataFrame,
    signal: pd.Series,
    config: dict[str, Any],
    latency_ms: float,
) -> dict[str, Any]:
    valid_signal = signal.dropna()
    signal_rate = float(valid_signal.mean()) if len(valid_signal) > 0 else 0.0
    rows_processed = len(df)

    metrics = {
        "version": config["version"],
        "rows_processed": rows_processed,
        "metric": "signal_rate",
        "value": round(signal_rate, 6),
        "latency_ms": round(latency_ms, 3),
        "seed": config["seed"],
        "status": "success",
    }
    return metrics


def write_metrics(metrics_path: Path, metrics: dict[str, Any], logger: logging.Logger) -> None:
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    with metrics_path.open("w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)
        fh.write("\n")
    logger.info("Wrote metrics to %s", metrics_path)


def run_pipeline(args: argparse.Namespace) -> int:
    start = time.perf_counter()
    log_file = Path(args.log_file)
    logger = setup_logging(log_file)

    try:
        config = load_config(Path(args.config), logger)
        np.random.seed(config["seed"])
        logger.info("Set random seed to %s", config["seed"])

        df = load_dataset(Path(args.input), logger)
        _, signal = compute_signals(df, config["window"], logger)

        latency_ms = (time.perf_counter() - start) * 1000
        metrics = build_metrics(df, signal, config, latency_ms)
        write_metrics(Path(args.output), metrics, logger)

        logger.info(
            "Run complete rows_processed=%s signal_rate=%.4f latency_ms=%.3f",
            metrics["rows_processed"],
            metrics["value"],
            metrics["latency_ms"],
        )
        return 0

    except PipelineError as exc:
        logger.error("Pipeline failed: %s", exc)

        error_metrics = {
            "version": "v1",
            "status": "error",
            "error_message": str(exc)
        }

        write_metrics(Path(args.output), error_metrics, logger)
        return 1
    except Exception as e:
        logger.exception("Unexpected failure")

        error_metrics = {
            "version": "v1",
            "status": "error",
            "error_message": str(e)
        }

        write_metrics(Path(args.output), error_metrics, logger)
        return 1


def main() -> None:
    args = parse_args()
    sys.exit(run_pipeline(args))


if __name__ == "__main__":
    main()
  