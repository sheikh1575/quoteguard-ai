
import sqlite3
import os

connection = sqlite3.connect("quoteguard.db")
cursor = connection.cursor()

print("\nDATABASE LOCATION:")
print(os.path.abspath("quoteguard.db"))

print("\nDATABASE TABLES:")
cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
""")

tables = cursor.fetchall()

for table in tables:
    print(table[0])

print("\nSAVED QUOTATIONS:")

try:
    cursor.execute("SELECT * FROM quotes")
    quotations = cursor.fetchall()

    for quotation in quotations:
        print(quotation)

    if not quotations:
        print("No quotation records found.")

except sqlite3.Error as error:
    print("Quotation table error:", error)

connection.close()
