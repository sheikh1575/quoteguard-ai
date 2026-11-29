
from database import add_item


PLUMBER_MATERIALS = [
    ("Copper Pipe", "metre"),
    ("PVC Pipe", "metre"),
    ("PEX Pipe", "metre"),
    ("Pipe Fitting", "piece"),
    ("Elbow/Bend", "piece"),
    ("T-Joint", "piece"),
    ("Pipe Coupling", "piece"),
    ("Water Valve", "piece"),
    ("Ball Valve", "piece"),
    ("Flexible Hose", "piece"),
    ("Water Tap", "piece"),
    ("Shower Head", "piece"),
    ("Waste Pipe", "metre"),
    ("Drain Trap", "piece"),
    ("PTFE Tape", "roll"),
    ("Pipe Sealant", "tube"),
    ("Pipe Clamp", "piece"),
    ("Toilet Flush Valve", "piece"),
    ("Drain Cover", "piece"),
    ("Solvent Cement", "tin")
]


ELECTRICIAN_MATERIALS = [
    ("Electrical Cable", "metre"),
    ("Electrical Conduit", "metre"),
    ("Cable Trunking", "metre"),
    ("Junction Box", "piece"),
    ("Socket Outlet", "piece"),
    ("Light Switch", "piece"),
    ("Circuit Breaker (MCB)", "piece"),
    ("RCD/RCCB", "piece"),
    ("Distribution Board", "piece"),
    ("Plug Top", "piece"),
    ("LED Bulb", "piece"),
    ("Light Fitting", "piece"),
    ("Ceiling Rose", "piece"),
    ("Terminal Block", "piece"),
    ("Cable Clips", "pack"),
    ("Cable Ties", "pack"),
    ("Electrical Insulation Tape", "roll"),
    ("Back Box", "piece"),
    ("Earth Wire", "metre"),
    ("Cable Gland", "piece")
]


def get_price(material_name):

    while True:
        try:
            price = float(input(
                f"Enter your price for {material_name}: "
            ))

            if price <= 0:
                print("Price must be greater than zero.")
                continue

            return price

        except ValueError:
            print("Please enter a valid number.")


def setup_catalogue():

    print("\n===== QUOTEGUARD MATERIAL CATALOGUE =====")

    print("\nChoose your trade:")
    print("1. Plumber")
    print("2. Electrician")

    while True:
        choice = input("\nEnter 1 or 2: ").strip()

        if choice == "1":
            trade = "plumber"
            materials = PLUMBER_MATERIALS
            break

        elif choice == "2":
            trade = "electrician"
            materials = ELECTRICIAN_MATERIALS
            break

        else:
            print("Please choose 1 or 2.")

    print(f"\nYour {trade} material catalogue:")
    print("Enter your unit price for each material.\n")

    for number, (name, unit) in enumerate(materials, start=1):

        print(f"{number}. {name} ({unit})")

        price = get_price(name)

        add_item(
            trade,
            name,
            "material",
            unit,
            price
        )

    print("\n===== ADD YOUR OWN MATERIALS =====")

    while True:

        answer = input(
            "\nWould you like to add another material? (yes/no): "
        ).strip().lower()

        if answer in ("no", "n"):
            break

        elif answer in ("yes", "y"):

            name = input("Enter material name: ").strip()

            if not name:
                print("Material name cannot be empty.")
                continue

            unit = input(
                "Enter its unit (e.g. metre, piece, roll, pack): "
            ).strip()

            if not unit:
                print("Unit cannot be empty.")
                continue

            price = get_price(name)

            add_item(
                trade,
                name,
                "material",
                unit,
                price
            )

            print(f"{name} saved successfully.")

        else:
            print("Please enter yes or no.")

    print("\nYour material catalogue has been saved!")
    print("You can now use these saved prices when creating jobs.")


if __name__ == "__main__":
    setup_catalogue()
