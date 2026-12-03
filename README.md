# College Canteen Demand & Waste Management

A lightweight, interactive Streamlit dashboard for analyzing college canteen food sales, tracking leftover quantities, identifying peak demand time slots, and generating plain-language preparation recommendations from CSV records.

> **Data Note:** The included [`data.csv`](data.csv) contains **20 overview records provided by the canteen worker** "Deepak" covering 5 food items across 4 time slots on `2026-11-30`. All outputs below reflect those overview records. More details of data collection is mentioned in fieldwork.md


---

## 1. Project Overview

Small college canteens often struggle to balance daily food preparation against changing student demand. Preparing too little of popular items causes early sell-outs, while preparing too much of slower-moving items leads to leftover food and waste.

This project provides a simple CSV-based dashboard built with **Python**, **Streamlit**, **Pandas**, **Plotly**, and **Pytest**. Instead of requiring complex restaurant POS infrastructure, canteen staff can upload a daily CSV file, inspect sales and leftover metrics, compare demand across time slots, and review rule-based preparation guidance.

---

## 2. Problem Statement

Based on primary research and discussion with **Deepak** (College Canteen), managing daily food quantities without structured records presents three core challenges:

1. Popular food items sell out quickly during busy hours, making availability hard to maintain.
2. Unsold food items accumulate as leftovers at the end of the day, causing food wastage.
3. Estimating daily customer demand manually from notebooks or spreadsheets makes item-level comparison and preparation planning slow and error-prone.

---

## 3. Project Objectives

- Validate uploaded and local canteen CSV files strictly without silently altering or dropping invalid records.
- Compute dynamic sales, revenue (`₹`), leftover quantities, and leftover percentages using Pandas.
- Visualize item-wise sales, revenue, leftovers, and time-slot demand through interactive Plotly charts.
- Provide non-technical, rule-based food preparation recommendations with configurable thresholds.
- Support interactive filtering, searching, sorting, and CSV export of currently displayed records.

---

## 4. Features

- **Strict CSV Validation (`src/data_loader.py`):** Checks required columns, missing/blank values, numeric types, non-negative quantities/prices, `YYYY-MM-DD` date format, allowed time slots (`9-10 AM`, `11-12 AM`, `1-2 PM`, `3-4 PM`), `quantity_available = quantity_sold + leftover`, duplicate `(date, time_slot, item)` keys, UTF-8 BOM headers, and empty/malformed files.
- **Overview Dashboard:** Executive KPI cards (Total Available, Total Sold, Total Leftovers, Total Revenue in `₹`, Overall Leftover %), highlight cards, and Sold vs. Leftover comparison chart.
- **Sales Analytics:** Best-selling item, top revenue item, interactive item-wise sales and revenue bar charts, and summary table.
- **Leftover Analysis:** Highest leftover item, dynamic high-leftover warning indicators (`≥ 35%` default threshold), leftover quantity and leftover percentage charts, and waste table.
- **Time Slot Analysis:** Peak demand time slot KPIs, chronological sales vs. leftovers comparison across time slots, grouped item-by-slot bar chart, and interactive demand heatmap.
- **Rule-Based Recommendations (`src/recommendations.py`):** Plain-language observations, suggested actions, and reasons covering best-sellers, high-sales/low-leftover items, high-leftover reduction targets, moderate items, and frequent sell-out stock reviews — with adjustable threshold sliders and a sample-data disclaimer.
- **Interactive Filters & Data Explorer:** Sidebar filters for **Date**, **Food Item**, and **Time Slot** with **Reset Filters**, search and sort controls, CSV upload with safe error blocking (never falls back silently to misleading analytics), and CSV download of currently displayed data.

---

## 5. Technology Stack

- **Python** (3.9+)
- **Streamlit** — interactive web dashboard UI
- **Pandas** & **NumPy** — CSV parsing, validation, and dynamic aggregations
- **Plotly** — interactive light-theme visualizations
- **Pytest** — automated unit and Streamlit workflow tests

---

## 6. Folder Structure

```text
College_Canteen_management/
├── .streamlit/
│   └── config.toml             # Clean light theme configuration
├── .gitignore
├── README.md
├── requirements.txt
├── app.py                      # Complete Streamlit dashboard application
├── data.csv                    # 20-row overview dataset provided by the canteen worker
├── research.md                 # Primary & secondary research notes
├── fieldwork.md                # On-site canteen fieldwork notes
├── docs/
│   ├── research.md             # Copy of research documentation
│   └── fieldwork.md            # Copy of fieldwork documentation
├── src/
│   ├── __init__.py
│   ├── data_loader.py          # CSV loading & strict schema/rule validation
│   ├── analytics.py            # Pandas KPI, item, and time-slot analytics engine
│   └── recommendations.py      # Rule-based preparation recommendations
├── tests/
│   ├── __init__.py
│   ├── test_analytics.py       # Unit tests for analytics calculations
│   ├── test_app.py             # End-to-end Streamlit AppTest workflow tests
│   ├── test_data_loader.py     # Unit tests for valid and invalid CSV cases
│   └── test_recommendations.py # Unit tests for recommendation rules & thresholds
├── evidence/                   # Place genuine screenshots and validation artifacts here
├── recording/                  # Place your 3-minute screen recording walkthrough here
│   └── README.md
└── ai-chats/                   # AI conversation logs / development notes
```

