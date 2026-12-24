import hashlib
import os
import re
from collections import Counter
from datetime import datetime
from io import BytesIO

import cv2
import numpy as np
import pytesseract
import streamlit as st
from PIL import Image, ImageOps

NOT_FOUND = "Not detected"
TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
KEY_FIELDS = ["Reference Number", "Billing Month", "Due Date", "Payable Within Due Date",
              "Late Payment Surcharge", "Payable After Due Date",
              "Payable After Second Date"]
MONTHS = "JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC"
DATE = rf"(\d{{1,2}})[\s-]*({MONTHS})[A-Z]*[\s-]*(\d{{2}})(?!\d)"
# Line under the barcode: month - reference - amount - due date - amount
BARCODE = (rf"((?:{MONTHS}) ?\d\d)\W+(\d\d ?\d{{5}} ?\d{{7}})\D{{0,6}}?(\d{{9}})"
           rf"\W+(\d\d ?(?:{MONTHS}) ?\d\d)\W+(\d{{9}})")
CHARGES = {
    "Total Electricity Charges": r"TOTAL ELECTRICITY",
    "Subsidy": r"SUBSID",
    "Net Electricity Charges": r"NET ELECTRICITY",
    "Taxes": r"^\W*TAXES",
    "Current Bill": r"CURRENT BILL",
    "Total Bill": r"GRAND TOTAL",
    "Arrears": r"ARREAR",
    "FPA": r"TOTAL F\w*",
}


