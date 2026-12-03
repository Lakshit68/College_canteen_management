"""Unit tests for CSV loading and validation in src/data_loader.py."""

import io
from pathlib import Path
import pandas as pd

from src.data_loader import (
    NUMERIC_COLUMNS,
    VALID_TIME_SLOTS,
    ValidationResult,
    load_canteen_data,
    validate_canteen_data,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _make_valid_csv() -> str:
    return "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,9-10 AM,Samosa,30,24,6,15",
            "2026-11-30,11-12 AM,Sandwich,25,14,11,40",
            "2026-11-30,1-2 PM,Maggi,35,32,3,50",
            "2026-11-30,3-4 PM,Cold Coffee,20,10,10,40",
        ]
    )


def test_load_existing_project_data_csv() -> None:
    """Existing data.csv passes validation with all 20 records intact."""
    result = load_canteen_data(PROJECT_ROOT / "data.csv")

    assert isinstance(result, ValidationResult)
    assert result.is_valid is True
    assert result.errors == []
    assert result.data is not None
    assert len(result.data) == 20
    assert pd.api.types.is_datetime64_any_dtype(result.data["date"])
    for col in NUMERIC_COLUMNS:
        assert pd.api.types.is_numeric_dtype(result.data[col])


def test_load_from_string_io_even_when_cursor_not_at_start() -> None:
    """File-like streams (such as Streamlit UploadedFile) are rewound and loaded."""
    stream = io.StringIO(_make_valid_csv())
    stream.read()  # Move cursor to EOF before passing to loader.

    result = load_canteen_data(stream)

    assert result.is_valid is True
    assert result.data is not None
    assert len(result.data) == 4
    assert set(result.data["time_slot"]) == set(VALID_TIME_SLOTS)


def test_same_item_and_slot_on_different_dates_is_valid() -> None:
    """Records for the same item and time_slot on different dates are not duplicates."""
    csv_text = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,9-10 AM,Samosa,30,24,6,15",
            "2026-12-01,9-10 AM,Samosa,25,20,5,15",
        ]
    )
    result = load_canteen_data(io.StringIO(csv_text))

    assert result.is_valid is True
    assert result.data is not None
    assert len(result.data) == 2




def test_missing_required_columns_rejected() -> None:
    """Missing required columns produce a clear error listing what is missing."""
    csv_text = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold",
            "2026-11-30,9-10 AM,Samosa,30,24",
        ]
    )
    result = load_canteen_data(io.StringIO(csv_text))

    assert result.is_valid is False
    assert result.data is None
    assert any("leftover" in err and "unit_price" in err for err in result.errors)


def test_missing_values_and_blank_strings_rejected() -> None:
    """Null cells and whitespace-only strings are detected and reported."""
    csv_text = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,9-10 AM,   ,30,24,6,15",
            "2026-11-30,11-12 AM,Sandwich,25,,11,40",
        ]
    )
    result = load_canteen_data(io.StringIO(csv_text))

    assert result.is_valid is False
    assert result.data is None
    assert any("item" in err and "2" in err for err in result.errors)
    assert any("quantity_sold" in err and "3" in err for err in result.errors)


def test_non_numeric_values_rejected() -> None:
    """Non-numeric strings, booleans, and infinities fail numeric validation."""
    csv_text = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,9-10 AM,Samosa,thirty,24,6,15",
            "2026-11-30,11-12 AM,Sandwich,25,14,11,free",
        ]
    )
    result = load_canteen_data(io.StringIO(csv_text))

    assert result.is_valid is False
    assert result.data is None
    assert any("quantity_available" in err for err in result.errors)
    assert any("unit_price" in err for err in result.errors)

    bool_df = pd.DataFrame(
        [
            {
                "date": "2026-11-30",
                "time_slot": "9-10 AM",
                "item": "Samosa",
                "quantity_available": True,
                "quantity_sold": 1,
                "leftover": 0,
                "unit_price": 15,
            }
        ]
    )
    bool_result = validate_canteen_data(bool_df)
    assert bool_result.is_valid is False
    assert any("quantity_available" in err for err in bool_result.errors)


def test_negative_quantities_and_prices_rejected() -> None:
    """Negative quantities and negative unit prices are rejected."""
    csv_text = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,9-10 AM,Samosa,20,25,-5,15",
            "2026-11-30,11-12 AM,Sandwich,25,14,11,-40",
        ]
    )
    result = load_canteen_data(io.StringIO(csv_text))

    assert result.is_valid is False
    assert result.data is None
    assert any("leftover" in err and "Negative" in err for err in result.errors)
    assert any("unit_price" in err and "Negative" in err for err in result.errors)


