"""Exposure monitoring on a SIMULATED dataset (no network, no crawling)."""
from .matcher import apply_exposure, exposure_for, exposure_report, load_dataset

__all__ = ["apply_exposure", "exposure_for", "exposure_report", "load_dataset"]
