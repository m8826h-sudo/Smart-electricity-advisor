import calendar

import streamlit as st

from modules.appliance_analyzer import ApplianceAnalyzer
from modules.bill_image_reader import render_image_reader_page
from modules.bill_manager import BillManager
from modules.bill_predictor import BillPredictor
from modules.bill_qr_scanner import BillQRScanner
from modules.consumption_analyzer import ConsumptionAnalyzer
from modules.energy_advisor import EnergyAdvisor

st.set_page_config(page_title="Smart Electricity Advisor", page_icon="⚡", layout="wide")

st.markdown("""
<style>
.stApp {background: radial-gradient(ellipse at 80% 72%, rgba(0,224,230,.19), transparent 30%),
    radial-gradient(ellipse at 70% 10%, rgba(0,104,160,.17), transparent 35%),
    linear-gradient(115deg,#03172C 0%,#042744 54%,#031A32 100%); color:#F4FAFF;}
.main .block-container {max-width:1500px; padding:2.2rem 2rem 2.5rem;}
[data-testid="stSidebar"] {background:linear-gradient(180deg,#031A31,#052B48 72%,#03182C);
    border-right:2px solid rgba(0,220,232,.42); min-width:315px;}
[data-testid="stSidebar"] [role="radiogroup"] {gap:7px;}
[data-testid="stSidebar"] [role="radiogroup"] label {background:linear-gradient(105deg,#123650,#0B2B46);
    border:1px solid #174761; border-radius:13px; padding:11px 13px; min-height:48px;}
[data-testid="stSidebar"] [role="radiogroup"] label:hover {border-color:#08E0E8; background:#10425E;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background:linear-gradient(100deg,#09D7E0,#00AFC2); border-color:#53F7F2;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {color:#05263E !important; font-weight:800;}
.stApp h1,.stApp h2,.stApp h3 {color:#F4FAFF !important; font-weight:800 !important;}
.stApp p,.stApp label,.stApp [data-testid="stCaptionContainer"] {color:#B9CDE0;}
.stButton > button,.stFormSubmitButton > button {background:linear-gradient(100deg,#08DDE5,#00AFC2);
    color:#03233B !important; border:1px solid #52F7F1; border-radius:11px; padding:10px 20px; font-weight:800;}
.stButton > button p,.stFormSubmitButton > button p {color:#03233B !important;}
.stTextInput input,.stNumberInput input,.stDateInput input,.stTextArea textarea,
.stSelectbox div[data-baseweb="select"] {background:#082B49 !important; color:#F4FBFF !important;
    border:1px solid #1C5876 !important; border-radius:9px !important;}
[data-testid="stMetric"] {background:linear-gradient(145deg,#0A3554,#082945);
    border:1px solid rgba(0,221,230,.32); padding:18px; border-radius:15px;}
[data-testid="stMetricLabel"] p {color:#BBD4E7 !important;}
[data-testid="stMetricValue"] {color:#08E0E8 !important; font-weight:800;}
[data-testid="stExpander"],[data-testid="stForm"],[data-testid="stAlert"] {
    background:#082B49; border:1px solid #17617B; border-radius:13px;}
hr {border-color:#17617B !important;}
footer {visibility:hidden;}
</style>
""", unsafe_allow_html=True)

manager = BillManager()
analyzer = ApplianceAnalyzer()
consumption = ConsumptionAnalyzer()
predictor = BillPredictor()
advisor = EnergyAdvisor()

st.sidebar.markdown(
    "<div style='text-align:center;padding:8px 4px 18px;'>"
    "<div style='font-size:61px;'>💡</div>"
    "<div style='font-size:25px;font-weight:850;color:#F3FAFF;'>Smart Electricity</div>"
    "<div style='font-size:25px;font-weight:850;color:#08DDE5;'>Advisor</div></div>",
    unsafe_allow_html=True)

navigation = {
    "▥   Bill Management": "Bill Management",
    "⚙   Appliance Analyzer": "Appliance Analyzer",
    "◷   Consumption Analysis": "Consumption Analysis",
    "▦   Next Bill Prediction": "Next Bill Prediction",
    "❧   Energy Saving Advisor": "Energy Saving Advisor",
    "▦   Smart Bill QR Scanner": "Smart Bill QR Scanner",
    "▧   Smart Bill Image Reader": "Smart Bill Image Reader"
}
page = navigation[st.sidebar.radio("Select a page", list(navigation))]

if page == "Smart Bill Image Reader":
    render_image_reader_page(manager)

