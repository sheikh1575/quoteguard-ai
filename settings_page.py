"""QuoteGuard AI - Settings page (target gross margin per trade)."""

import streamlit as st

from database import TRADES, get_profit_margin, save_contractor_settings

DEFAULT_MARGIN = 20.0


def render_settings_page():

    st.title("Settings")
    st.caption("Control how QuoteGuard prices your quotations.")

    with st.container(border=True):

        st.subheader("Target gross margin")
        st.caption(
            "Selling price = job cost ÷ (1 − margin). With a 25% margin, 25% of "
            "the quoted price is profit. A change only applies to quotations "
            "generated after you save it."
        )

        current = {trade: get_profit_margin(trade) for trade in TRADES}

        with st.form("margin_form"):

            new_values = {}

            for trade in TRADES:
                saved = current[trade]

                new_values[trade] = st.number_input(
                    f"{trade.title()} target margin (%)",
                    min_value=0.0,
                    max_value=99.0,
                    value=float(saved) if saved is not None else DEFAULT_MARGIN,
                    step=0.5,
                    key=f"settings_margin_{trade}"
                )

                if saved is None:
                    st.caption(
                        f"No margin saved for {trade.title()} yet. "
                        f"{DEFAULT_MARGIN:g}% is only a suggestion until you save."
                    )

            submitted = st.form_submit_button(
                "Save Settings",
                type="primary",
                use_container_width=True
            )

        if submitted:

            try:
                for trade in TRADES:
                    if current[trade] is None or float(current[trade]) != new_values[trade]:
                        save_contractor_settings(trade, new_values[trade])

            except ValueError as error:
                st.error(str(error))

            else:
                st.success("Settings saved.")