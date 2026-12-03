"""CSV loading and schema validation utilities for canteen records."""

from dataclasses import dataclass, field
import datetime
from pathlib import Path
from typing import IO, Iterable, List, Optional, Tuple, Union
import warnings

import numpy as np
import pandas as pd

REQUIRED_COLUMNS: Tuple[str, ...] = (
    "date",
    "time_slot",
    "item",
    "quantity_available",
    "quantity_sold",
    "leftover",
    "unit_price",
)

NUMERIC_COLUMNS: Tuple[str, ...] = (
    "quantity_available",
    "quantity_sold",
    "leftover",
    "unit_price",
)

VALID_TIME_SLOTS: Tuple[str, ...] = (
    "9-10 AM",
    "11-12 AM",
    "1-2 PM",
    "3-4 PM",
)

DATE_FORMAT = "%Y-%m-%d"

CsvSource = Union[str, Path, IO[str], IO[bytes]]


@dataclass
class ValidationResult:
    """Structured result returned by CSV loading and dataset validation."""

    is_valid: bool
    data: Optional[pd.DataFrame] = None
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def _format_csv_rows(indices: Iterable[int]) -> str:
    """Format 0-based DataFrame indices as 1-based CSV line numbers (header is row 1)."""
    csv_rows = sorted({int(idx) + 2 for idx in indices})
    return ", ".join(str(row) for row in csv_rows)


def _find_missing_mask(series: pd.Series) -> pd.Series:
    """Return a boolean mask where values are null or blank strings."""
    missing = series.isna()
    non_null = ~missing
    if non_null.any():
        is_blank = series[non_null].map(
            lambda val: isinstance(val, str) and val.strip() == ""
        )
        missing.loc[non_null] = is_blank.astype(bool)
    return missing


def _coerce_numeric_series(series: pd.Series) -> Tuple[pd.Series, pd.Series]:
    """Parse non-null values as finite numbers without mutating the input series.

    Returns:
        Tuple of (numeric_series, invalid_mask) where invalid_mask marks
        non-null values that are booleans, non-numeric, or non-finite.
    """
    non_null = ~_find_missing_mask(series)
    invalid = pd.Series(False, index=series.index)

    if not non_null.any():
        return pd.Series(np.nan, index=series.index, dtype="float64"), invalid

    bool_mask = pd.Series(False, index=series.index)
    bool_mask.loc[non_null] = series[non_null].map(lambda val: isinstance(val, (bool, np.bool_)))

    candidate = series.where(~bool_mask, np.nan)
    numeric = pd.to_numeric(candidate, errors="coerce")

    non_finite = non_null & (bool_mask | numeric.isna() | ~np.isfinite(numeric))
    invalid.loc[non_finite] = True
    return numeric, invalid


def _validate_dates(series: pd.Series) -> Tuple[pd.Series, List[str]]:
    """Validate that non-missing date values follow the YYYY-MM-DD calendar format."""
    errors: List[str] = []
    missing = _find_missing_mask(series)
    non_null = ~missing

    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if not non_null.any():
        return parsed, errors

    def _to_date_str(val: object) -> str:
        if isinstance(val, (pd.Timestamp, datetime.datetime, datetime.date)):
            return val.strftime(DATE_FORMAT)
        return str(val).strip()

    date_strings = series[non_null].map(_to_date_str)
    parsed_non_null = pd.to_datetime(date_strings, format=DATE_FORMAT, errors="coerce")
    parsed.loc[non_null] = parsed_non_null

    invalid_dates = non_null & parsed.isna()
    if invalid_dates.any():
        errors.append(
            f"Invalid date format in column 'date' at CSV row(s) "
            f"{_format_csv_rows(series.index[invalid_dates])}. "
            f"Expected format: YYYY-MM-DD (e.g., 2026-11-30)."
        )
    return parsed, errors


