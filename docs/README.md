# Smart Home Energy Monitoring System — Technical Documentation

This folder is the single source of truth for all technical documentation, architecture decisions, data flows, simulated dataset schemas, module specifications, page responsibilities, and validation logs for the **Smart Home Energy Monitoring System**.

> **Scope Reminder:** This project is a **software-only IoT simulation**. It does not connect to real electrical hardware, ESP32 devices, MQTT brokers, or cloud platforms. All readings are simulated, and all cost figures are estimates.

## Documentation Index

| File | Purpose |
| :--- | :--- |
| [01-architecture.md](01-architecture.md) | Overall system architecture, separation of concerns, tech stack, and design principles. |
| [02-data-flow.md](02-data-flow.md) | End-to-end data flow from simulated readings and session settings to UI rendering and read-only CSV history. |
| [03-dataset.md](03-dataset.md) | Simulated appliance profiles, telemetry schema, and local CSV format. |
| [04-modules.md](04-modules.md) | Breakdown of each Python module in `src/home_energy/` and `app.py`. |
| [05-pages-and-navigation.md](05-pages-and-navigation.md) | Responsibilities of all nine Streamlit multipage views and sidebar navigation. |
| [06-execution-and-validation-log.md](06-execution-and-validation-log.md) | Chronological log of phase implementations and validation results. |

## Status

- **Current Phase:** All 16 development phases complete (all 9 Streamlit pages, 14 core/helper modules, and automated tests implemented and audited).
