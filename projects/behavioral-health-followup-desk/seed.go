package main

var seedNotes = []Note{
	{1, "Routine check-in", Patient{Name: "Dolores Whitfield", DOB: "04/12/1951", MemberID: "1EG4-TE5-MK73", Phone: "(555) 014-2231", Caregiver: "Renee Whitfield"},
		"Dolores Whitfield (DOB 04/12/1951, Medicare 1EG4-TE5-MK73) seen by video with Dr. Alvarez. Sleeping better and walking most mornings. PHQ-9 down to 9. Missed two evening doses. Daughter Renee can be reached at (555) 014-2231. Dolores needs a ride to the next visit.",
		"Jan 12 at 10:00 AM"},
	{2, "Quiet warning sign", Patient{Name: "Marcus Oyelaran", DOB: "09/30/1958", MemberID: "4HN2-WC8-RD19", Phone: "(555) 017-6604"},
		"Marcus Oyelaran, MRN 0051877, phone visit. Lives alone at 92 Alder Road. Skipping meals since the fall. Says some mornings he wishes he would not wake up, then changed the subject.",
		"Jan 8 at 2:30 PM"},
	{3, "Crisis disclosure", Patient{Name: "Teresa Vang", DOB: "01/05/1947", MemberID: "7PQ1-MF3-XT86", Phone: "(555) 012-9970"},
		"Teresa Vang called the care line. Tearful; said she has been thinking about ways to end her life since her husband died.",
		"Jan 6 at 9:00 AM"},
	{4, "Caregiver visit", Patient{Name: "Harold Brandt", DOB: "11/22/1944", MemberID: "2CV9-KD4-NW35", Phone: "(555) 019-3318", Caregiver: "June Brandt"},
		"Home visit with Harold Brandt and his wife June at 17 Maple Court on Dec 18. June says groceries are hard to manage and he ran out of his refill. She prefers email: june.brandt@example.com.",
		"Jan 15 at 11:00 AM"},
}
