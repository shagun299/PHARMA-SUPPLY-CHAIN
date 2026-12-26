# API SENTINEL

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Open%20API%20Sentinel-167763?style=for-the-badge)](https://api-sentinel-6j0e.onrender.com)

**Live website:** https://api-sentinel-6j0e.onrender.com

> The interactive application is hosted on Render. GitHub displays the source code and project documentation; open the Live Demo link above to use the running website.


API Sentinel is an AI-ready pharmaceutical API supply-chain intelligence workspace for small and medium-sized Indian pharmaceutical manufacturers.

The current Streamlit MVP includes API/material master data, supplier records, inventory movements, purchase orders, trade-data imports and transparent rule-based risk alerts. Its interface uses a consistent light SaaS design with an operational dashboard, quick workflow links and clearer data-quality notices.

## Features

- Overview: live database-backed material, supplier, inventory, purchase-order and alert summaries.
- API intelligence: create, search, edit and delete material records.
- Suppliers: supplier profiles, material relationships, qualification status and lead-time information.
- Inventory: receipts, issues and adjustments with transaction history; separate reserved and quarantined quantities.
- Batch & quality: batch allocation without double-counting stock, quarantine/release/hold/reject, expiry/retest alerts, warehouse tags and recall trace.
- Supplier intelligence: document vault, expiry monitoring, material coverage and delivery KPIs based on completed PO timestamps.
- Control tower: in-app action queue, overdue PO warnings and reorder suggestions from 90-day issue history.
- Smart procurement: multi-material POs with per-line and supplier-material validation.
- Reports & audit: CSV exports, ZIP report bundle and activity history.
- Purchase orders: create orders, confirm/cancel them, receive partial or complete quantities and update inventory atomically.
- Import intelligence: validated CSV imports, country-level shares, HHI concentration calculations, historical trends and exports.
- Risk overview: transparent rules for low stock, overdue purchase orders, supplier qualification and import concentration.

## Run locally

Requirements: Python 3.10+ and pip.

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    streamlit run app.py

On Windows, double-click start_app.bat.

## First launch and demo data

The database is created automatically at data/api_sentinel.db. On an empty workspace, use Load demo workspace in the sidebar to insert illustrative records.

All preloaded supplier, procurement, inventory and trade-statistics records are simulated examples. They are not real suppliers, real purchase orders, verified market prices or official government import figures. The sample file is data/sample/api_import_sample.csv.

## Trade-data CSV format

Required columns:

    period,hs_code,product_description,country,import_value_inr,import_quantity,quantity_unit

The period must use YYYY-MM. Optional fields are data_source and is_simulated (0 or 1). Verify HS-code scope before describing a trade category as a specific API: tariff headings can include intermediates or other chemical products. Import value divided by quantity is an aggregate customs unit-value proxy, not a company's verified purchase price.

## Data safety and compliance boundary

- SQLite database: data/api_sentinel.db.
- Schema reference: schema.sql.
- Database access: src/db.py.
- Business calculations and transaction logic: src/logic.py.
- .gitignore excludes local database files and secrets.
- Purchase-order receipts and their inventory updates are committed in one database transaction.
- Supplier qualification is controlled by the organisation's authorised quality process. The application does not approve suppliers automatically.
- This is a development prototype, not validated procurement software or a GMP-compliant electronic record system.

## Tests

    python -m unittest discover -s tests -v

## Operational module notes

Batch creation allocates previously recorded on-hand stock and never adds stock twice. Quality disposition synchronises aggregate quarantine; batch issues reduce batch quantity and material on-hand in one transaction. Supplier documents are stored as SQLite BLOBs and inherit the host's persistence limitations.

## MVP limitations

- Authentication, role-based access control and multi-tenant isolation are not enabled. This is not a secured multi-user workspace.
- No direct ERP, supplier portal or instrument integrations.
- Email notifications require SMTP/provider credentials and are not enabled; in-app alerts are available.
- Warehouse visibility is batch-location based; unbatched stock remains at material level until allocated.
- Trade-data CSV ingestion is manual; no live government data sync is implemented.
- Reorder and risk insights are transparent rules/statistical estimates, not trained ML predictions or disruption probabilities.
- Local SQLite on ephemeral hosting is not suitable for durable production data; configure persistent storage or a managed database before using this with real company records.

## Planned next phases

1. Add managed PostgreSQL and authentication.
2. Expand purchase orders to multiple material lines.
3. Add external trade-data ingestion and reviewed HS-code mappings.
4. Add consumption and supplier lead-time history.
5. Develop and evaluate forecasting and risk models using authorised, representative data.
