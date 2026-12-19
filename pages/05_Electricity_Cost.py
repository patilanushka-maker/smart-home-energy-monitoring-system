"""Electricity Cost page for the Smart Home Energy Monitoring System.

Displays software-simulated household and appliance-wise estimated electricity
expenses using the illustrative flat default tariff (₹8.00/kWh) and, when
available, read-only historical estimates from local CSV storage.
"""

from pathlib import Path
import sys

import plotly.express as px
import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from home_energy.cost import DEFAULT_TARIFF_INR_PER_KWH  # noqa: E402
from home_energy.electricity_cost import (  # noqa: E402
    DEFAULT_COST_DURATION_HOURS,
    build_historical_cost_data,
    build_snapshot_cost_data,
)
from home_energy.settings import get_active_settings  # noqa: E402
from home_energy.storage import DEFAULT_CSV_PATH  # noqa: E402


def _load_or_refresh_cost_data(
    rate_per_kwh: float,
    force_refresh: bool = False,
) -> dict | None:
    """Return session-stored simulated cost snapshot or generate a fresh one."""
    tariff_changed = st.session_state.get("electricity_cost_tariff") != rate_per_kwh
    if force_refresh or tariff_changed or "electricity_cost_data" not in st.session_state:
        try:
            st.session_state["electricity_cost_data"] = build_snapshot_cost_data(
                rate_per_kwh=rate_per_kwh
            )
            st.session_state["electricity_cost_tariff"] = rate_per_kwh
        except (TypeError, ValueError) as exc:
            st.error(f"Unable to calculate simulated electricity cost: {exc}")
            return None
        except Exception:
            st.error(
                "An unexpected error occurred while calculating simulated electricity costs. "
                "Please try refreshing."
            )
            return None
    return st.session_state["electricity_cost_data"]


