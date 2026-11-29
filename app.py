import os

import streamlit as st

from database import (
    TRADES,
    connect_db,
    format_timestamp,
    get_profit_margins,
    get_quote_details,
    init_db,
    save_job,
)
from catalogue_setup import PLUMBER_MATERIALS, ELECTRICIAN_MATERIALS
from quote_generation import generate_quote
from quote_pdf import generate_pdf, pdf_path_for_job
from settings_page import render_settings_page

st.set_page_config(
    page_title="QuoteGuard AI",
    page_icon="🛡️",
    layout="wide"
)


@st.cache_resource
def _prepare_database():
    # Creates missing tables and upgrades older databases.
    init_db()

    connection = connect_db()

    try:
        catalogues = {
            "plumber": PLUMBER_MATERIALS,
            "electrician": ELECTRICIAN_MATERIALS,
        }

        for trade, materials in catalogues.items():
            for name, unit in materials:
                existing = connection.execute(
                    """
                    SELECT id FROM items
                    WHERE trade = ? AND name = ? AND item_type = 'material'
                    """,
                    (trade, name),
                ).fetchone()

                if existing is None:
                    connection.execute(
                        """
                        INSERT INTO items
                        (trade, name, item_type, unit, unit_price)
                        VALUES (?, ?, 'material', ?, 0.0)
                        """,
                        (trade, name, unit),
                    )

        connection.commit()

    finally:
        connection.close()

    return True


# Get real information from SQLite
def get_dashboard_data():

    connection = connect_db()
    cursor = connection.cursor()

    try:
        cursor.execute("SELECT COUNT(*) FROM jobs")
        total_jobs = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM quotes")
        total_quotes = cursor.fetchone()[0]

        cursor.execute("""
            SELECT
                j.id,
                j.trade,
                j.description,
                j.created_at,
                q.selling_price
            FROM jobs j
            LEFT JOIN quotes q ON j.id = q.job_id
            ORDER BY j.id DESC
            LIMIT 5
        """)
        recent_jobs = cursor.fetchall()

    finally:
        connection.close()

    # Target margin for each trade, e.g. {"plumber": 25.0, "electrician": None}
    margins = get_profit_margins()

    return total_jobs, total_quotes, margins, recent_jobs


# Styling

