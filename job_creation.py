
from database import connect_db, get_materials, get_workers


def get_trade():

    print("\nChoose the type of job:")
    print("1. Plumbing")
    print("2. Electrical")

    while True:
        choice = input("Enter 1 or 2: ").strip()

        if choice == "1":
            return "plumber"
        elif choice == "2":
            return "electrician"

        print("Please enter 1 or 2.")


def get_material_selection(materials):

    print("\n===== YOUR SAVED MATERIALS =====")

    for number, material in enumerate(materials, start=1):
        material_id, name, unit, price = material
        print(f"{number}. {name} - {price:.2f} per {unit}")

    print("\nEnter material numbers separated by commas.")
    print("Example: 1, 3, 5")

    while True:
        try:
            selection = input("\nYour selection: ").strip()
            numbers = [int(n.strip()) for n in selection.split(",")]

            if len(numbers) != len(set(numbers)):
                print("You entered a number more than once.")
                continue

            if any(n < 1 or n > len(materials) for n in numbers):
                print("Invalid selection.")
                continue

            return [materials[n - 1] for n in numbers]

        except ValueError:
            print("Please enter valid numbers separated by commas.")


def get_quantity(name, unit):

    while True:
        try:
            quantity = float(input(f"Quantity of {name} ({unit}): "))

            if quantity <= 0:
                print("Quantity must be greater than zero.")
                continue

            return quantity

        except ValueError:
            print("Please enter a valid number.")


def get_worker_selection(workers):

    print("\n===== YOUR SAVED WORKERS =====")

    for number, worker in enumerate(workers, start=1):
        worker_id, name, hourly_rate = worker
        print(f"{number}. {name} - {hourly_rate:.2f} per hour")

    print("\nEnter worker numbers separated by commas.")
    print("Enter 0 if no workers were involved.")

    while True:
        try:
            selection = input("\nYour selection: ").strip()

            if selection == "0":
                return []

            numbers = [int(n.strip()) for n in selection.split(",")]

            if len(numbers) != len(set(numbers)):
                print("You entered a worker more than once.")
                continue

            if any(n < 1 or n > len(workers) for n in numbers):
                print("Invalid selection.")
                continue

            return [workers[n - 1] for n in numbers]

        except ValueError:
            print("Please enter valid worker numbers.")


def get_hours(worker_name):

    while True:
        try:
            hours = float(input(f"Hours worked by {worker_name}: "))

            if hours <= 0:
                print("Hours must be greater than zero.")
                continue

            return hours

        except ValueError:
            print("Please enter a valid number.")


def get_expense_amount(description):

    while True:
        try:
            amount = float(input(f"Enter {description} cost: "))

            if amount < 0:
                print("Cost cannot be negative.")
                continue

            return amount

        except ValueError:
            print("Please enter a valid number.")


def collect_job_expenses():

    expenses = []

    print("\n========== EQUIPMENT COST ==========")

    equipment_cost = get_expense_amount("equipment usage")

    if equipment_cost > 0:
        expenses.append(("Equipment usage", equipment_cost))

    print("\n========== FUEL / TRAVEL COST ==========")

    fuel_cost = get_expense_amount("fuel and travel")

    if fuel_cost > 0:
        expenses.append(("Fuel and travel", fuel_cost))

    print("\n========== OTHER EXPENSES ==========")

    while True:

        answer = input(
            "Would you like to add another expense? (yes/no): "
        ).strip().lower()

        if answer in ("no", "n"):
            break

        elif answer in ("yes", "y"):

            description = input("Enter expense description: ").strip()

            if not description:
                print("Description cannot be empty.")
                continue

            amount = get_expense_amount(description)

            if amount > 0:
                expenses.append((description, amount))
                print("Expense added successfully.")

        else:
            print("Please enter yes or no.")

    return expenses


def create_job():

    print("\n========== QUOTEGUARD NEW JOB ==========")

    trade = get_trade()

    description = input("\nDescribe the customer's job: ").strip()

    if not description:
        print("Job description cannot be empty.")
        return

    # MATERIAL COSTING

    materials = get_materials(trade)

    if not materials:
        print("\nNo saved materials found for this trade.")
        print("Complete the material catalogue setup first.")
        return

    selected_materials = get_material_selection(materials)

    job_materials = []
    total_material_cost = 0

    print("\n===== MATERIAL QUANTITIES =====")

    for material in selected_materials:

        material_id, name, unit, price = material
        quantity = get_quantity(name, unit)

        cost = quantity * price
        total_material_cost += cost

        job_materials.append((material_id, quantity, price))

        print(f"{name}: {cost:.2f}")

    # LABOUR COSTING

    workers = get_workers()
    job_labour = []
    total_labour_cost = 0

    print("\n========== LABOUR COSTING ==========")

    if workers:

        selected_workers = get_worker_selection(workers)

        for worker in selected_workers:

            worker_id, name, hourly_rate = worker
            hours = get_hours(name)

            labour_cost = hours * hourly_rate
            total_labour_cost += labour_cost

            job_labour.append((worker_id, hours, hourly_rate))

            print(f"{name}: {labour_cost:.2f}")

    else:
        print("No workers have been registered yet.")

    # EQUIPMENT, FUEL AND OTHER EXPENSES

    job_expenses = collect_job_expenses()

    total_expenses = sum(amount for _, amount in job_expenses)

    # SAVE EVERYTHING TO DATABASE

    connection = connect_db()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            INSERT INTO jobs (trade, description)
            VALUES (?, ?)
        """, (trade, description))

        job_id = cursor.lastrowid

        for material_id, quantity, price in job_materials:

            cursor.execute("""
                INSERT INTO job_items (
                    job_id, item_id, quantity, unit_price
                )
                VALUES (?, ?, ?, ?)
            """, (job_id, material_id, quantity, price))

        for worker_id, hours, hourly_rate in job_labour:

            cursor.execute("""
                INSERT INTO job_labour (
                    job_id, worker_id, hours_worked, hourly_rate
                )
                VALUES (?, ?, ?, ?)
            """, (job_id, worker_id, hours, hourly_rate))

        for expense_description, amount in job_expenses:

            cursor.execute("""
                INSERT INTO job_expenses (
                    job_id, description, amount
                )
                VALUES (?, ?, ?)
            """, (job_id, expense_description, amount))

        connection.commit()

    except Exception as error:

        connection.rollback()
        print(f"\nCould not save the job: {error}")
        return

    finally:
        connection.close()

    # FINAL COST SUMMARY

    total_job_cost = (
        total_material_cost
        + total_labour_cost
        + total_expenses
    )

    print("\n========== JOB COST SUMMARY ==========")
    print(f"Job ID: {job_id}")
    print(f"Trade: {trade.title()}")
    print(f"Material cost: {total_material_cost:.2f}")
    print(f"Labour cost: {total_labour_cost:.2f}")

    for expense_description, amount in job_expenses:
        print(f"{expense_description}: {amount:.2f}")

    print("--------------------------------------")
    print(f"TOTAL JOB COST: {total_job_cost:.2f}")
    print("\nJob saved successfully!")


if __name__ == "__main__":
    create_job()
