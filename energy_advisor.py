class EnergyAdvisor:

    def generate_recommendations(self, appliances):

        recommendations = []

        if appliances.empty:
            return recommendations

        for _, row in appliances.iterrows():

            name = row["appliance_name"].lower()
            units = row["units"]
            wattage = row["wattage"]
            quantity = row["quantity"]
            hours = row["hours_per_day"]
            days = row["days_used"]

            advice = ""
            reduction_hours = 0

            if "air conditioner" in name:

                advice = (
                    "Set a comfortable temperature around 24-26°C, "
                    "clean filters regularly and avoid cooling empty rooms."
                )

                if hours > 4:
                    reduction_hours = 0.5

            elif "fan" in name:

                advice = (
                    "Switch off fans in empty rooms and clean fan blades "
                    "regularly."
                )

                if hours > 8:
                    reduction_hours = 0.5

            elif "refrigerator" in name:

                advice = (
                    "Keep the refrigerator door closed, check door seals "
                    "and maintain suitable temperature settings."
                )

            elif "washing machine" in name:

                advice = (
                    "Wash full loads where appropriate and use "
                    "energy-saving settings."
                )

                if hours > 1:
                    reduction_hours = 0.5

            elif "electric iron" in name:

                advice = (
                    "Iron clothes together in one session instead of "
                    "switching the iron on repeatedly."
                )

                if hours > 0.5:
                    reduction_hours = 0.25

            elif "water heater" in name:

                advice = (
                    "Use a timer, avoid unnecessary heating and "
                    "consider insulating the water heater."
                )

                if hours > 1:
                    reduction_hours = 0.5

            elif "television" in name:

                advice = (
                    "Turn off the television when nobody is watching "
                    "and avoid leaving it on standby."
                )

                if hours > 3:
                    reduction_hours = 0.5

            elif "lights" in name:

                advice = (
                    "Switch off unused lights and consider "
                    "energy-efficient LED bulbs."
                )

                if hours > 4:
                    reduction_hours = 0.5

            else:

                advice = (
                    "Switch off this appliance when it is not needed "
                    "and check its energy rating."
                )

                if hours > 3:
                    reduction_hours = 0.5

            potential_saving = (
                quantity * wattage * reduction_hours * days / 1000
            )

            recommendations.append({
                "appliance": row["appliance_name"],
                "monthly_units": round(units, 2),
                "advice": advice,
                "potential_saving": round(potential_saving, 2)
            })

        recommendations.sort(
            key=lambda item: item["monthly_units"],
            reverse=True
        )

        return recommendations

    def calculate_total_savings(self, recommendations):

        return sum(
            item["potential_saving"]
            for item in recommendations
        )