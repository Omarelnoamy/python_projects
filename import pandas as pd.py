import pandas as pd
import mysql.connector

# Connect to your live MySQL database
conn = mysql.connector.connect(
    host="20.0.146.112",       # your server IP
    port=887,                  # from your URL, your phpMyAdmin port
    database="unihub",
    user="unihub",   # your MySQL username
    password="6c18ec59df5a5"  # your MySQL password
)

# Your query
query = """
SELECT 
    s.student_id,
    u.full_name_ar,
    s.faculty_fees_status,
    s.books_fees_status
FROM students_fees_status s
JOIN users u 
    ON u.user_id = s.student_id
WHERE s.student_id LIKE '2_4%';
"""

# Fetch data into a DataFrame
df = pd.read_sql(query, conn)

# Export to Excel
df.to_excel("filtered_students_fees_status.xlsx", index=False)

conn.close()
print("Excel exported successfully from live MySQL database!")