def main() -> None:
    """Render the simulated Electricity Cost page."""
    st.set_page_config(
        page_title="Electricity Cost | Smart Home Energy Monitoring System",
        page_icon="💰",
        layout="wide",
    )

    active_settings = get_active_settings(st.session_state)
    active_tariff = active_settings["tariff_inr_per_kwh"]

    st.title("💰 Electricity Cost Estimator (Simulated)")
    st.info(
        "**Simulation & Estimate Notice:** All readings and electricity costs on "
        "this page are **software-simulated estimates** calculated with a single "
        f"illustrative flat tariff (`₹{active_tariff:.2f}/kWh`). "
        "They do **not** represent actual utility bills, slab tariffs, taxes, or "
        "fixed utility charges."
    )

    header_col, action_col = st.columns([4, 1])
    with action_col:
        refresh_clicked = st.button(
            "🔄 Refresh Simulated Snapshot",
            use_container_width=True,
        )

    data = _load_or_refresh_cost_data(active_tariff, force_refresh=refresh_clicked)
    if data is None:
        return

    with header_col:
        st.caption(
            f"**Data Source:** `{data['data_source']}`  |  "
            f"**Snapshot Timestamp (UTC):** `{data['timestamp']}`"
        )

    st.divider()

    # A. Household Cost Overview
    st.subheader("Household Cost Overview (Illustrative 1-Hour Snapshot)")
    o1, o2, o3, o4 = st.columns(4)
    o1.metric(
        f"Estimated Energy ({DEFAULT_COST_DURATION_HOURS:g}-Hour)",
        f"{data['total_energy_kwh']:.4f} kWh",
    )
    o2.metric(
        "Estimated Household Cost",
        f"₹{data['total_estimated_cost_inr']:,.2f}",
    )
    o3.metric(
        "Applied Tariff (Illustrative)",
        f"₹{data['rate_per_kwh']:.2f} / kWh",
    )
    o4.metric("Appliances Included", data["appliance_count"])
    st.caption(
        f"Calculated over an illustrative **{data['duration_hours']:g}-hour** "
        "constant-power period from the current simulated household snapshot. "
        "This is not actual daily or monthly billing."
    )

    st.divider()

    # B. Appliance-wise Cost Breakdown
    st.subheader("Appliance-wise Estimated Cost Breakdown")
    breakdown_df = data["breakdown_df"]
    st.dataframe(breakdown_df, use_container_width=True, hide_index=True)

    if data["total_estimated_cost_inr"] <= 0.0:
        st.info(
            "Total estimated household cost is currently ₹0.00 (all appliances OFF). "
            "Cost share is 0.00% for all appliances."
        )
    else:
        chart_df = breakdown_df.sort_values(
            by="Estimated Cost (₹)",
            ascending=True,
        )
        fig = px.bar(
            chart_df,
            x="Estimated Cost (₹)",
            y="Appliance Name",
            orientation="h",
            text="Share of Total Cost (%)",
            hover_data=["Current Simulated Power (W)", "Estimated Energy (kWh)"],
            title="Estimated Simulated Electricity Cost by Appliance (₹)",
        )
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_layout(
            xaxis_title="Estimated Cost (₹)",
            yaxis_title="Appliance",
            margin=dict(l=20, r=40, t=50, b=20),
        )
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # E. Cost Summary
    st.subheader("Cost Summary Highlights")
    summary = data["cost_summary"]
    highest = summary["highest_cost_appliance"]
    lowest = summary["lowest_cost_appliance"]
    largest_share = summary["largest_share_appliance"]

    s1, s2, s3 = st.columns(3)
    if highest is not None:
        s1.metric(
            "Highest Estimated-Cost Appliance",
            highest["appliance_name"],
            f"₹{highest['estimated_cost_inr']:,.2f}",
        )
    if lowest is not None:
        s2.metric(
            "Lowest Estimated-Cost Appliance",
            lowest["appliance_name"],
            f"₹{lowest['estimated_cost_inr']:,.2f}",
        )
    if largest_share is not None:
        s3.metric(
            "Largest Share of Household Cost",
            largest_share["appliance_name"],
            f"{largest_share['cost_share_pct']:.2f}%",
        )
    else:
        s3.metric(
            "Largest Share of Household Cost",
            "None (₹0.00 total)",
            "0.00%",
        )

    st.divider()

    # C. Cost Calculation Explanation
    st.subheader("How Estimated Cost Is Calculated")
    st.markdown(
        f"""
        **Formula:**

        `Estimated Cost (₹) = Energy Consumption (kWh) × Tariff (₹/kWh)`

        - **Active Session Tariff:** `₹{active_tariff:.2f}/kWh` (Project Default: `DEFAULT_TARIFF_INR_PER_KWH = {DEFAULT_TARIFF_INR_PER_KWH:.1f}` in `src/home_energy/cost.py`).
        - **Illustrative Only:** This flat rate is an illustrative example, **not** an official electricity-board tariff. Real bills depend on local utility slabs, fixed charges, taxes, and consumer category.
        - **Configuration:** You can adjust the active session tariff on the **08 Settings** page.
        """
    )

    st.divider()

    # D. Historical Cost Estimate
    st.subheader("Historical Cost Estimate (Read-Only CSV)")
    try:
        historical = build_historical_cost_data(rate_per_kwh=active_tariff)
    except (TypeError, ValueError) as exc:
        st.error(f"Stored historical CSV data could not be validated: {exc}")
        return
    except Exception:
        st.error(
            "An unexpected error occurred while reading historical simulated data."
        )
        return

    if not historical["has_data"]:
        st.info(
            f"No historical simulated records are available yet in "
            f"`{DEFAULT_CSV_PATH.as_posix()}`. This page does not fabricate "
            "historical costs or write CSV files automatically."
        )
    else:
        h1, h2, h3 = st.columns(3)
        h1.metric(
            "Historical Estimated Energy",
            f"{historical['total_energy_kwh']:.4f} kWh",
        )
        h2.metric(
            "Historical Estimated Cost",
            f"₹{historical['total_estimated_cost_inr']:,.2f}",
        )
        h3.metric(
            "Recorded Intervals",
            historical["interval_count"],
        )
        st.caption(
            f"**Historical Period (UTC):** `{historical['period_start']}` to `{historical['period_end']}`  |  "
            f"**Records:** `{historical['record_count']}`  |  "
            f"**Assumption:** Illustrative **{historical['interval_hours']:g}-hour** per recorded "
            f"interval at **₹{historical['rate_per_kwh']:.2f}/kWh**. This is a simulated estimate, "
            "not an actual utility bill."
        )


if __name__ == "__main__":
    main()