class BillImageReader:
    """Reader made for the layout of the IESCO consumer bill."""

    def __init__(self):
        if os.path.exists(TESSERACT):
            pytesseract.pytesseract.tesseract_cmd = TESSERACT
        self.status = {}

    @staticmethod
    def _ocr(image, box, psm):
        """OCR one part of the bill. box = left, top, right, bottom (0 to 1)."""
        h, w = image.shape
        left, top, right, bottom = box
        part = image[int(h * top):int(h * bottom), int(w * left):int(w * right)]
        scale = 2800 / w
        part = cv2.resize(part, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        return pytesseract.image_to_string(part, config=f"--oem 3 --psm {psm}").upper()

    def extract_text(self, image_bytes):
        try:
            image = ImageOps.exif_transpose(Image.open(BytesIO(image_bytes))).convert("RGB")
        except Exception as error:
            raise ValueError("The uploaded file is not a readable image.") from error
        # Red channel: the yellow background turns white, black print stays dark.
        red = np.array(image)[:, :, 0]
        areas = {"BOTTOM": (0, .83, 1, 1), "TOP RIGHT": (.69, .1, 1, .56),
                 "TOP": (0, .1, .7, .42), "CHARGES LEFT": (0, .42, .39, .55),
                 "CHARGES RIGHT": (.38, .42, .7, .55)}
        self.parts = {name: [self._ocr(red, box, psm) for psm in (6, 11)]
                      for name, box in areas.items()}
        return "\n".join(f"--- {name} ---\n{texts[0]}" for name, texts in self.parts.items())

    def extract_fields(self, text):
        found = {}

        def add(name, value):
            found.setdefault(name, []).append(value)

        def date(match):
            return " ".join(match)

        summary = self.parts["BOTTOM"] + self.parts["TOP RIGHT"]
        money = set()  # every amount seen in the summary areas
        for part in summary:
            for line in part.splitlines():
                bar = re.search(BARCODE, line)
                if bar:
                    month, reference, within, due, later = bar.groups()
                    add("Billing Month", f"{month[:3]} {month[-2:]}")
                    add("Reference Number", reference.replace(" ", ""))
                    add("Payable Within Due Date", int(within))
                    add("Payable After Due Date", int(later))
                    add("Due Date", date(re.search(DATE, due).groups()))

            for month in re.findall(rf"(?<![\dA-Z] )\b({MONTHS}) (\d\d)\b", part):
                add("Billing Month", " ".join(month))
            # The due date is the date written with spaces (11 NOV 26).
            for day in re.findall(rf"\b(\d\d) ({MONTHS}) (\d\d)\b", part):
                if "READING" not in part or day != min(re.findall(rf"\b(\d\d) ({MONTHS}) (\d\d)\b", part)):
                    add("Due Date", date(day))
            for ref in re.findall(r"\b\d{14}\b", part):
                add("Reference Number", ref)
            for number in re.findall(r"(?<![\d,.-])(\d,\d{3}|\d{2,6})(?![\d,.-])", part):
                money.add(int(number.replace(",", "")))

        def best(name):
            return Counter(found[name]).most_common(1)[0] if name in found else (None, 0)

        within, within_votes = best("Payable Within Due Date")
        later, later_votes = best("Payable After Due Date")
        if within is None:
            # No barcode line: find two amounts whose difference is also printed.
            pairs = [(a, b) for a in money for b in money
                     if a >= 100 and a < b <= a * 1.3 and b - a in money]
            if pairs:
                within, later = min(pairs)

        fields = {name: NOT_FOUND for name in KEY_FIELDS}
        self.status = {name: "Please check" for name in KEY_FIELDS}
        for name in ("Reference Number", "Billing Month", "Due Date"):
            value, votes = best(name)
            if value:
                fields[name] = value
                if votes >= 2:
                    self.status[name] = "Read consistently"

        if within:
            fields["Payable Within Due Date"] = f"{within:,}"
            if within_votes >= 2 or within in money:
                self.status["Payable Within Due Date"] = "Read consistently"
        if within and later and later > within:
            extra = later - within
            fields["Payable After Due Date"] = f"{later:,}"
            fields["Late Payment Surcharge"] = str(extra)
            if extra in money:
                for name in ("Payable Within Due Date", "Late Payment Surcharge",
                             "Payable After Due Date"):
                    self.status[name] = "Totals add up"
            # The second late amount has double the surcharge (within rounding).
            second = [m for m in money if later < m and abs((m - within) - 2 * extra) <= 2]
            if second:
                fields["Payable After Second Date"] = f"{min(second):,}"
                if min(second) - within in money:
                    self.status["Payable After Second Date"] = "Totals add up"

        fields.update(self._meter_and_charges())

        top = "\n".join(self.parts["TOP"])
        reference = re.search(r"\b\d\d ?\d{5} ?\d{7}\b", top + "\n" + "\n".join(summary))
        if reference and fields["Reference Number"] == NOT_FOUND:
            fields["Reference Number"] = reference.group(0).replace(" ", "")
            if reference.group(0) in "\n".join(summary):
                self.status["Reference Number"] = "Read consistently"
        for name, pattern in (("Feeder", r"\b\d{6} ([A-Z]+(?: [A-Z]+)*)"),
                              ("Tariff", r"\b([A-E]-\d[A-Z]?\(\d\d\))"),
                              ("Tariff Category", r"\b(DOMESTIC|COMMERCIAL|INDUSTRIAL)\b")):
            match = re.search(pattern, top)
            if match:
                fields[name] = match.group(1)

        # Reading and issue dates sit above the due date in the top-right box.
        for part in self.parts["TOP RIGHT"]:
            dates = re.findall(rf"\b(\d\d ({MONTHS}) \d\d)\b", part)
            if len(dates) >= 3:
                fields["Reading Date"], fields["Issue Date"] = dates[0][0], dates[1][0]
                break

        charges = "\n".join(self.parts["CHARGES LEFT"] + self.parts["CHARGES RIGHT"])
        if within and re.search(rf"\b{within}\b", charges):
            fields.setdefault("Total Bill", str(within))
        return fields

    def _meter_and_charges(self):
        fields = {}
        for part in self.parts["TOP"]:
            meter = re.search(r"(\d+\.\d\d)\D+?(\d+\.\d\d)\D+?(\d{1,5})\b", part)
            if meter:
                previous, present, units = meter.groups()
                # Only accept the units if they agree with the two readings.
                if abs(float(present) - float(previous) - int(units)) <= 1:
                    fields.update({"Previous Reading": previous,
                                   "Current Reading": present, "Units Consumed": units})
            consumer = re.search(r"\b(\d{10})\b", part)
            if consumer:
                fields["Consumer ID"] = consumer.group(1)

        for part in self.parts["CHARGES LEFT"] + self.parts["CHARGES RIGHT"]:
            for line in part.splitlines():
                for name, label in CHARGES.items():
                    match = re.search(label, line)
                    if match and name not in fields:
                        numbers = re.findall(r"\d[\d,]*(?:\.\d+)?", line[match.end():])
                        if numbers:
                            fields[name] = numbers[-1]
        return fields


@st.cache_data(show_spinner=False)
def read_bill(image_bytes):
    reader = BillImageReader()
    text = reader.extract_text(image_bytes)
    return text, reader.extract_fields(text), reader.status


def to_month(value):
    """'DEC 26' -> '2026-12'. Returns '' if unreadable."""
    match = re.match(r"([A-Z]{3})[A-Z]*[\s\-/]*(\d{4}|\d{2})$", str(value).upper())
    if not match:
        return ""
    try:
        month = datetime.strptime(match.group(1), "%b").month
    except ValueError:
        return ""
    year = int(match.group(2))
    return f"{year + 2000 if year < 100 else year}-{month:02d}"


def to_number(value):
    try:
        number = float(str(value).replace(",", ""))
    except ValueError:
        return None
    return number if number >= 0 else None


def render_image_reader_page(manager):
    st.header("Smart Electricity Bill Image Reader")
    upload = st.file_uploader("Upload Electricity Bill", type=["jpg", "jpeg", "png"],
                              key="bill_image_reader_upload")
    if upload is None:
        st.caption("Upload a clear, straight photo of the complete bill.")
        return

    image_bytes = upload.getvalue()
    st.image(image_bytes, caption="Your electricity bill", use_container_width=True)
    if st.button("Extract Bill Information", type="primary"):
        st.session_state["scanned_bill"] = image_bytes
    if st.session_state.get("scanned_bill") != image_bytes:
        return

    try:
        with st.spinner("Reading your electricity bill..."):
            text, details, status = read_bill(image_bytes)
    except Exception as error:
        st.error(f"Unable to read the bill: {error}")
        return

    st.subheader("🟨 Payment Summary")
    columns = st.columns(3)
    for index, name in enumerate(KEY_FIELDS):
        with columns[index % 3]:
            st.metric(name, details.get(name, NOT_FOUND))
            st.caption(status.get(name, "Please check"))

    key = hashlib.md5(image_bytes).hexdigest()
    st.subheader("Check and Save")
    with st.form(f"save_{key}"):
        month = st.text_input("Billing Month (YYYY-MM)", to_month(details["Billing Month"]))
        units = st.number_input("Units Consumed", min_value=0.0,
                                value=to_number(details["Units Consumed"]))
        amount = st.number_input("Payable Within Due Date (PKR)", min_value=0.0,
                                 value=to_number(details["Payable Within Due Date"]))
        replace = st.checkbox("Replace if this month is already saved")
        if st.form_submit_button("Save Bill"):
            if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month.strip()):
                st.error("Enter the month as YYYY-MM, for example 2026-12.")
            elif not units or amount is None:
                st.error("Enter the units and the amount.")
            else:
                try:
                    manager.save_bill(month.strip(), units, amount, replace)
                    st.success("Saved. The other modules can now use this bill.")
                except ValueError as error:
                    st.error(str(error))

    st.subheader("Other Bill Details")
    others = [{"Detail": k, "Value": v} for k, v in details.items()
              if k not in KEY_FIELDS and v != NOT_FOUND]
    if others:
        st.dataframe(others, use_container_width=True, hide_index=True)
    with st.expander("View Complete Extracted Bill Text"):
        st.text_area("Extracted text", text, height=300)