---

## 7. Installation Instructions (macOS)

Ensure Python 3 (`python3 --version`) is installed on your Mac, then clone or open the project directory in Terminal:

```bash
cd College_Canteen_management

python3 -m venv venv

source venv/bin/activate

pip install -r requirements.txt
```

---

## 8. Commands to Run the Project

### Run Automated Tests

```bash
pytest -v
```

### Run the Streamlit Dashboard

```bash
streamlit run app.py
```

The dashboard opens in your browser at `http://localhost:8501`.

---

## 9. Dataset Schema

Each CSV file must contain the following 7 required columns:

| Column | Type | Rules & Allowed Values |
| :--- | :--- | :--- |
| `date` | Date (`YYYY-MM-DD`) | Valid calendar date (e.g., `2026-11-30`) |
| `time_slot` | String | Must be one of: `9-10 AM`, `11-12 AM`, `1-2 PM`, `3-4 PM` |
| `item` | String | Non-empty food item name |
| `quantity_available` | Number (`>= 0`) | Must equal `quantity_sold + leftover` |
| `quantity_sold` | Number (`>= 0`) | Units sold in that slot |
| `leftover` | Number (`>= 0`) | Unsold units remaining in that slot |
| `unit_price` | Number (`>= 0`) | Price per unit in Indian Rupees (`₹`) |

Duplicate `(date, time_slot, item)` combinations, missing values, negative numbers, and malformed rows are rejected with clear error messages.

---

## 10. Sample Analytics Output (From Worker Overview Dataset)

The metrics below are dynamically calculated from the **20 overview records provided by the canteen worker** in [`data.csv`](data.csv) (`2026-11-30`):

### Overall KPIs (Overview Data)

| Metric | Value |
| :--- | :--- |
| **Total Quantity Available** | `490` units |
| **Total Quantity Sold** | `329` units |
| **Total Leftover Quantity** | `161` units |
| **Total Revenue** | `₹10,350` |
| **Overall Leftover Percentage** | `32.9%` (`32.86%`) |
| **Best-Selling Item** | `Samosa` (`96` units sold) |
| **Highest Leftover Item** | `Patties` (`53` leftover · `48.2%`) |
| **Peak Sales Time Slot** | `1-2 PM` (`132` units sold · `₹4,250` revenue) |

### Item-Wise Summary (Overview Data)

| Food Item | Available | Sold | Leftover | Revenue | Leftover % |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `Samosa` | 115 | 96 | 19 | ₹1,440 | 16.5% |
| `Maggi` | 90 | 73 | 17 | ₹3,650 | 18.9% |
| `Patties` | 110 | 57 | 53 | ₹1,140 | 48.2% |
| `Cold Coffee` | 85 | 54 | 31 | ₹2,160 | 36.5% |
| `Sandwich` | 90 | 49 | 41 | ₹1,960 | 45.6% |

### Time-Slot Summary (Overview Data)

| Time Slot | Available | Sold | Leftover | Revenue | Leftover % |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `9-10 AM` | 105 | 64 | 41 | ₹1,820 | 39.0% |
| `11-12 AM` | 120 | 81 | 39 | ₹2,540 | 32.5% |
| `1-2 PM` | 170 | 132 | 38 | ₹4,250 | 22.4% |
| `3-4 PM` | 95 | 52 | 43 | ₹1,740 | 45.3% |

---

## 11. Screenshots & Walkthrough Recording

All screenshots below were captured from the live running Streamlit dashboard (`http://localhost:8501`):

### Overview Dashboard
![Overview Dashboard](evidence/overview.png)

### Sales Analytics
![Sales Analytics](evidence/sales_analytics.png)

### Leftover Analysis & Warnings
![Leftover Analysis](evidence/leftover_analysis.png)

### Time Slot Analysis & Heatmap
![Time Slot Analysis](evidence/time_slot_analysis.png)

### Preparation Recommendations
![Recommendations](evidence/recommendations.png)

### Data Explorer & CSV Upload
![Data Explorer](evidence/data_explorer.png)

### Browser Walkthrough Recording
- **Video Walkthrough:** [`recording/canteen_dashboard_walkthrough.mp4`](recording/canteen_dashboard_walkthrough.mp4)
---

## 12. Limitations

- **Overview Dataset Scope:** The default [`data.csv`](data.csv) contains 20 overview records provided by the canteen worker for a single date (`2026-11-30`), so insights do not yet capture multi-week or seasonal trends.
- **Rule-Based Guidance (Not Predictive ML):** Recommendations rely on configurable percentage thresholds rather than historical demand forecasting; they are planning aids, not guaranteed predictions.
- **Fixed Time Slots:** Validation enforces the four canteen slots (`9-10 AM`, `11-12 AM`, `1-2 PM`, `3-4 PM`).
- **Session-Only Uploads:** Uploaded CSV files are processed in memory for the current session and are not persisted to a database.

---

## 13. Future Improvements

- Multi-week and day-of-week trend analysis (e.g., exam weeks vs. regular class days).
- Persistent SQLite/PostgreSQL storage for daily logs instead of manual CSV re-uploads.
- Cost-of-waste (`leftover * unit_price` or ingredient cost) tracking alongside revenue.
- Automated daily/weekly summary export (PDF or email digest) for canteen managers.
- Configurable time-slot definitions in settings for canteens with extended operating hours.
