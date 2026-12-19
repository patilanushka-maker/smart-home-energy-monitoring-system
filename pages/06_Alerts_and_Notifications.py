"""Alerts & Notifications page for the Smart Home Energy Monitoring System.

Evaluates and displays software-simulated threshold and power-spike alerts.
WARNING and INFO are application labels only — alerts do not detect real
electrical faults or send external email, SMS, or push notifications.
"""

from pathlib import Path
import sys

import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from home_energy.alert_monitoring import (  # noqa: E402
    VALID_ALERT_TYPE_FILTERS,
    VALID_SEVERITY_FILTERS,
    alerts_to_dataframe,
    build_alert_monitoring_data,
    build_alert_monitoring_from_readings,
    filter_alerts,
    refresh_alert_monitoring_data,
)
from home_energy.alerts import (  # noqa: E402
    DEFAULT_APPLIANCE_HIGH_POWER_W,
    DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    DEFAULT_POWER_SPIKE_PERCENT,
)
from home_energy.settings import get_active_settings  # noqa: E402


def _load_or_refresh_alert_state(
    settings: dict[str, float],
    force_refresh: bool = False,
) -> dict | None:
    """Initialize or refresh session-state alert data while preserving prior readings."""
    threshold_kwargs = {
        "household_threshold_w": settings["household_high_power_w"],
        "appliance_threshold_w": settings["appliance_high_power_w"],
        "spike_percent": settings["power_spike_percent"],
    }
    thresholds_changed = (
        st.session_state.get("alert_monitoring_thresholds") != threshold_kwargs
    )
    try:
        if "alert_monitoring_data" not in st.session_state:
            # First load has no previous readings; never fabricate fake prior data.
            st.session_state["alert_monitoring_data"] = build_alert_monitoring_data(
                previous_readings=None,
                **threshold_kwargs,
            )
            st.session_state["alert_monitoring_previous"] = None
        elif force_refresh:
            prior = st.session_state["alert_monitoring_data"]["current_readings"]
            st.session_state["alert_monitoring_previous"] = prior
            st.session_state["alert_monitoring_data"] = refresh_alert_monitoring_data(
                st.session_state["alert_monitoring_data"],
                **threshold_kwargs,
            )
        elif thresholds_changed:
            existing = st.session_state["alert_monitoring_data"]
            st.session_state["alert_monitoring_data"] = (
                build_alert_monitoring_from_readings(
                    existing["current_readings"],
                    previous_readings=st.session_state.get("alert_monitoring_previous"),
                    timestamp=existing["timestamp"],
                    **threshold_kwargs,
                )
            )
        st.session_state["alert_monitoring_thresholds"] = dict(threshold_kwargs)
    except (TypeError, ValueError) as exc:
        st.error(f"Unable to evaluate simulated alerts: {exc}")
        return None
    except Exception:
        st.error(
            "An unexpected error occurred while evaluating simulated alerts. "
            "Please try refreshing."
        )
        return None

    return st.session_state["alert_monitoring_data"]