st.markdown("""
<style>

/* =====================================================
   QUOTEGUARD AI — PROFESSIONAL WEBSITE THEME
   Styling for the QuoteGuard interface.
===================================================== */

:root {
    --qg-navy: #14243A;
    --qg-navy-soft: #203B5B;
    --qg-blue: #3978B8;
    --qg-blue-hover: #2D659D;
    --qg-bg: #F3F6FA;
    --qg-white: #FFFFFF;
    --qg-text: #1E293B;
    --qg-muted: #64748B;
    --qg-border: #E2E8F0;
    --qg-shadow: 0 4px 14px rgba(20, 36, 58, 0.055);
}

/* Main application background and content width */
.stApp {
    background: var(--qg-bg);
    color: var(--qg-text);
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
}

[data-testid="stMain"] {
    background: var(--qg-bg);
}

[data-testid="stMainBlockContainer"] {
    max-width: 1440px;
    padding-top: 2.2rem;
    padding-bottom: 3.5rem;
}

/* Typography */
h1, h2, h3, h4 {
    color: var(--qg-navy) !important;
    font-weight: 700 !important;
    letter-spacing: -0.035em;
}

h1 {
    font-size: 2.15rem !important;
    line-height: 1.2 !important;
    margin-bottom: 0.35rem !important;
}

h2 {
    font-size: 1.55rem !important;
    line-height: 1.3 !important;
}

h3 {
    font-size: 1.16rem !important;
    letter-spacing: -0.02em;
}

p, label, [data-testid="stMarkdownContainer"] {
    color: var(--qg-text);
}

[data-testid="stCaptionContainer"] {
    color: var(--qg-muted) !important;
    font-size: 0.88rem;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: var(--qg-navy);
    border-right: 1px solid rgba(255,255,255,0.06);
}

[data-testid="stSidebar"] > div {
    background: var(--qg-navy);
}

[data-testid="stSidebar"] * {
    color: #F8FAFC;
}

[data-testid="stSidebar"] h1 {
    color: #FFFFFF !important;
    font-size: 1.42rem !important;
    letter-spacing: -0.025em;
}

[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
    color: #B7C7D9 !important;
}

[data-testid="stSidebar"] hr {
    border-color: #34465C;
}

/* Sidebar navigation */
[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 7px;
}

[data-testid="stSidebar"] [role="radio"] {
    padding: 0.65rem 0.8rem;
    border-radius: 9px;
    transition: background 0.18s ease;
}

[data-testid="stSidebar"] [role="radio"]:hover {
    background: #203B5B;
}

[data-testid="stSidebar"] [role="radio"][aria-checked="true"] {
    background: #2B527B;
    box-shadow: inset 3px 0 0 #8DBCEB;
}

/* Bordered containers / page cards */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--qg-white);
    border: 1px solid var(--qg-border);
    border-radius: 13px;
    padding: 1rem 1.1rem;
    box-shadow: var(--qg-shadow);
    transition: border-color 0.18s ease, box-shadow 0.18s ease;
}

[data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: #D2DCE8;
    box-shadow: 0 6px 18px rgba(20, 36, 58, 0.075);
}

/* Dashboard metric tiles and summary figures */
[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid var(--qg-border);
    border-radius: 11px;
    padding: 1rem 1.05rem;
    min-height: 100px;
}

[data-testid="stMetricLabel"] {
    color: var(--qg-muted) !important;
    font-size: 0.86rem !important;
    font-weight: 600 !important;
}

[data-testid="stMetricValue"] {
    color: var(--qg-navy) !important;
    font-size: 1.75rem !important;
    font-weight: 750 !important;
    letter-spacing: -0.035em;
}

[data-testid="stMetricDelta"] {
    font-size: 0.8rem;
}

/* Text inputs, number inputs and text areas */
.stTextInput input,
.stNumberInput input,
.stTextArea textarea {
    background: #FFFFFF !important;
    color: var(--qg-text) !important;
    border: 1px solid #CBD5E1 !important;
    border-radius: 8px !important;
    min-height: 42px;
    box-shadow: none !important;
}

.stTextArea textarea {
    min-height: 115px;
}

.stTextInput input:focus,
.stNumberInput input:focus,
.stTextArea textarea:focus {
    border-color: var(--qg-blue) !important;
    box-shadow: 0 0 0 3px rgba(57, 120, 184, 0.13) !important;
}

/* Select boxes */
.stSelectbox div[data-baseweb="select"] > div,
.stMultiSelect div[data-baseweb="select"] > div {
    background: #FFFFFF !important;
    border-color: #CBD5E1 !important;
    border-radius: 8px !important;
    min-height: 42px;
}

/* Form labels */
[data-testid="stWidgetLabel"] p {
    color: #334155 !important;
    font-weight: 600;
    font-size: 0.9rem;
}

/* Buttons */
.stButton button,
.stFormSubmitButton button {
    background: var(--qg-navy);
    color: #FFFFFF !important;
    border: 1px solid var(--qg-navy);
    border-radius: 8px;
    min-height: 42px;
    padding: 0.55rem 1rem;
    font-weight: 650;
    transition: background 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease;
}

.stButton button p,
.stFormSubmitButton button p {
    color: #FFFFFF !important;
    font-weight: 650;
}

.stButton button:hover,
.stFormSubmitButton button:hover {
    background: var(--qg-navy-soft);
    border-color: var(--qg-navy-soft);
    color: #FFFFFF !important;
    box-shadow: 0 3px 9px rgba(20, 36, 58, 0.14);
}

.stButton button:active,
.stFormSubmitButton button:active {
    transform: translateY(1px);
}

.stButton button[kind="primary"],
.stFormSubmitButton button[kind="primary"] {
    background: var(--qg-blue);
    border-color: var(--qg-blue);
}

.stButton button[kind="primary"]:hover,
.stFormSubmitButton button[kind="primary"]:hover {
    background: var(--qg-blue-hover);
    border-color: var(--qg-blue-hover);
}

/* PDF and other download buttons */
[data-testid="stDownloadButton"] button {
    background: var(--qg-navy) !important;
    color: #FFFFFF !important;
    border: 1px solid var(--qg-navy) !important;
    border-radius: 8px !important;
    min-height: 42px;
    padding: 0.55rem 1rem !important;
    font-weight: 650 !important;
}

[data-testid="stDownloadButton"] button p {
    color: #FFFFFF !important;
}

[data-testid="stDownloadButton"] button:hover {
    background: var(--qg-navy-soft) !important;
    border-color: var(--qg-navy-soft) !important;
}

/* Checkboxes and radio controls */
[data-testid="stCheckbox"] label {
    color: var(--qg-text) !important;
}

[data-testid="stCheckbox"] p {
    font-weight: 500;
}

/* Expanders */
[data-testid="stExpander"] {
    background: #FFFFFF;
    border: 1px solid var(--qg-border);
    border-radius: 10px;
    overflow: hidden;
}

[data-testid="stExpander"] summary {
    color: var(--qg-navy);
    font-weight: 600;
}

/* Forms */
[data-testid="stForm"] {
    background: #FFFFFF;
    border: 1px solid var(--qg-border);
    border-radius: 12px;
    padding: 1.15rem;
}

/* Tables */
[data-testid="stTable"],
[data-testid="stDataFrame"] {
    border: 1px solid var(--qg-border);
    border-radius: 9px;
    overflow: hidden;
}

/* Alerts and status messages */
[data-testid="stAlert"] {
    border-radius: 9px;
    border: 1px solid var(--qg-border);
}

/* Dividers */
hr {
    border-color: var(--qg-border) !important;
}

/* Dashboard title classes already used in the app */
.main-title {
    color: var(--qg-navy);
    font-size: 2.35rem;
    line-height: 1.2;
    font-weight: 780;
    letter-spacing: -0.045em;
    margin-bottom: 0.35rem;
}

.subtitle {
    color: var(--qg-muted);
    font-size: 1rem;
    margin-bottom: 1.5rem;
}

/* Keep the page comfortable on smaller screens */
@media (max-width: 768px) {
    [data-testid="stMainBlockContainer"] {
        padding: 1.2rem 1rem 2rem;
    }

    h1 {
        font-size: 1.8rem !important;
    }

    [data-testid="stVerticalBlockBorderWrapper"] {
        padding: 0.8rem;
        border-radius: 10px;
    }

    [data-testid="stMetricValue"] {
        font-size: 1.45rem !important;
    }
}

</style>
""", unsafe_allow_html=True)
# Sidebar
st.sidebar.title("🛡️ QuoteGuard AI")
st.sidebar.caption("Smart Contractor Costing")
st.sidebar.divider()

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Create New Job",
        "Quotations",
        "Workers",
        "Material Catalogue",
        "Settings",
    ]
)