elif page == "Smart Bill QR Scanner":
    st.header("Smart Electricity Bill QR Scanner")
    st.info("Keep the QR code in focus, show all four corners and avoid glare or shadows.")
    upload_col, camera_col = st.columns(2)
    with upload_col:
        bill_file = st.file_uploader("Upload electricity bill image or PDF",
                                     type=["jpg", "jpeg", "png", "pdf"], key="bill_qr_upload")
    with camera_col:
        camera_bill = st.camera_input("Or take a photograph of your bill", key="bill_qr_camera")

    selected = camera_bill if camera_bill is not None else bill_file
    if selected is None:
        st.caption("Upload or capture a bill to see the preview and scan button.")
    else:
        file_bytes = selected.getvalue()
        is_pdf = camera_bill is None and bill_file.name.lower().endswith(".pdf")
        st.subheader("Bill Preview")
        if is_pdf:
            st.info("PDF uploaded. Click the button below to scan it.")
        else:
            st.image(file_bytes, caption="Uploaded electricity bill", use_container_width=True)

        if st.button("Scan QR Codes", type="primary"):
            scanner = BillQRScanner()
            try:
                with st.spinner("Searching for QR codes..."):
                    results = (scanner.decode_pdf(file_bytes) if is_pdf
                               else scanner.decode_qr(file_bytes))
            except Exception as error:
                results = []
                st.error(f"Unable to process this file: {error}")

            if results:
                st.success(f"Successfully decoded {len(results)} QR code(s).")
                for index, qr_text in enumerate(results, start=1):
                    with st.expander(f"QR Code {index}", expanded=True):
                        st.text_area("Decoded QR information", value=qr_text,
                                     height=300, key=f"qr_{index}")
            else:
                st.warning("No QR code could be decoded. Try a clearer image or PDF.")

elif page == "Bill Management":
    st.header("Add Previous Electricity Bill")
    with st.form("bill_form"):
        billing_date = st.date_input("Select Billing Month")
        units = st.number_input("Electricity Units Consumed", min_value=0.01, step=1.0)
        amount = st.number_input("Actual Bill Amount (PKR)", min_value=0.0, step=100.0)
        if st.form_submit_button("Save Bill"):
            try:
                manager.add_bill(billing_date.strftime("%Y-%m"), units, amount)
                st.success("Bill saved successfully!")
            except ValueError as error:
                st.error(str(error))

    st.divider()
    st.header("Previous Bill History")
    bills = manager.get_bills()
    if bills.empty:
        st.info("Add your first electricity bill.")
    else:
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Bills", len(bills))
        col2.metric("Total Units", f"{bills['units'].sum():,.2f}")
        col3.metric("Total Amount", f"Rs. {bills['amount'].sum():,.2f}")
        st.dataframe(bills, use_container_width=True, hide_index=True)

        options = dict(zip(bills["id"], bills["billing_month"]))
        selected_id = st.selectbox("Select bill to delete", list(options),
                                   format_func=lambda x: f"{options[x]} (ID: {x})")
        if st.button("Delete Selected Bill"):
            manager.delete_bill(selected_id)
            st.rerun()

elif page == "Appliance Analyzer":
    st.header("Appliance Consumption Analyzer")
    bills = manager.get_bills()
    if bills.empty:
        st.warning("Please add an electricity bill before adding appliances.")
    else:
        bill_units = dict(zip(bills["billing_month"], bills["units"]))
        month = st.selectbox("Select billing month", list(bill_units))

        st.subheader("Add Household Appliance")
        name = st.selectbox("Select Appliance", [
            "Air Conditioner", "Fan", "Refrigerator", "Washing Machine", "Electric Iron",
            "Water Heater", "Television", "Lights", "Other"])
        with st.form("appliance_form"):
            custom = st.text_input("Enter Appliance Name") if name == "Other" else name
            quantity = st.number_input("Number of Appliances", min_value=1, step=1)
            wattage = st.number_input("Power Rating (Watts)", min_value=1.0, step=50.0)
            hours = st.number_input("Operating Hours Per Day", min_value=0.1,
                                    max_value=24.0, value=1.0, step=0.5)
            days = st.number_input("Number of Days Used in This Month",
                                   min_value=1, max_value=31, value=30, step=1)
            if st.form_submit_button("Add Appliance"):
                if not custom.strip():
                    st.error("Please enter an appliance name.")
                else:
                    try:
                        analyzer.add_appliance(month, custom.strip(), quantity,
                                               wattage, hours, days)
                        st.success("Appliance added successfully!")
                    except ValueError as error:
                        st.error(str(error))

        st.divider()
        st.subheader("Appliance Consumption Report")
        appliances = analyzer.get_appliances(month)
        if appliances.empty:
            st.info("No appliances added for this billing month yet.")
        else:
            actual = bill_units[month]
            total = appliances["units"].sum()
            year, month_number = map(int, month.split("-"))
            daily = total / calendar.monthrange(year, month_number)[1]
            col1, col2, col3 = st.columns(3)
            col1.metric("Estimated Appliance Units", f"{total:.2f}")
            col2.metric("Actual Bill Units", f"{actual:.2f}")
            col3.metric("Average Daily Appliance Units", f"{daily:.2f}")
            st.dataframe(appliances, use_container_width=True, hide_index=True)

            st.subheader("Appliance-wise Consumption")
            st.bar_chart(appliances.set_index("appliance_name")["units"])

            st.subheader("Comparison with Actual Bill")
            if actual >= total:
                st.info(f"{actual - total:.2f} units are not yet allocated to appliances.")
            else:
                st.warning(f"Your estimates exceed the bill by {total - actual:.2f} units.")

            options = dict(zip(appliances["id"], appliances["appliance_name"]))
            selected_id = st.selectbox("Select appliance to delete", list(options),
                                       format_func=lambda x: f"{options[x]} (ID: {x})")
            if st.button("Delete Selected Appliance"):
                analyzer.delete_appliance(int(selected_id))
                st.rerun()