def main() -> None:
    """Render the simulated Alerts & Notifications page."""
    st.set_page_config(
        page_title="Alerts & Notifications | Smart Home Energy Monitoring System",
        page_icon="🔔",
        layout="wide",
    )

    st.title("🔔 Alerts & Notifications (Simulated)")
    st.info(
        "**Simulation & Safety Notice:** All alerts on this page are generated from "
        "**software-simulated readings** using illustrative thresholds. `WARNING` and "
        "`INFO` are application labels only — they do **not** detect real electrical "
        "faults, represent safety certifications, or send external email, SMS, or push notifications."
    )

    # F. Refresh Controls
    header_col, action_col = st.columns([4, 1])
    with action_col:
        refresh_clicked = st.button(
            "🔄 Refresh & Evaluate Alerts",
            use_container_width=True,
        )

    active_settings = get_active_settings(st.session_state)
    state = _load_or_refresh_alert_state(
        active_settings,
        force_refresh=refresh_clicked,
    )
    if state is None:
        return

    comparison_note = (
        "Previous snapshot available (power-spike comparison active)"
        if state["has_previous_snapshot"]
        else "Initial snapshot (click Refresh to compare against a previous snapshot for power spikes)"
    )
    with header_col:
        st.caption(
            f"**Data Source:** `{state['data_source']}`  |  "
            f"**Snapshot Timestamp (UTC):** `{state['timestamp']}`  |  "
            f"**Spike Detection:** {comparison_note}"
        )

    st.divider()

    # A. Alert Overview
    st.subheader("Alert Overview")
    overview = state["overview"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Simulated Alerts", overview["total_alerts"])
    m2.metric("WARNING Alerts", overview["warning_count"])
    m3.metric("INFO Alerts", overview["info_count"])
    m4.metric("Appliances Affected", overview["affected_appliance_count"])

    st.divider()

    # E. Alert Filtering
    st.subheader("Filter Simulated Alerts")
    all_alerts = state["alerts"]
    appliance_names = sorted(
        {
            alert["appliance_name"]
            for alert in all_alerts
            if alert["appliance_name"] is not None
        }
    )
    appliance_options = ["All"] + appliance_names

    f1, f2, f3 = st.columns(3)
    with f1:
        selected_severity = st.selectbox(
            "Severity",
            options=list(VALID_SEVERITY_FILTERS),
        )
    with f2:
        selected_type = st.selectbox(
            "Alert Type",
            options=list(VALID_ALERT_TYPE_FILTERS),
        )
    with f3:
        selected_appliance = st.selectbox(
            "Appliance",
            options=appliance_options,
        )

    try:
        filtered_alerts = filter_alerts(
            all_alerts,
            severity=selected_severity,
            alert_type=selected_type,
            appliance_name=selected_appliance,
        )
    except (TypeError, ValueError) as exc:
        st.error(f"Invalid alert filter selection: {exc}")
        return

    st.divider()

    # B. Alert List
    st.subheader("Simulated Alert List")
    if not all_alerts:
        st.success(
            "No simulated alerts were triggered for the current snapshot. "
            "Click **Refresh & Evaluate Alerts** above to generate a new simulated snapshot "
            "and compare readings for power spikes."
        )
    elif not filtered_alerts:
        st.warning(
            "No simulated alerts match the currently selected severity, alert type, "
            "or appliance filters."
        )
    else:
        st.dataframe(
            alerts_to_dataframe(filtered_alerts),
            use_container_width=True,
            hide_index=True,
        )
        for alert in filtered_alerts:
            if alert["severity"] == "WARNING":
                st.warning(f"**[{alert['alert_type']}]** {alert['message']}")
            else:
                st.info(f"**[{alert['alert_type']}]** {alert['message']}")

    st.divider()

    # C. Alert Categories & D. Alert Threshold Information
    col_cat, col_thr = st.columns(2)

    with col_cat:
        st.subheader("Simulated Alert Categories")
        st.markdown(
            """
            1. **Household High Power (`HOUSEHOLD_HIGH_POWER` — `WARNING`)**
               Triggered when the summed simulated power across all appliances
               strictly exceeds the household power threshold.
            2. **Individual Appliance High Power (`APPLIANCE_HIGH_POWER` — `WARNING`)**
               Triggered when a single simulated appliance strictly exceeds the
               individual appliance power threshold.
            3. **Appliance Power Spike (`APPLIANCE_POWER_SPIKE` — `INFO`)**
               Triggered when an appliance's simulated power increases by more than
               the configured percentage compared to the previous snapshot (matched by
               `appliance_id`; appliances previously at `0 W` are skipped safely).
            """
        )

    with col_thr:
        st.subheader("Active & Default Illustrative Thresholds")
        st.markdown(
            f"""
            Currently active in this session (defaults from `src/home_energy/alerts.py`):
            - **Household High-Power Threshold:** `{active_settings['household_high_power_w']:.0f} W` *(Default: `{DEFAULT_HOUSEHOLD_HIGH_POWER_W:.0f} W`)*
            - **Individual Appliance High-Power Threshold:** `{active_settings['appliance_high_power_w']:.0f} W` *(Default: `{DEFAULT_APPLIANCE_HIGH_POWER_W:.0f} W`)*
            - **Appliance Power-Spike Threshold:** `{active_settings['power_spike_percent']:.0f}%` increase *(Default: `{DEFAULT_POWER_SPIKE_PERCENT:.0f}%`)*

            *Disclaimer:* These thresholds are illustrative software values only —
            not electrical safety limits, circuit-breaker ratings, or universal
            recommendations. Adjust them in the **08 Settings** page.
            """
        )

    st.caption(
        "Refreshing updates in-memory session state only and never writes to CSV files."
    )


if __name__ == "__main__":
    main()