st.sidebar.divider()
st.sidebar.caption("Preventing project underpricing")


# Dashboard
if page == "Dashboard":

    total_jobs, total_quotes, profit_margin, recent_jobs = (
        get_dashboard_data()
    )

    # Get financial performance data
    connection = connect_db()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT
                COALESCE(SUM(selling_price), 0),
                COALESCE(SUM(gross_profit), 0),
                AVG(gross_margin)
            FROM quotes
        """)

        financial_data = cursor.fetchone()

    finally:
        connection.close()

    total_revenue = financial_data[0]
    total_gross_profit = financial_data[1]
    average_margin = financial_data[2]

    # Page heading
    st.markdown(
        '<div class="main-title">Dashboard</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="subtitle">Your business performance at a glance.</div>',
        unsafe_allow_html=True
    )

    st.write("")

    # Main KPI Cards
    st.subheader("Business Overview")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        with st.container(border=True):
            st.metric("Total Jobs", total_jobs)

    with col2:
        with st.container(border=True):
            st.metric("Quotations Generated", total_quotes)

    with col3:
        with st.container(border=True):
            st.metric(
                "Total Quoted Revenue",
                f"{total_revenue:,.2f}"
            )

    with col4:
        with st.container(border=True):
            st.metric(
                "Expected Gross Profit",
                f"{total_gross_profit:,.2f}"
            )

    st.write("")
    st.divider()

    # Profitability Overview
    st.subheader("Profitability Overview")

    col1, col2 = st.columns(2)

    with col1:
        with st.container(border=True):
            margin_columns = st.columns(len(profit_margin))

            for margin_column, (margin_trade, margin_value) in zip(
                margin_columns, profit_margin.items()
            ):
                margin_column.metric(
                    f"{margin_trade.title()} Target Margin",
                    f"{margin_value:.2f}%"
                    if margin_value is not None
                    else "Not Set"
                )

    with col2:
        with st.container(border=True):
            actual_margin_display = (
                f"{average_margin:.2f}%"
                if average_margin is not None
                else "No quotations yet"
            )

            st.metric(
                "Average Actual Gross Margin",
                actual_margin_display
            )

    st.caption(
        "Revenue and gross profit figures are based on generated quotations, "
        "not confirmed customer payments."
    )

    st.divider()

    # Recent Jobs
    st.subheader("Recent Jobs")

    if recent_jobs:

        for job_id, trade, description, created_at, selling_price in recent_jobs:

            price_display = (
                f"{selling_price:,.2f}"
                if selling_price is not None
                else "Not quoted yet"
            )

            with st.container(border=True):

                col1, col2, col3 = st.columns([1, 3, 2])

                with col1:
                    st.write(f"**Job #{job_id}**")

                with col2:
                    st.write(f"**{trade.title()}**")
                    st.write(description or "No description provided.")

                with col3:
                    st.caption("Quoted Price")
                    st.write(f"**{price_display}**")

                st.caption(f"Created: {format_timestamp(created_at)}")

    else:
        st.info("No jobs created yet.")

    st.divider()

    st.caption("QuoteGuard AI | Smart Contractor Costing")


# Create New Job
elif page == "Create New Job":

    st.title("Create New Job")
    st.caption("Build an accurate project cost before preparing your quotation.")

    # After a successful save, show the message and start with a clean form.
    saved_message = st.session_state.pop("job_saved_msg", None)

    if st.session_state.pop("reset_job_form", False):
        for form_key in [k for k in st.session_state if k.startswith("job_")]:
            del st.session_state[form_key]

    if saved_message:
        st.success(saved_message)

    # 1. Job Details
    with st.container(border=True):

        st.subheader("1. Job Details")

        selected_trade = st.selectbox(
            "Select Trade",
            TRADES,
            key="job_trade"
        )

        job_description = st.text_area(
            "Describe the job",
            placeholder="e.g. Install a new bathroom water supply system...",
            key="job_description"
        )

    # 2. Material Selection
    st.write("")

    with st.container(border=True):

        st.subheader("2. Material Selection")
        st.caption(
            "Tick the materials you will use and enter their exact quantities. "
            "Saved unit prices will be applied automatically."
        )

        connection = connect_db()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id, name, unit, unit_price
            FROM items
            WHERE trade = ? AND item_type = 'material'
            ORDER BY name
        """, (selected_trade,))

        materials = cursor.fetchall()
        connection.close()

        selected_materials = []
        material_total = 0.0

        if materials:

            for item_id, name, unit, price in materials:

                col1, col2, col3 = st.columns([3, 2, 2])

                with col1:
                    is_selected = st.checkbox(
                        name,
                        key=f"job_material_{item_id}"
                    )

                with col2:
                    st.caption("Saved unit price")
                    st.write(f"{price:,.2f} / {unit}")

                with col3:
                    if is_selected:
                        quantity = st.number_input(
                            "Quantity",
                            min_value=0.01,
                            value=1.0,
                            step=1.0,
                            key=f"job_quantity_{item_id}"
                        )

                        line_total = quantity * price
                        material_total += line_total

                        selected_materials.append({
                            "item_id": item_id,
                            "name": name,
                            "unit": unit,
                            "quantity": quantity,
                            "unit_price": price,
                            "total": line_total
                        })

        else:
            st.info(
                "No saved materials found for this trade. "
                "Add them in Material Catalogue first."
            )

        st.divider()

        st.metric(
            "Total Material Cost",
            f"{material_total:,.2f}"
        )

        if selected_materials:
            with st.expander("View selected materials"):
                for material in selected_materials:
                    st.write(
                        f"{material['name']} — "
                        f"{material['quantity']:g} {material['unit']} "
                        f"× {material['unit_price']:,.2f} "
                        f"= {material['total']:,.2f}"
                    )

    # 3. Labour
    st.write("")

    with st.container(border=True):

        st.subheader("3. Labour")
        st.caption("Select the workers assigned to this project and enter their working hours.")

        connection = connect_db()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id, name, hourly_rate
            FROM workers
            ORDER BY name
        """)

        workers = cursor.fetchall()
        connection.close()

        selected_workers = []
        labour_total = 0.0

        if workers:

            for worker_id, name, hourly_rate in workers:

                col1, col2 = st.columns([3, 2])

                with col1:
                    is_selected = st.checkbox(
                        f"{name} — {hourly_rate:,.2f} per hour",
                        key=f"job_worker_{worker_id}"
                    )

                with col2:
                    if is_selected:

                        hours = st.number_input(
                            f"Hours worked by {name}",
                            min_value=0.0,
                            value=1.0,
                            step=0.5,
                            key=f"job_hours_{worker_id}"
                        )

                        worker_cost = hours * hourly_rate
                        labour_total += worker_cost

                        selected_workers.append({
                            "worker_id": worker_id,
                            "name": name,
                            "hours": hours,
                            "hourly_rate": hourly_rate,
                            "total": worker_cost
                        })

                        st.caption(f"Labour cost: {worker_cost:,.2f}")

        else:
            st.info("No workers added yet. Add workers in the Workers page first.")

        st.divider()

        st.metric("Total Labour Cost", f"{labour_total:,.2f}")

    # 4. Additional Expenses
    st.write("")

    with st.container(border=True):

        st.subheader("4. Additional Expenses")
        st.caption("Include the other costs involved in completing this project.")

        col1, col2, col3 = st.columns(3)

        with col1:
            equipment_cost = st.number_input(
                "Equipment Usage",
                min_value=0.0,
                value=0.0,
                step=10.0,
                key="job_equipment_cost"
            )

        with col2:
            fuel_cost = st.number_input(
                "Fuel and Travel",
                min_value=0.0,
                value=0.0,
                step=10.0,
                key="job_fuel_cost"
            )

        with col3:
            other_expenses = st.number_input(
                "Other Expenses",
                min_value=0.0,
                value=0.0,
                step=10.0,
                key="job_other_expenses"
            )

        additional_costs = (
            equipment_cost + fuel_cost + other_expenses
        )

        st.divider()

        st.metric(
            "Total Additional Expenses",
            f"{additional_costs:,.2f}"
        )

    # 5. Complete Cost Summary
    total_job_cost = (
        material_total + labour_total + additional_costs
    )

    st.write("")

    with st.container(border=True):

        st.subheader("5. Job Cost Summary")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Materials", f"{material_total:,.2f}")

        with col2:
            st.metric("Labour", f"{labour_total:,.2f}")

        with col3:
            st.metric("Other Expenses", f"{additional_costs:,.2f}")

        st.divider()

        st.markdown("### Total Project Cost")

        st.title(f"{total_job_cost:,.2f}")

        st.caption("This is your internal project cost, before applying your target gross margin.")

        st.divider()

        if st.button(
            "Save Job",
            type="primary",
            use_container_width=True
        ):

            if not job_description.strip():

                st.error("Please enter a job description.")

            else:

                try:
                    saved_job_id = save_job(
                        trade=selected_trade,
                        description=job_description,
                        selected_materials=selected_materials,
                        selected_workers=selected_workers,
                        equipment_cost=equipment_cost,
                        fuel_cost=fuel_cost,
                        other_expenses=other_expenses
                    )

                    st.session_state["job_saved_msg"] = (
                        f"Job #{saved_job_id} saved successfully! "
                        "Go to Quotations to generate its quotation."
                    )
                    st.session_state["reset_job_form"] = True
                    st.rerun()

                except Exception as e:
                    st.error(f"Error saving job: {e}")


elif page == "Material Catalogue":

    st.title("Material Catalogue")
    st.caption("Manage your saved material prices for each trade.")

    # Select contractor trade
    selected_trade = st.selectbox(
        "Select Trade",
        TRADES
    )

    # Retrieve saved materials
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name, unit, unit_price
        FROM items
        WHERE trade = ? AND item_type = 'material'
        ORDER BY name
    """, (selected_trade,))

    materials = cursor.fetchall()
    connection.close()

    st.divider()

    # Material summary
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader(f"{selected_trade.title()} Materials")
        st.caption("Your saved materials and their current unit prices.")

    with col2:
        st.metric("Saved Materials", len(materials))

    # Display saved materials
    if materials:

        for item_id, name, unit, price in materials:

            with st.container(border=True):

                col1, col2, col3 = st.columns([3, 2, 1])

                with col1:
                    st.write(f"**{name}**")
                    st.caption(f"Price per {unit}")

                with col2:
                    st.write("Unit Price")
                    st.write(f"**{price:,.2f}**")

                with col3:
                    if st.button(
                        "Edit",
                        key=f"edit_material_{item_id}",
                        use_container_width=True
                    ):
                        st.session_state["editing_material"] = item_id

                # Price editing section
                if st.session_state.get("editing_material") == item_id:

                    with st.form(key=f"price_form_{item_id}"):

                        st.write(f"Update price for {name}")

                        new_price = st.number_input(
                            "New unit price",
                            min_value=0.0,
                            value=float(price),
                            step=1.0
                        )

                        save_price = st.form_submit_button(
                            "Save New Price",
                            use_container_width=True
                        )

                        if save_price:

                            connection = connect_db()
                            cursor = connection.cursor()

                            cursor.execute("""
                                UPDATE items
                                SET unit_price = ?
                                WHERE id = ?
                            """, (new_price, item_id))

                            connection.commit()
                            connection.close()

                            del st.session_state["editing_material"]

                            st.success("Material price updated!")
                            st.rerun()

    else:
        st.info("No materials found for this trade.")

    # Add custom material
    st.divider()

    with st.container(border=True):

        st.subheader("Add Custom Material")
        st.caption(
            "Add materials that are not already included "
            "in your standard catalogue."
        )

        with st.form("add_material_form"):

            material_name = st.text_input(
                "Material name",
                placeholder="e.g. Stainless Steel Pipe"
            )

            col1, col2 = st.columns(2)

            with col1:
                material_unit = st.selectbox(
                    "Measurement unit",
                    [
                        "piece",
                        "metre",
                        "foot",
                        "roll",
                        "pack",
                        "box",
                        "litre",
                        "kg",
                        "other"
                    ]
                )

                custom_unit = ""

                if material_unit == "other":
                    custom_unit = st.text_input("Enter your unit")

            with col2:
                material_price = st.number_input(
                    "Unit price",
                    min_value=0.0,
                    value=0.0,
                    step=1.0
                )

            add_material = st.form_submit_button(
                "Add Material",
                use_container_width=True
            )

            if add_material:

                final_unit = (
                    custom_unit.strip()
                    if material_unit == "other"
                    else material_unit
                )

                if not material_name.strip():
                    st.error("Please enter a material name.")

                elif not final_unit:
                    st.error("Please enter a measurement unit.")

                else:

                    connection = connect_db()
                    cursor = connection.cursor()

                    cursor.execute("""
                        SELECT id FROM items
                        WHERE trade = ?
                        AND name = ?
                        AND item_type = 'material'
                    """, (
                        selected_trade,
                        material_name.strip()
                    ))

                    existing = cursor.fetchone()

                    if existing:
                        st.error(
                            "This material already exists. "
                            "Use Edit to update its price."
                        )

                    else:
                        cursor.execute("""
                            INSERT INTO items (
                                trade, name, item_type, unit, unit_price
                            )
                            VALUES (?, ?, 'material', ?, ?)
                        """, (
                            selected_trade,
                            material_name.strip(),
                            final_unit,
                            material_price
                        ))

                        connection.commit()
                        st.success("New material added successfully!")

                    connection.close()

                    if not existing:
                        st.rerun()


