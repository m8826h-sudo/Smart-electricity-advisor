import pandas as pd
from sklearn.linear_model import LinearRegression


class BillPredictor:

    def predict_next_bill(self, bills):
        if len(bills) < 3:
            raise ValueError("At least 3 previous monthly bills are required.")

        data = bills.sort_values("billing_month").reset_index(drop=True)
        periods = [pd.Period(month, freq="M") for month in data["billing_month"]]
        # Count real calendar months, so a missing month is not squeezed out.
        data["month_number"] = [(p.year - periods[0].year) * 12 + p.month - periods[0].month
                                for p in periods]

        model = LinearRegression()
        model.fit(data[["month_number"]], data["units"])
        next_number = data["month_number"].iloc[-1] + 1
        predicted = model.predict(pd.DataFrame({"month_number": [next_number]}))[0]
        predicted = max(0, predicted)

        recent = data.tail(3)
        rate = (recent["amount"] / recent["units"]).mean()

        return {
            "next_month": str(periods[-1] + 1),
            "predicted_units": predicted,
            "estimated_amount": predicted * rate,
            "average_rate": rate
        }