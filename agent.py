
import json
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from calculator import (
    calculate_job_cost,
    calculate_gross_profit,
    calculate_gross_margin
)


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:3b"


# ==========================================
# COSTING UNDERSTANDING PROMPT
# ==========================================

SYSTEM_PROMPT = """
You are QuoteGuard AI, an intelligent job costing assistant
for plumbing and electrical contractors.

For costing requests, identify:

- material_cost
- labour_cost
- selling_price
- currency

Never invent prices, quantities or cost breakdowns.
Never estimate missing financial information.

Do not assume a combined job cost is material or labour cost.
Ask for clarification when information is missing.
Flag conflicting currencies.
Do not mistake dates, quantities or addresses for costs.
Do not treat general questions as costing requests.

Return valid JSON only, using exactly these fields:

{
  "is_costing_request": true,
  "material_cost": 200,
  "labour_cost": 150,
  "selling_price": 500,
  "currency": "GBP",
  "currency_conflict": false,
  "clarification_needed": false,
  "clarification_question": ""
}

Use null for unidentified financial values.
Do not include explanations outside the JSON.
"""


# ==========================================
# NORMAL AI ASSISTANT PROMPT
# ==========================================

CHAT_SYSTEM_PROMPT = """
You are QuoteGuard AI, an intelligent assistant for
plumbing and electrical contractors.

Help contractors understand:
- Job costing
- Material costs
- Labour costs
- Gross profit and gross margin
- Quotations
- Business pricing

Use clear, practical language.

When contractor business data is provided:
- Use the actual saved material prices.
- Use the actual saved worker hourly rates.
- Use the configured gross margin.
- Never invent additional prices or workers.
- Never assume material quantities or working hours.
- Ask questions when information is missing.

Important:
Python, not AI, is responsible for financial calculations.
Never pretend that a job has been saved or a quotation generated
unless the application has actually completed that action.
"""


# ==========================================
# CONVERSATION HISTORY
# ==========================================

messages = [
    {
        "role": "system",
        "content": CHAT_SYSTEM_PROMPT
    }
]


def reset_agent_conversation():

    global messages

    messages = [
        {
            "role": "system",
            "content": CHAT_SYSTEM_PROMPT
        }
    ]


# ==========================================
# FINANCIAL CALCULATIONS
# ==========================================

def calculate_job(material_cost, labour_cost, selling_price):

    total_cost = calculate_job_cost(
        material_cost,
        labour_cost
    )

    profit = calculate_gross_profit(
        selling_price,
        total_cost
    )

    margin = calculate_gross_margin(
        selling_price,
        profit
    )

    return {
        "material_cost": material_cost,
        "labour_cost": labour_cost,
        "total_cost": total_cost,
        "selling_price": selling_price,
        "gross_profit": profit,
        "gross_margin": round(margin, 2)
    }


# ==========================================
# UNDERSTAND COSTING REQUESTS
# ==========================================

def understand_costing_request(user_message):

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": user_message
            }
        ],
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0
        }
    }

    request = Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:

        with urlopen(request, timeout=120) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

        response_text = result["message"]["content"]
        data = json.loads(response_text)

        required_keys = [
            "is_costing_request",
            "material_cost",
            "labour_cost",
            "selling_price",
            "currency",
            "currency_conflict",
            "clarification_needed",
            "clarification_question"
        ]

        for key in required_keys:

            if key not in data:
                raise ValueError(f"Missing field: {key}")

        # Validate financial values
        for key in [
            "material_cost",
            "labour_cost",
            "selling_price"
        ]:

            value = data[key]

            if value is not None:

                if isinstance(value, bool):
                    raise ValueError("Invalid financial value.")

                value = float(value)

                if value < 0:
                    raise ValueError(
                        "Financial values cannot be negative."
                    )

                data[key] = value

        return data

    except HTTPError as error:
        print(f"\nOllama HTTP error: {error.code}")
        return None

    except URLError:
        print(
            "\nCannot connect to Ollama. "
            "Make sure Ollama is running."
        )
        return None

    except (
        KeyError,
        ValueError,
        TypeError,
        json.JSONDecodeError
    ):
        print(
            "\nQuoteGuard could not interpret the AI response."
        )
        return None


# ==========================================
# BUILD CONTRACTOR BUSINESS CONTEXT
# ==========================================

def build_context_message(context):

    if not context:
        return ""

    materials_text = "\n".join(
        f"- {name}: {price:,.2f} per {unit}"
        for name, unit, price in context["materials"]
    )

    workers_text = "\n".join(
        f"- {name}: {rate:,.2f} per hour"
        for name, rate in context["workers"]
    )

    margin = context["profit_margin"]

    margin_text = (
        f"{margin}%"
        if margin is not None
        else "Not configured"
    )

    return f"""
The following is the contractor's actual saved business data.

Trade: {context['trade']}

Saved materials and prices:
{materials_text if materials_text else "No materials saved."}

Saved workers and hourly rates:
{workers_text if workers_text else "No workers saved."}

Configured gross margin:
{margin_text}

Use these saved details when answering questions.

Never invent additional materials, prices or workers.
Never assume material quantities or working hours.
Ask the contractor when information is missing.

This information comes from the QuoteGuard database.
"""