elif page == "Consumption Analysis":
    st.header("Electricity Consumption Analysis")
    bills = manager.get_bills()
    if bills.empty:
        st.warning("Please add electricity bills first.")
    else:
        data = consumption.prepare_data(bills)
        st.subheader("Consumption Overview")
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Units", f"{data['units'].sum():.2f}")
        col2.metric("Average Monthly Units", f"{consumption.get_average_consumption(data):.2f}")
        col3.metric("Average Daily Units", f"{data['daily_average'].mean():.2f}")

        table = data.copy()
        table["billing_month"] = table["billing_month"].dt.strftime("%Y-%m")
        st.subheader("Monthly Electricity Consumption")
        st.bar_chart(table.set_index("billing_month")["units"])
        st.subheader("Daily Average Consumption")
        st.line_chart(table.set_index("billing_month")["daily_average"])

        st.subheader("Month-to-Month Comparison")
        if len(data) < 2:
            st.info("Add at least two monthly bills to compare consumption.")
        else:
            latest = data.iloc[-1]
            change = latest["unit_change"]
            st.metric("Latest Month Consumption", f"{latest['units']:.2f} units",
                      delta=f"{latest['percentage_change']:.2f}%", delta_color="inverse")
            if change > 0:
                st.warning(f"Consumption increased by {change:.2f} units from the previous saved bill.")
            elif change < 0:
                st.success(f"Consumption decreased by {-change:.2f} units from the previous saved bill.")
            else:
                st.info("Your consumption remained unchanged.")

        st.subheader("Highest Consumption Month")
        highest = consumption.get_highest_month(data)
        col1, col2 = st.columns(2)
        col1.metric("Highest Consumption", f"{highest['units']:.2f} units")
        col2.metric("Month", highest["billing_month"].strftime("%B %Y"))

        st.subheader("Complete Consumption Report")
        st.dataframe(table[["billing_month", "units", "amount", "days", "daily_average"]],
                     use_container_width=True, hide_index=True)

elif page == "Next Bill Prediction":
    st.header("AI-Based Next Bill Prediction")
    bills = manager.get_bills()
    if len(bills) < 3:
        st.warning("Please add at least 3 previous monthly bills to generate a prediction.")
    else:
        result = predictor.predict_next_bill(bills)
        col1, col2 = st.columns(2)
        col1.metric("Predicted Electricity Units", f"{result['predicted_units']:.2f} units")
        col2.metric("Estimated Electricity Bill", f"Rs. {result['estimated_amount']:,.2f}")
        st.success(f"Your predicted billing month is {result['next_month']}.")

        st.subheader("Historical Consumption and Prediction")
        chart = bills[["billing_month", "units"]].copy()
        chart.loc[len(chart)] = [result["next_month"], result["predicted_units"]]
        st.line_chart(chart.set_index("billing_month")["units"])
        st.write(f"Recent average cost per unit: Rs. {result['average_rate']:.2f}")
        st.info("Actual bills may differ because tariffs, taxes and fuel adjustments can change.")

elif page == "Energy Saving Advisor":
    st.header("Smart Energy Saving Advisor")
    bills = manager.get_bills()
    if bills.empty:
        st.warning("Please add your electricity bills first.")
    else:
        month = st.selectbox("Select Billing Month", list(bills["billing_month"]))
        appliances = analyzer.get_appliances(month)
        if appliances.empty:
            st.warning("Please add appliances in the Appliance Analyzer first.")
        else:
            recommendations = advisor.generate_recommendations(appliances)
            savings = advisor.calculate_total_savings(recommendations)
            col1, col2 = st.columns(2)
            col1.metric("Total Appliance Units", f"{appliances['units'].sum():.2f}")
            col2.metric("Potential Units to Save", f"{savings:.2f}")
            st.caption("Savings are estimates based on the suggested reduction in operating hours.")

            st.subheader("Your Personalized Recommendations")
            for item in recommendations:
                with st.expander(f"{item['appliance']} - {item['monthly_units']:.2f} units"):
                    st.write(item["advice"])
                    st.metric("Estimated Potential Monthly Savings",
                              f"{item['potential_saving']:.2f} units")

            st.subheader("Highest Electricity Consumers")
            chart = appliances.sort_values("units", ascending=False)
            st.bar_chart(chart.set_index("appliance_name")["units"])