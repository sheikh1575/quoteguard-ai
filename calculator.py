
def calculate_job_cost(material_cost, labour_cost):

    if material_cost < 0 or labour_cost < 0:
        raise ValueError("Costs cannot be negative.")

    return material_cost + labour_cost


def calculate_gross_profit(selling_price, total_cost):

    return selling_price - total_cost


def calculate_gross_margin(selling_price, gross_profit):

    if selling_price <= 0:
        return 0

    return (gross_profit / selling_price) * 100


if __name__ == "__main__":

    materials = 165
    labour = 100
    selling_price = 400

    total_cost = calculate_job_cost(materials, labour)
    profit = calculate_gross_profit(selling_price, total_cost)
    margin = calculate_gross_margin(selling_price, profit)

    print("QUOTEGUARD FINANCIAL CALCULATOR")
    print("--------------------------------")
    print("Material cost: £", materials)
    print("Labour cost: £", labour)
    print("Total job cost: £", total_cost)
    print("Selling price: £", selling_price)
    print("Gross profit: £", profit)
    print("Gross margin:", round(margin, 2), "%")