elif page == "Workers":

    st.title("Worker Management")
    st.caption("Manage your workers and their hourly labour rates.")

    # Add a new worker
    st.subheader("Add New Worker")

    with st.form("add_worker_form"):

        worker_name = st.text_input(
            "Worker Name",
            placeholder="e.g. Ahmed"
        )

        hourly_rate = st.number_input(
            "Hourly Labour Rate",
            min_value=0.0,
            value=0.0,
            step=1.0
        )

        add_worker_button = st.form_submit_button(
            "Add Worker",
            use_container_width=True
        )

        if add_worker_button:

            if not worker_name.strip():
                st.error("Please enter the worker's name.")

            elif hourly_rate <= 0:
                st.error("Hourly rate must be greater than zero.")

            else:
                connection = connect_db()
                cursor = connection.cursor()

                cursor.execute("""
                    INSERT INTO workers (name, hourly_rate)
                    VALUES (?, ?)
                """, (worker_name.strip(), hourly_rate))

                connection.commit()
                connection.close()

                st.success("Worker added successfully!")
                st.rerun()

    st.divider()

    # Display saved workers
    st.subheader("Saved Workers")

    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name, hourly_rate
        FROM workers
        ORDER BY name
    """)

    workers = cursor.fetchall()
    connection.close()

    st.metric("Total Workers", len(workers))

    if workers:

        for worker_id, name, rate in workers:

            with st.container(border=True):

                col1, col2, col3 = st.columns([3, 2, 2])

                with col1:
                    st.write(f"**{name}**")

                with col2:
                    st.caption("Hourly Rate")
                    st.write(f"**{rate:,.2f}**")

                with col3:
                    if st.button(
                        "Edit Rate",
                        key=f"edit_worker_{worker_id}"
                    ):
                        st.session_state["editing_worker"] = worker_id

                if st.session_state.get("editing_worker") == worker_id:

                    with st.form(key=f"worker_rate_form_{worker_id}"):

                        new_rate = st.number_input(
                            "New Hourly Rate",
                            min_value=0.0,
                            value=float(rate),
                            step=1.0
                        )

                        save_rate = st.form_submit_button(
                            "Save New Rate"
                        )

                        if save_rate:

                            if new_rate <= 0:
                                st.error("Hourly rate must be greater than zero.")

                            else:
                                connection = connect_db()
                                cursor = connection.cursor()

                                cursor.execute("""
                                    UPDATE workers
                                    SET hourly_rate = ?
                                    WHERE id = ?
                                """, (new_rate, worker_id))

                                connection.commit()
                                connection.close()

                                del st.session_state["editing_worker"]

                                st.success("Hourly rate updated!")
                                st.rerun()

    else:
        st.info("No workers added yet. Add your first worker above.")
       
       
       
elif page == "Quotations":

    st.title("Customer Quotations")
    st.caption("View and manage your generated project quotations.")

    # Message left by the previous run (a rerun would otherwise erase it)
    flash = st.session_state.pop("quote_flash", None)

    if flash:
        flash_kind, flash_text = flash

        if flash_kind == "success":
            st.success(flash_text)
        else:
            st.warning(flash_text)

    st.subheader("Generate New Quotation")

    connection = connect_db()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT id, trade, description
            FROM jobs
            ORDER BY id DESC
        """)
        available_jobs = cursor.fetchall()

        cursor.execute("SELECT job_id FROM quotes")
        quoted_job_ids = [row[0] for row in cursor.fetchall()]

    finally:
        connection.close()

    unquoted_jobs = [
        job for job in available_jobs
        if job[0] not in quoted_job_ids
    ]

    if unquoted_jobs:

        job_options = {}

        for job in unquoted_jobs:
            short_description = (job[2] or "No description").strip()

            if len(short_description) > 60:
                short_description = short_description[:57] + "..."

            job_options[
                f"Job #{job[0]} - {job[1].title()} - {short_description}"
            ] = job[0]

        selected_job_label = st.selectbox(
            "Select a job",
            options=list(job_options.keys())
        )

        st.divider()
        st.subheader("Customer Details")

        company = st.text_input("Your business name")
        client = st.text_input("Customer name")
        client_address = st.text_input("Customer address (optional)")
        contact = st.text_input("Business contact details (optional)")
        validity = st.text_input("Quotation validity", value="14 days")

        if st.button("Generate Quotation and PDF", type="primary"):

            if not company.strip() or not client.strip():
                st.error("Please enter your business name and customer name.")

            else:
                selected_job_id = job_options[selected_job_label]

                try:
                    new_quote = generate_quote(selected_job_id)

                except Exception as e:
                    st.error(f"Could not generate the quotation: {e}")

                else:
                    quote_number = f"QG-{new_quote['quote_id']:04d}"

                    try:
                        generate_pdf(
                            job_id=selected_job_id,
                            company=company.strip(),
                            client=client.strip(),
                            client_address=client_address.strip(),
                            contact=contact.strip(),
                            validity=validity.strip()
                        )

                    except Exception as e:
                        st.session_state["quote_flash"] = (
                            "warning",
                            f"Quotation {quote_number} was saved, but its PDF "
                            f"could not be created: {e}. Use \"Regenerate PDF\" "
                            "on the quotation below to try again."
                        )

                    else:
                        st.session_state["quote_flash"] = (
                            "success",
                            f"Quotation {quote_number} and its PDF were "
                            "generated successfully."
                        )

                    st.rerun()

    else:
        st.info("All saved jobs already have quotations, or no jobs have been saved yet.")

    st.divider()

    connection = connect_db()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT
                q.id,
                q.job_id,
                j.trade,
                j.description,
                q.selling_price,
                q.created_at
            FROM quotes q
            JOIN jobs j ON q.job_id = j.id
            ORDER BY q.id DESC
        """)

        quotations = cursor.fetchall()

    finally:
        connection.close()

    if quotations:

        st.metric("Total Quotations", len(quotations))

        for quote in quotations:

            quote_id, job_id, trade, description, price, created_at = quote

            with st.container(border=True):

                col1, col2, col3 = st.columns([2, 3, 2])

                with col1:
                    st.subheader(f"QG-{quote_id:04d}")
                    st.caption(f"Job #{job_id}")

                with col2:
                    st.write(f"**{trade.title()}**")
                    st.write(description or "No description provided.")
                    st.caption(f"Created: {format_timestamp(created_at)}")

                with col3:
                    st.metric("Customer Price", f"{price:,.2f}")

                pdf_path = pdf_path_for_job(job_id)

                if os.path.exists(pdf_path):

                    with open(pdf_path, "rb") as pdf_file:
                        pdf_data = pdf_file.read()

                    st.download_button(
                        label="Download PDF Quotation",
                        data=pdf_data,
                        file_name=f"quotation_job_{job_id}.pdf",
                        mime="application/pdf",
                        key=f"download_{quote_id}"
                    )

                else:
                    st.warning("PDF not generated yet for this quotation.")

                saved_details = get_quote_details(job_id) or {}

                with st.expander("Regenerate PDF"):

                    st.caption(
                        "Rebuilds the document with these details. "
                        "The price does not change."
                    )

                    regen_company = st.text_input(
                        "Your business name",
                        value=saved_details.get("company") or "",
                        key=f"regen_company_{quote_id}"
                    )
                    regen_client = st.text_input(
                        "Customer name",
                        value=saved_details.get("client") or "",
                        key=f"regen_client_{quote_id}"
                    )
                    regen_address = st.text_input(
                        "Customer address (optional)",
                        value=saved_details.get("client_address") or "",
                        key=f"regen_address_{quote_id}"
                    )
                    regen_contact = st.text_input(
                        "Business contact details (optional)",
                        value=saved_details.get("contact") or "",
                        key=f"regen_contact_{quote_id}"
                    )
                    regen_validity = st.text_input(
                        "Quotation validity",
                        value=saved_details.get("validity") or "14 days",
                        key=f"regen_validity_{quote_id}"
                    )

                    if st.button("Regenerate PDF", key=f"regen_button_{quote_id}"):

                        if not regen_company.strip() or not regen_client.strip():
                            st.error("Please enter your business name and customer name.")

                        else:
                            try:
                                generate_pdf(
                                    job_id=job_id,
                                    company=regen_company.strip(),
                                    client=regen_client.strip(),
                                    client_address=regen_address.strip(),
                                    contact=regen_contact.strip(),
                                    validity=regen_validity.strip()
                                )

                            except Exception as e:
                                st.error(f"Could not create the PDF: {e}")

                            else:
                                st.session_state["quote_flash"] = (
                                    "success",
                                    f"The PDF for QG-{quote_id:04d} was regenerated."
                                )
                                st.rerun()

    else:
        st.info("No quotations have been generated yet.")


elif page == "Settings":

    render_settings_page()