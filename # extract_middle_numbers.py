# extract_middle_numbers.py

# Read from a text file containing the numbers
# Each line looks like: 5_24511076_1760632628
#input_file = "/Users/epnu/Desktop/input_file3.txt"
#output_file = "extracted_numbers3.txt"

#middle_numbers = []

#with open(input_file, "r") as file:
#    for line in file:
#        line = line.strip()
#        if "_" in line:
#            parts = line.split("_")
#            if len(parts) >= 3:
#                middle_numbers.append(parts[1])

# Write extracted numbers to a new file
#with open(output_file, "w") as file:
#    file.write ("SELECT * FROM `students_fees_status` WHERE")
#    for num in middle_numbers:
#        file.write("`student_id`="+"'"+num+"' or ")

#print("✅ Extraction complete!")
#print("Extracted numbers saved to:", output_file)

input_file = "/Users/epnu/Desktop/input_file3.txt"
output_file = "/Users/epnu/Desktop/extracted_numbers3.txt"

# Read all student IDs
with open(input_file, "r") as file:
    count = 0 
    student_ids = [line.strip() for line in file if line.strip() count+=1]

# Write SQL query to output file
with open(output_file, "w") as file:
    file.write("SELECT * FROM `students_fees_status` WHERE\n")
    for i, student_id in enumerate(student_ids):
        file.write(f"`student_id` = '{student_id}'")
        if i != len(student_ids) - 1:
            file.write(" OR\n")
    file.write(";")

print("✅ SQL query generated successfully!")
print("Saved to:", output_file)