def _validate_time_slots(series: pd.Series) -> List[str]:
    """Validate that non-missing time slots match the allowed canteen slots."""
    errors: List[str] = []
    missing = _find_missing_mask(series)
    non_null = ~missing

    if not non_null.any():
        return errors

    normalized = series[non_null].map(lambda val: str(val))
    invalid_mask = ~normalized.isin(VALID_TIME_SLOTS)
    if invalid_mask.any():
        bad_indices = normalized.index[invalid_mask]
        bad_values = sorted({normalized.loc[idx] for idx in bad_indices})
        allowed = ", ".join(VALID_TIME_SLOTS)
        errors.append(
            f"Invalid time_slot value(s) {bad_values} at CSV row(s) "
            f"{_format_csv_rows(bad_indices)}. Allowed values: {allowed}."
        )
    return errors


def validate_canteen_data(df: pd.DataFrame) -> ValidationResult:
    """Validate a DataFrame of canteen sales and leftover records.

    This function never modifies or drops records from the input DataFrame.

    Args:
        df: DataFrame loaded from a canteen CSV file.

    Returns:
        ValidationResult with `is_valid=True` and a typed copy of `data`
        when valid, or `is_valid=False` and clear `errors` otherwise.
    """
    errors: List[str] = []

    if df.columns.duplicated().any():
        dup_cols = sorted({str(col) for col in df.columns[df.columns.duplicated()]})
        errors.append(f"Duplicate column name(s) found in CSV header: {', '.join(dup_cols)}.")

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        errors.append(
            f"Missing required column(s): {', '.join(missing_columns)}. "
            f"Expected columns: {', '.join(REQUIRED_COLUMNS)}."
        )
        return ValidationResult(is_valid=False, data=None, errors=errors)

    if df.empty:
        errors.append("The CSV file contains headers but no data records.")
        return ValidationResult(is_valid=False, data=None, errors=errors)

    # Work on a 0-based positional index copy so custom DataFrame indices never break row reporting.
    working_df = df.reset_index(drop=True)

    # Check missing values across all required columns.
    for col in REQUIRED_COLUMNS:
        missing_mask = _find_missing_mask(working_df[col])
        if missing_mask.any():
            errors.append(
                f"Missing value(s) in column '{col}' at CSV row(s) "
                f"{_format_csv_rows(working_df.index[missing_mask])}."
            )

    # Validate numeric columns and reject negative values.
    parsed_numeric: dict = {}
    numeric_valid_masks: dict = {}
    for col in NUMERIC_COLUMNS:
        missing_mask = _find_missing_mask(working_df[col])
        numeric_series, non_numeric_mask = _coerce_numeric_series(working_df[col])
        parsed_numeric[col] = numeric_series
        numeric_valid_masks[col] = ~missing_mask & ~non_numeric_mask

        if non_numeric_mask.any():
            errors.append(
                f"Non-numeric value(s) in column '{col}' at CSV row(s) "
                f"{_format_csv_rows(working_df.index[non_numeric_mask])}."
            )

        negative_mask = numeric_valid_masks[col] & (numeric_series < 0)
        if negative_mask.any():
            errors.append(
                f"Negative value(s) not allowed in column '{col}' at CSV row(s) "
                f"{_format_csv_rows(working_df.index[negative_mask])}."
            )

    # Validate date formats and time slots.
    parsed_dates, date_errors = _validate_dates(working_df["date"])
    errors.extend(date_errors)
    errors.extend(_validate_time_slots(working_df["time_slot"]))

    # Validate quantity_available = quantity_sold + leftover.
    comparable_mask = (
        numeric_valid_masks["quantity_available"]
        & numeric_valid_masks["quantity_sold"]
        & numeric_valid_masks["leftover"]
        & (parsed_numeric["quantity_available"] >= 0)
        & (parsed_numeric["quantity_sold"] >= 0)
        & (parsed_numeric["leftover"] >= 0)
    )
    if comparable_mask.any():
        avail = parsed_numeric["quantity_available"][comparable_mask]
        sold = parsed_numeric["quantity_sold"][comparable_mask]
        left = parsed_numeric["leftover"][comparable_mask]
        mismatch = ~np.isclose(avail, sold + left, rtol=0.0, atol=1e-9)
        if mismatch.any():
            bad_indices = avail.index[mismatch]
            errors.append(
                f"Quantity mismatch (quantity_available must equal quantity_sold + leftover) "
                f"at CSV row(s) {_format_csv_rows(bad_indices)}."
            )

    # Detect duplicate records (exact duplicates or duplicate date/time_slot/item keys).
    key_complete_mask = ~(
        _find_missing_mask(working_df["date"])
        | _find_missing_mask(working_df["time_slot"])
        | _find_missing_mask(working_df["item"])
    )
    if key_complete_mask.any():
        key_df = pd.DataFrame(
            {
                "date": working_df.loc[key_complete_mask, "date"].map(lambda v: str(v).strip()),
                "time_slot": working_df.loc[key_complete_mask, "time_slot"].map(
                    lambda v: str(v).strip()
                ),
                "item": working_df.loc[key_complete_mask, "item"].map(lambda v: str(v).strip()),
            },
            index=working_df.index[key_complete_mask],
        )
        dup_mask = key_df.duplicated(keep=False)
        if dup_mask.any():
            dup_indices = key_df.index[dup_mask]
            errors.append(
                f"Duplicate record(s) detected for (date, time_slot, item) at CSV row(s) "
                f"{_format_csv_rows(dup_indices)}."
            )

    if errors:
        return ValidationResult(is_valid=False, data=None, errors=errors)

    validated_df = working_df.copy()
    validated_df["date"] = parsed_dates
    validated_df["time_slot"] = validated_df["time_slot"].astype(str)
    validated_df["item"] = validated_df["item"].astype(str).str.strip()
    for col in NUMERIC_COLUMNS:
        validated_df[col] = parsed_numeric[col]

    return ValidationResult(is_valid=True, data=validated_df, errors=[])