def test_invalid_date_formats_rejected() -> None:
    """Invalid calendar dates or non-YYYY-MM-DD formats are rejected."""
    csv_text = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "30-11-2026,9-10 AM,Samosa,30,24,6,15",
            "2026-02-30,11-12 AM,Sandwich,25,14,11,40",
            "12345,1-2 PM,Maggi,35,32,3,50",
        ]
    )
    result = load_canteen_data(io.StringIO(csv_text))

    assert result.is_valid is False
    assert result.data is None
    assert any("date" in err and "2, 3, 4" in err for err in result.errors)


def test_invalid_time_slots_rejected() -> None:
    """Time slots outside the four allowed slots are rejected."""
    csv_text = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,5-6 PM,Samosa,30,24,6,15",
            "2026-11-30,9-10 am,Sandwich,25,14,11,40",
        ]
    )
    result = load_canteen_data(io.StringIO(csv_text))

    assert result.is_valid is False
    assert result.data is None
    assert any("time_slot" in err and "5-6 PM" in err for err in result.errors)


def test_quantity_relationship_mismatch_rejected() -> None:
    """Rows where quantity_available != quantity_sold + leftover are rejected."""
    csv_text = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,9-10 AM,Samosa,30,20,5,15",
        ]
    )
    result = load_canteen_data(io.StringIO(csv_text))

    assert result.is_valid is False
    assert result.data is None
    assert any("quantity_available must equal quantity_sold + leftover" in err for err in result.errors)


def test_duplicate_records_detected_and_reported() -> None:
    """Exact duplicate rows and duplicate (date, time_slot, item) keys are reported."""
    exact_dup_csv = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,9-10 AM,Samosa,30,24,6,15",
            "2026-11-30,9-10 AM,Samosa,30,24,6,15",
        ]
    )
    exact_result = load_canteen_data(io.StringIO(exact_dup_csv))
    assert exact_result.is_valid is False
    assert any("Duplicate" in err and "2, 3" in err for err in exact_result.errors)

    key_dup_csv = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,9-10 AM,Samosa,30,24,6,15",
            "2026-11-30,9-10 AM,Samosa,20,15,5,15",
        ]
    )
    key_result = load_canteen_data(io.StringIO(key_dup_csv))
    assert key_result.is_valid is False
    assert any("Duplicate" in err for err in key_result.errors)


def test_empty_header_only_missing_and_malformed_csv_files(tmp_path: Path) -> None:
    """Empty files, header-only CSVs, missing paths, bad encoding, and malformed CSVs fail cleanly."""
    # Empty 0-byte file
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    empty_res = load_canteen_data(empty_file)
    assert empty_res.is_valid is False
    assert any("empty" in err.lower() for err in empty_res.errors)

    # Header-only CSV
    header_only = "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price\n"
    header_res = load_canteen_data(io.StringIO(header_only))
    assert header_res.is_valid is False
    assert any("no data records" in err.lower() for err in header_res.errors)

    # Non-existent file
    missing_res = load_canteen_data(tmp_path / "does_not_exist.csv")
    assert missing_res.is_valid is False
    assert any("not found" in err.lower() for err in missing_res.errors)

    # Malformed CSV (extra unquoted field on data row)
    malformed_csv = "\n".join(
        [
            "date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price",
            "2026-11-30,9-10 AM,Samosa,30,24,6,15,EXTRA",
        ]
    )
    malformed_res = load_canteen_data(io.StringIO(malformed_csv))
    assert malformed_res.is_valid is False
    assert any("incorrect csv format" in err.lower() for err in malformed_res.errors)

    # Binary / non-UTF-8 file
    binary_res = load_canteen_data(io.BytesIO(b"\xff\xfe\x80\x81"))
    assert binary_res.is_valid is False
    assert any("utf-8" in err.lower() for err in binary_res.errors)


def test_invalid_records_are_never_silently_modified_or_dropped() -> None:
    """Input DataFrame passed to validate_canteen_data is never mutated in place."""
    raw_df = pd.DataFrame(
        [
            {
                "date": "2026-11-30",
                "time_slot": "9-10 AM",
                "item": "Samosa",
                "quantity_available": 30,
                "quantity_sold": 24,
                "leftover": 6,
                "unit_price": 15,
            },
            {
                "date": "bad-date",
                "time_slot": "5-6 PM",
                "item": "Samosa",
                "quantity_available": -10,
                "quantity_sold": 5,
                "leftover": 5,
                "unit_price": -1,
            },
        ]
    )
    snapshot = raw_df.copy(deep=True)

    result = validate_canteen_data(raw_df)

    assert result.is_valid is False
    assert result.data is None
    assert len(result.errors) >= 4
    pd.testing.assert_frame_equal(raw_df, snapshot)
