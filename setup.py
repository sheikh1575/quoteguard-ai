
from database import (
    save_contractor_settings,
    add_item,
    add_worker
)


PLUMBER_ITEMS = [
    ("Copper Pipe", "material", "metre"),
    ("PVC Pipe", "material", "metre"),
    ("Pipe Fitting", "material", "piece"),
    ("Water Valve", "material", "piece"),
    ("Flexible Hose", "material", "piece")
]


ELECTRICIAN_ITEMS = [
    ("Electrical Cable", "material", "metre"),
    ("Electrical Conduit", "material", "metre"),
    ("Socket", "material", "piece"),
    ("Light Switch", "material", "piece"),
    ("Circuit Breaker", "material", "piece")
]


def get_number(prompt):

    while True:
        try:
            value = float(input(prompt))

            if value < 0:
                print("Please enter a positive amount.")
                continue

            return value

        except ValueError:
            print("Please enter a valid number.")


def contractor_setup():

    print("\n==============================")
    print("     QUOTEGUARD SETUP")
    print("==============================")

    print("\nChoose your trade:")
    print("1. Plumber")
    print("2. Electrician")

    while True:
        choice = input("Enter 1 or 2: ").strip()

        if choice == "1":
            trade = "plumber"
            item_list = PLUMBER_ITEMS
            break

        elif choice == "2":
            trade = "electrician"
            item_list = ELECTRICIAN_ITEMS
            break

        else:
            print("Please choose 1 or 2.")

    margin = get_number("\nEnter your desired profit margin (%): ")

    save_contractor_settings(trade, margin)

    print("\nNow enter your prices.")
    print("Enter 0 for items you do not use.")

    for name, item_type, unit in item_list:

        price = get_number(
            f"\nPrice for {name} per {unit}: "
        )

        if price > 0:
            add_item(
                trade,
                name,
                item_type,
                unit,
                price
            )

    print("\nNow register your workers.")

    worker_count = int(get_number("How many workers do you have? "))

    for number in range(worker_count):

        print(f"\nWorker {number + 1}")

        name = input("Worker name or role: ").strip()

        while not name:
            print("Please enter a name or role.")
            name = input("Worker name or role: ").strip()

        rate = get_number("Hourly rate: ")

        add_worker(name, rate)

    print("\n================================")
    print("CONTRACTOR SETUP COMPLETED!")
    print("================================")
    print("Trade:", trade.title())
    print("Profit margin:", margin, "%")
    print("Workers registered:", worker_count)


if __name__ == "__main__":
    contractor_setup()
