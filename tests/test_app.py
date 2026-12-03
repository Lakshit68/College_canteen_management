"""End-to-end Streamlit workflow tests for app.py."""

import io
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

from app import format_inr


def test_format_inr_indian_grouping_and_rounding() -> None:
    """Indian Rupee formatter uses Indian comma grouping and safe decimal rounding."""
    assert format_inr(0) == "₹0"
    assert format_inr(4890) == "₹4,890"
    assert format_inr(123456) == "₹1,23,456"
    assert format_inr(1234.5) == "₹1,234.50"
    assert format_inr(10.999) == "₹11"
    assert format_inr(-125000) == "-₹1,25,000"




def test_all_dashboard_sections_render_cleanly() -> None:
    """Every navigation section renders without exceptions on the sample dataset."""
    at = AppTest.from_file("app.py", default_timeout=15)
    at.run()
    assert not at.exception

    sections = (
        "Overview",
        "Sales Analytics",
        "Leftover Analysis",
        "Time Slot Analysis",
        "Recommendations",
        "Data Explorer",
    )
    for section in sections:
        at.sidebar.radio[0].set_value(section).run()
        assert not at.exception, f"Exception in section {section}: {at.exception}"


def test_filters_reset_and_empty_filter_handling() -> None:
    """Sidebar filters, Reset Filters, and empty-filter states behave cleanly."""
    at = AppTest.from_file("app.py", default_timeout=15)
    at.run()
    assert any("Showing 20 of 20 record(s)." in c.value for c in at.sidebar.caption)

    # Filter item & time slot
    at.sidebar.multiselect[1].set_value(["Samosa"]).run()
    assert any("Showing 4 of 20 record(s)." in c.value for c in at.sidebar.caption)

    at.sidebar.multiselect[2].set_value(["1-2 PM"]).run()
    assert any("Showing 1 of 20 record(s)." in c.value for c in at.sidebar.caption)

    # Empty filter shows warning without crashing
    at.sidebar.multiselect[1].set_value([]).run()
    assert not at.exception
    assert len(at.warning) > 0

    # Reset Filters restores all 20 records
    reset_btn = [b for b in at.sidebar.button if b.label == "Reset Filters"][0]
    reset_btn.click().run()
    assert not at.exception
    assert any("Showing 20 of 20 record(s)." in c.value for c in at.sidebar.caption)


def test_invalid_csv_upload_does_not_fallback_to_analytics() -> None:
    """Invalid uploaded CSV displays validation errors and suppresses analytics."""
    bad_csv = io.BytesIO(
        b"date,time_slot,item,quantity_available,quantity_sold,leftover,unit_price\n"
        b"2026-11-30,5-6 PM,Samosa,20,25,-5,15\n"
    )
    bad_csv.name = "invalid.csv"

    with patch("streamlit.sidebar.file_uploader", return_value=bad_csv):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        at.sidebar.radio[1].set_value("Upload CSV File").run()
        assert not at.exception
        assert len(at.error) >= 2
        assert len(at.subheader) == 0


def test_valid_csv_upload_and_data_explorer_search() -> None:
    """Valid uploaded CSV updates filters dynamically and Data Explorer search works."""
    good_csv = io.BytesIO(
        b"\xef\xbb\xbfdate,time_slot,item,quantity_available,quantity_sold,leftover,unit_price\n"
        b"2026-12-02,1-2 PM,Vada Pav,50,45,5,20\n"
        b"2026-12-02,3-4 PM,Poha,30,20,10,25\n"
    )
    good_csv.name = "canteen_new.csv"

    with patch("streamlit.sidebar.file_uploader", return_value=good_csv):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        at.sidebar.radio[1].set_value("Upload CSV File").run()
        assert not at.exception
        assert len(at.error) == 0
        assert any("Showing 2 of 2 record(s)." in c.value for c in at.sidebar.caption)

        at.sidebar.radio[0].set_value("Data Explorer").run()
        assert not at.exception
        at.text_input[0].set_value("Vada").run()
        assert any("Showing 1 record(s)." in c.value for c in at.caption)

        at.text_input[0].set_value("NonExistentItem").run()
        assert not at.exception
        assert any("Showing 0 record(s)." in c.value for c in at.caption)
