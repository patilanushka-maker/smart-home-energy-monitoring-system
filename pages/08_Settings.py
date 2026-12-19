"""Settings page for the Smart Home Energy Monitoring System.

Manages session-based configuration for the illustrative electricity tariff
and simulated alert thresholds. Settings are stored in ``st.session_state``
only and are never written to CSV files, config files, or databases.
"""

from pathlib import Path
import sys

import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from home_energy.settings import (  # noqa: E402
    SETTINGS_SESSION_KEY,
    get_active_settings,
    get_default_settings,
    reset_settings,
    validate_settings,
)


def main() -> None:
    """Render the session-based Settings page."""
    st.set_page_config(
        page_title="Settings | Smart Home Energy Monitoring System",
        page_icon="⚙️",
        layout="wide",
    )

    st.title("⚙️ Settings")
    st.info(
        "**Session-Based Configuration:** Settings configured here apply across "
        "all pages for the **current browser session only**. They are stored in "
        "Streamlit session state, are **not** persisted across application restarts, "
        "and are never written to CSV or project files."
    )

    defaults = get_default_settings()
    active = get_active_settings(st.session_state)

    if st.session_state.pop("settings_saved_notice", False):
        st.success("Settings saved and applied to the current session.")
    if st.session_state.pop("settings_reset_notice", False):
        st.success("Settings restored to the original project defaults.")

    # E. Current Configuration Summary
    st.subheader("Current Active Configuration")
    st.caption(
        "These values are currently active across Dashboard, Appliance Monitoring, "
        "Electricity Cost, Alerts & Notifications, and History & Reports. "
        "Unsaved edits in the form below do not take effect until you click Save Settings."
    )
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Active Electricity Tariff", f"₹{active['tariff_inr_per_kwh']:.2f} / kWh")
    c2.metric("Household Power Threshold", f"{active['household_high_power_w']:.0f} W")
    c3.metric("Appliance Power Threshold", f"{active['appliance_high_power_w']:.0f} W")
    c4.metric("Power-Spike Threshold", f"{active['power_spike_percent']:.0f}%")

    st.divider()

    # A. Electricity Cost Settings & B. Alert Threshold Settings (Form prevents silent updates)
    with st.form("settings_form"):
        st.subheader("Electricity Cost Settings")
        tariff_input = st.number_input(
            f"Electricity Tariff (₹/kWh) — Default: ₹{defaults['tariff_inr_per_kwh']:.2f}/kWh",
            min_value=0.01,
            value=float(active["tariff_inr_per_kwh"]),
            step=0.50,
            format="%.2f",
        )
        st.caption(
            "This flat tariff is an illustrative simulation rate only — not an actual "
            "electricity provider tariff or utility billing schedule."
        )

        st.divider()

        st.subheader("Alert Threshold Settings")
        t1, t2, t3 = st.columns(3)
        with t1:
            household_threshold_input = st.number_input(
                f"Household High-Power Threshold (W) — Default: {defaults['household_high_power_w']:.0f} W",
                min_value=1.0,
                value=float(active["household_high_power_w"]),
                step=100.0,
                format="%.2f",
            )
        with t2:
            appliance_threshold_input = st.number_input(
                f"Individual Appliance High-Power Threshold (W) — Default: {defaults['appliance_high_power_w']:.0f} W",
                min_value=1.0,
                value=float(active["appliance_high_power_w"]),
                step=50.0,
                format="%.2f",
            )
        with t3:
            spike_threshold_input = st.number_input(
                f"Appliance Power-Spike Threshold (%) — Default: {defaults['power_spike_percent']:.0f}%",
                min_value=1.0,
                value=float(active["power_spike_percent"]),
                step=5.0,
                format="%.2f",
            )
        st.caption(
            "These are illustrative software thresholds for simulated alerts — "
            "not electrical safety limits or circuit-breaker ratings."
        )

        st.divider()

        # C. Save Settings
        save_clicked = st.form_submit_button("💾 Save Settings", type="primary")

    if save_clicked:
        candidate = {
            "tariff_inr_per_kwh": tariff_input,
            "household_high_power_w": household_threshold_input,
            "appliance_high_power_w": appliance_threshold_input,
            "power_spike_percent": spike_threshold_input,
        }
        try:
            validated = validate_settings(candidate)
        except (TypeError, ValueError) as exc:
            st.error(f"Invalid settings — changes were not saved: {exc}")
        else:
            st.session_state[SETTINGS_SESSION_KEY] = validated
            st.session_state["settings_saved_notice"] = True
            st.rerun()

    # D. Reset to Defaults
    if st.button("↩️ Reset to Defaults"):
        st.session_state[SETTINGS_SESSION_KEY] = reset_settings()
        st.session_state["settings_reset_notice"] = True
        st.rerun()


if __name__ == "__main__":
    main()