# ==========================================
# MAIN AI CHAT FUNCTION
# ==========================================


def ask_agent(user_message, context=None, fresh=False):

    global messages

    context_message = build_context_message(context)

    # Prepare messages for Ollama
    if fresh:

        # Start a completely fresh request without old chat history
        request_messages = [messages[0]]

        if context_message:
            request_messages.append({
                "role": "system",
                "content": context_message
            })

        request_messages.append({
            "role": "user",
            "content": user_message
        })

    else:

        # Continue the existing conversation
        messages.append({
            "role": "user",
            "content": user_message
        })

        request_messages = [messages[0]]

        if context_message:
            request_messages.append({
                "role": "system",
                "content": context_message
            })

        request_messages.extend(messages[1:])

    payload = {
        "model": MODEL,
        "messages": request_messages,
        "stream": False
    }

    request = Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:

        with urlopen(request, timeout=120) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

        ai_response = result["message"]["content"]

        # Only save messages for normal conversations
        if not fresh:

            messages.append({
                "role": "assistant",
                "content": ai_response
            })

        return ai_response

    except TimeoutError:

        if not fresh:
            messages.pop()

        return "Ollama took too long to respond. Please try again."

    except HTTPError as error:

        if not fresh:
            messages.pop()

        return f"Ollama HTTP error: {error.code}"

    except URLError:

        if not fresh:
            messages.pop()

        return (
            "Cannot connect to Ollama. "
            "Make sure Ollama is running."
        )

    except (KeyError, json.JSONDecodeError):

        if not fresh:
            messages.pop()

        return "Could not understand the response from Ollama."


def display_calculation(result, currency_symbol):

    print("\n========== QUOTEGUARD CALCULATION ==========")

    for key, value in result.items():

        label = key.replace("_", " ").title()

        if key == "gross_margin":
            print(f"{label}: {value}%")

        else:
            print(f"{label}: {currency_symbol}{value:.2f}")

    print("============================================")


# ==========================================
# TERMINAL ASSISTANT
# ==========================================

def main():

    print("\n================================")
    print("       QUOTEGUARD AI")
    print("================================")
    print("Your local AI costing assistant.")
    print("Type 'calculate' for manual calculations.")
    print("Type 'exit' to quit.\n")

    currency_symbols = {
        "GBP": "£",
        "USD": "$",
        "EUR": "€",
        "PKR": "Rs "
    }

    while True:

        user_input = input("\nYou: ").strip()

        if not user_input:
            continue

        if user_input.lower() == "exit":

            print("QuoteGuard AI shutting down.")
            break

        # Manual calculation
        if user_input.lower() == "calculate":

            try:

                material_cost = float(
                    input("Material cost: ")
                )

                labour_cost = float(
                    input("Labour cost: ")
                )

                selling_price = float(
                    input("Selling price: ")
                )

                if min(
                    material_cost,
                    labour_cost,
                    selling_price
                ) < 0:

                    print("Amounts cannot be negative.")
                    continue

                result = calculate_job(
                    material_cost,
                    labour_cost,
                    selling_price
                )

                display_calculation(result, "£")

            except ValueError:

                print("Please enter valid numbers.")

            continue

        # Understand the user's message
        data = understand_costing_request(user_input)

        if data is None:
            continue

        # General conversation
        if not data["is_costing_request"]:

            response = ask_agent(user_input)

            print("\nQuoteGuard AI:", response)

            continue

        # Currency conflict
        if data["currency_conflict"]:

            print(
                "\nQuoteGuard: I noticed different currencies "
                "in your message. Please clarify which currency "
                "you want to use."
            )

            continue

        # Clarification required
        if data["clarification_needed"]:

            print(
                "\nQuoteGuard:",
                data["clarification_question"]
            )

            continue

        # Identify missing information
        required = [
            "material_cost",
            "labour_cost",
            "selling_price"
        ]

        missing = [
            item for item in required
            if data[item] is None
        ]

        if missing:

            print(
                "\nQuoteGuard: I need a little more information."
            )

            for item in missing:

                print(
                    f"Please provide your "
                    f"{item.replace('_', ' ')}."
                )

            continue

        # Currency
        currency = data["currency"] or "GBP"

        currency_symbol = currency_symbols.get(
            currency.upper()
        )

        if currency_symbol is None:
            currency_symbol = currency + " "

        # Python performs actual calculations
        result = calculate_job(
            data["material_cost"],
            data["labour_cost"],
            data["selling_price"]
        )

        display_calculation(
            result,
            currency_symbol
        )


if __name__ == "__main__":
    main()
