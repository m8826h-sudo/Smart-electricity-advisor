import os
import sqlite3

import pandas as pd


class BillManager:
    def __init__(self):
        os.makedirs("database", exist_ok=True)
        self.db_path = "database/electricity.db"
        self.create_table()

    def create_table(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS bills (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    billing_month TEXT NOT NULL UNIQUE,
                    units REAL NOT NULL,
                    amount REAL NOT NULL
                )
            """)

    def add_bill(self, billing_month, units, amount):
        self.save_bill(billing_month, units, amount, replace=False)

    def save_bill(self, billing_month, units, amount, replace=False):
        if units <= 0 or amount < 0:
            raise ValueError("Enter valid units and bill amount.")

        query = "INSERT INTO bills (billing_month, units, amount) VALUES (?, ?, ?)"
        if replace:
            query += (" ON CONFLICT(billing_month) DO UPDATE SET"
                      " units = excluded.units, amount = excluded.amount")
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(query, (billing_month, units, amount))
        except sqlite3.IntegrityError as error:
            raise ValueError("A bill for this month already exists.") from error

    def get_bills(self):
        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql_query(
                "SELECT * FROM bills ORDER BY billing_month", conn
            )

    def delete_bill(self, bill_id):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM bills WHERE id = ?", (int(bill_id),))