def load_canteen_data(source: CsvSource) -> ValidationResult:
    """Load canteen records from a CSV path or file-like object and validate them.

    Args:
        source: File path (`str` or `Path`) or an open file-like CSV stream.

    Returns:
        ValidationResult containing the validated DataFrame or clear validation errors.
    """
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists():
            return ValidationResult(
                is_valid=False,
                data=None,
                errors=[f"CSV file not found: {path}"],
            )
        if path.is_dir():
            return ValidationResult(
                is_valid=False,
                data=None,
                errors=[f"Expected a CSV file, but got a directory: {path}"],
            )
    elif hasattr(source, "seek"):
        try:
            source.seek(0)
        except OSError:
            pass

    try:
        # Read without coercing text so invalid dates or numeric strings stay inspectable,
        # and escalate ParserWarning so rows with mismatched field counts are rejected.
        with warnings.catch_warnings():
            warnings.simplefilter("error", pd.errors.ParserWarning)
            raw_df = pd.read_csv(
                source,
                dtype=str,
                keep_default_na=True,
                index_col=False,
                encoding="utf-8-sig",
            )
    except pd.errors.EmptyDataError:
        return ValidationResult(
            is_valid=False,
            data=None,
            errors=["The CSV file is empty."],
        )
    except (pd.errors.ParserError, pd.errors.ParserWarning) as exc:
        return ValidationResult(
            is_valid=False,
            data=None,
            errors=[f"Incorrect CSV format: {exc}"],
        )
    except UnicodeDecodeError:
        return ValidationResult(
            is_valid=False,
            data=None,
            errors=["Unable to read the CSV file. Ensure it is UTF-8 encoded text."],
        )
    except (OSError, ValueError) as exc:
        return ValidationResult(
            is_valid=False,
            data=None,
            errors=[f"Unable to open CSV file: {exc}"],
        )

    return validate_canteen_data(raw_df)
