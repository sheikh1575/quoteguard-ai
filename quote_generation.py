"""QuoteGuard AI - price a saved job and store the quotation."""

from decimal import Decimal, ROUND_HALF_UP

from database import db_session, get_profit_margin, init_db, validate_margin

CENT = Decimal("0.01")


class QuoteError(ValueError):
    """A quotation could not be created. The message is safe to show to the user."""


def _dec(value):
    return Decimal(str(value))


def _money(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_pricing(total_cost, profit_margin):
    """Selling price that gives the target *gross margin* on the job cost.

    selling price = cost / (1 - margin).  A 25% margin on a 100.00 job gives
    133.33, of which 33.33 (25%) is profit. Everything is rounded to 2 decimal
    places so the stored price is the same as the printed one.
    """
    cost = _money(_dec(total_cost))
    margin = _dec(profit_margin)

    if cost <= 0:
        raise QuoteError(
            "This job has no cost, so it cannot be priced. Check its materials, "
            "labour and expenses."
        )

    selling_price = _money(cost / (1 - margin / 100))
    gross_profit = selling_price - cost
    gross_margin = gross_profit / selling_price * 100

    return {
        "total_cost": float(cost),
        "selling_price": float(selling_price),
        "gross_profit": float(gross_profit),
        "gross_margin": round(float(gross_margin), 4),
    }


def generate_quote(job_id, replace=False):
    """Price a job and save the quotation. Returns a dict describing it.

    Raises QuoteError (nothing is saved) if the job cannot be quoted. If the
    job already has a quotation it is left untouched unless replace=True,
    because replacing it changes a price the customer may already have seen.
    """
    init_db()

    with db_session() as connection:

        job = connection.execute(
            "SELECT id, trade, description FROM jobs WHERE id = ?",
            (job_id,),
        ).fetchone()

        if job is None:
            raise QuoteError(f"Job #{job_id} was not found.")

        profit_margin = get_profit_margin(job["trade"])

        if profit_margin is None:
            raise QuoteError(
                f"No target margin is set for {job['trade'].title()} jobs. "
                "Set it on the Settings page first."
            )

        try:
            profit_margin = validate_margin(profit_margin)
        except ValueError as error:
            raise QuoteError(f"The saved margin for {job['trade'].title()} is invalid. {error}")

        existing = connection.execute(
            "SELECT id FROM quotes WHERE job_id = ?", (job_id,)
        ).fetchone()

        if existing and not replace:
            raise QuoteError(
                f"Job #{job_id} already has a quotation. It was not changed."
            )

        material_cost = sum(
            (_dec(row["quantity"]) * _dec(row["unit_price"])
             for row in connection.execute(
                 "SELECT quantity, unit_price FROM job_items WHERE job_id = ?",
                 (job_id,))),
            Decimal(0),
        )

        labour_cost = sum(
            (_dec(row["hours_worked"]) * _dec(row["hourly_rate"])
             for row in connection.execute(
                 "SELECT hours_worked, hourly_rate FROM job_labour WHERE job_id = ?",
                 (job_id,))),
            Decimal(0),
        )

        expenses = [
            (row["description"], float(_money(_dec(row["amount"]))))
            for row in connection.execute(
                "SELECT description, amount FROM job_expenses WHERE job_id = ?",
                (job_id,))
        ]
        expense_total = sum((_dec(amount) for _, amount in expenses), Decimal(0))

        pricing = calculate_pricing(
            material_cost + labour_cost + expense_total, profit_margin
        )

        connection.execute("""
            INSERT INTO quotes (
                job_id, total_cost, profit_margin,
                selling_price, gross_profit, gross_margin
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                total_cost = excluded.total_cost,
                profit_margin = excluded.profit_margin,
                selling_price = excluded.selling_price,
                gross_profit = excluded.gross_profit,
                gross_margin = excluded.gross_margin,
                created_at = CURRENT_TIMESTAMP
        """, (
            job_id,
            pricing["total_cost"],
            profit_margin,
            pricing["selling_price"],
            pricing["gross_profit"],
            pricing["gross_margin"],
        ))

        quote_id = connection.execute(
            "SELECT id FROM quotes WHERE job_id = ?", (job_id,)
        ).fetchone()["id"]

    return {
        "quote_id": quote_id,
        "job_id": job["id"],
        "trade": job["trade"],
        "description": job["description"],
        "material_cost": float(_money(material_cost)),
        "labour_cost": float(_money(labour_cost)),
        "expenses": expenses,
        "profit_margin": profit_margin,
        **pricing,
    }


def print_quote(quote):
    print("\n========== QUOTEGUARD QUOTATION ==========")
    print(f"Quotation: QG-{quote['quote_id']:04d}  (Job #{quote['job_id']})")
    print(f"Trade: {quote['trade'].title()}")
    print(f"Job description: {quote['description']}")

    print("\nCOST BREAKDOWN")
    print("------------------------------------------")
    print(f"Materials:       {quote['material_cost']:.2f}")
    print(f"Labour:          {quote['labour_cost']:.2f}")

    for description, amount in quote["expenses"]:
        print(f"{description}: {amount:.2f}")

    print("------------------------------------------")
    print(f"Total job cost:  {quote['total_cost']:.2f}")

    print("\nPROFIT CALCULATION")
    print("------------------------------------------")
    print(f"Target gross margin:   {quote['profit_margin']:.2f}%")
    print(f"Selling price:         {quote['selling_price']:.2f}")
    print(f"Expected gross profit: {quote['gross_profit']:.2f}")
    print(f"Actual gross margin:   {quote['gross_margin']:.2f}%")


if __name__ == "__main__":

    print("\n===== GENERATE CUSTOMER QUOTATION =====")

    try:
        job_id = int(input("Enter the job ID: "))
    except ValueError:
        print("Please enter a valid job ID.")
        raise SystemExit(1)

    if job_id <= 0:
        print("Please enter a valid job ID.")
        raise SystemExit(1)

    try:
        try:
            result = generate_quote(job_id)
        except QuoteError as error:
            if "already has a quotation" not in str(error):
                raise
            answer = input(
                "This job already has a quotation. Replace it and recalculate "
                "the price? (yes/no): "
            ).strip().lower()
            if answer != "yes":
                print("Nothing was changed.")
                raise SystemExit(0)
            result = generate_quote(job_id, replace=True)

        print_quote(result)
        print("\nQuotation saved successfully!")

    except QuoteError as error:
        print(f"\nCould not create the quotation: {error}")
        raise SystemExit(1)