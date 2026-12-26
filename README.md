# API SENTINEL

AI-ready pharmaceutical API supply-chain intelligence workspace for small and medium-sized Indian pharmaceutical manufacturers.

This first version is a functional Streamlit MVP for API/material master data, supplier records, inventory movements, purchase orders, trade-data imports and transparent rule-based risk alerts. Machine-learning models are intentionally not implemented in this MVP.

## Features

- Overview: live database-backed material, supplier, inventory, purchase-order and alert summaries.
- API intelligence: create, search, edit and delete material records.
- Suppliers: supplier profiles, material relationships, qualification status and lead-time information.
- Inventory: receipts, issues and adjustments with transaction history; separate reserved and quarantined quantities.
- Purchase orders: create orders, confirm/cancel them, receive partial or complete quantities and update inventory atomically.
- Import intelligence: validated CSV imports, country-level shares, HHI concentration calculations, historical trends and exports.
- Risk overview: transparent rules for low stock, overdue purchase orders, supplier qualification and import concentration.

## Requirements

- Python 3.10 or newer recommended.
- pip.
- Windows, macOS or Linux.

## Run locally

Create a virtual environment:

    python -m venv .venv

Activate it on Windows PowerShell:

    .venv\Scripts\Activate.ps1

On macOS or Linux:

    source .venv/bin/activate

Install and run:

    pip install -r requirements.txt
    streamlit run app.py

Streamlit will print a local URL, usually http://localhost:8501.

On Windows, double-click start_app.bat to create a virtual environment if needed, install dependencies and start the application.

## First launch and demo data

The database is created automatically at data/api_sentinel.db. On an empty workspace, use Load demo workspace in the sidebar to insert illustrative records.

All preloaded supplier, procurement, inventory and trade-statistics records are simulated examples. They are not real suppliers, real purchase orders, verified market prices or official government import figures. The sample file is data/sample/api_import_sample.csv.

## Trade-data CSV format

Required columns:

    period,hs_code,product_description,country,import_value_inr,import_quantity,quantity_unit

The period must use YYYY-MM. Optional fields are data_source and is_simulated (0 or 1).

Use official sources such as India's TradeStat portal or UN Comtrade where appropriate. Verify HS-code scope before labelling a trade category as a specific API: tariff headings may include intermediates or other chemical products. Import value divided by quantity is an aggregate customs unit-value proxy, not a company's verified purchase price.

## Database and data safety

- SQLite database: data/api_sentinel.db.
- Schema reference: schema.sql.
- Database access and schema creation: src/db.py.
- Business calculations and inventory / PO transaction logic: src/logic.py.
- .gitignore excludes the local SQLite database and secrets.
- Inventory receipts through purchase orders are committed with the corresponding PO item update in one database transaction.
- Supplier qualification is a human/company-controlled field. The application does not approve suppliers automatically. Purchase orders are blocked unless the selected supplier is marked Approved and explicitly associated with the selected material.

Back up the SQLite database before experimenting with production-like data. Do not use identifiable, confidential or regulated company information without authorisation and appropriate controls.

## Tests

Run:

    python -m unittest discover -s tests -v

## Project structure

    PHARMA-SUPPLY-CHAIN/
    ├── app.py
    ├── requirements.txt
    ├── README.md
    ├── LICENSE
    ├── schema.sql
    ├── src/
    ├── pages/
    ├── data/sample/
    ├── tests/
    └── .streamlit/config.toml

## MVP limitations

- No login, role-based access control or multi-tenant isolation.
- No direct ERP, supplier portal or laboratory instrument integrations.
- Purchase order creation currently supports one material line per PO.
- Trade-data CSV ingestion is manual; no live government data sync is implemented.
- Risk alerts are transparent rules, not trained ML predictions.
- No supplier onboarding or qualification decision is automated.
- This is a development prototype, not validated procurement software or a GMP-compliant electronic record system.

## Planned next phases

1. Add role-based access and approval workflows.
2. Expand purchase orders to multiple material lines.
3. Add external trade-data ingestion and documented HS-code mapping.
4. Add consumption and supplier lead-time history tables.
5. Develop and evaluate forecasting and risk models using authorised, representative data.
