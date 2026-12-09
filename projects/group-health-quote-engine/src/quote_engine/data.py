"""Fictional censuses."""

H = "employee,status,age,zip,spouse_age,child_ages\n"

SAMPLES = {
    "bakery": {"title": "Bakery, 11 employees (clean)", "census": H + """E01,enrolled,44,78701,42,12;9
E02,enrolled,29,78702,,
E03,enrolled,36,78704,,4
E04,enrolled,52,78745,50,
E05,enrolled,23,78702,,
E06,enrolled,31,78751,33,2
E07,enrolled,61,78731,,
E08,enrolled,27,78704,,
E09,enrolled,40,78758,,15;13;11;7
E10,waived,,78701,,
E11,enrolled,48,78723,47,22"""},
    "messy": {"title": "Design studio, census as the broker sent it", "census": H + """A1,enrolled,34,10011,,
A2,enrolled,,10012,,
A3,enrolled,41,94110,,
A4,enrolled,55,10013,53,27
A1,enrolled,34,10011,,
A5,enrolled,thirty,10014,,
A6,enrolled,26,10016,,
A7,waived,,10017,,"""},
    "low": {"title": "Landscaper, most employees waive", "census": H + """L1,enrolled,38,85004,36,8;6
L2,enrolled,45,85008,,
L3,waived,,85004,,
L4,waived,,85012,,
L5,waived,,85016,,
L6,enrolled,24,85018,,"""},
}
