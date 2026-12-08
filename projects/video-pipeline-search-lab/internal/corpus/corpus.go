// Package corpus holds the synthetic video library: fictional tenants, invented training and patient-education videos.
package corpus

import "fmt"

type Segment struct {
	ID      string `json:"id"`
	Video   string `json:"video"`
	Scene   int    `json:"scene"`
	StartS  int    `json:"start_s"`
	Text    string `json:"text"`
	Caption string `json:"caption"`
}

type Scene struct {
	ID       string    `json:"id"`
	Video    string    `json:"video"`
	Summary  string    `json:"summary"`
	Segments []Segment `json:"segments"`
}

type Video struct {
	ID      string  `json:"id"`
	Tenant  string  `json:"tenant"`
	Title   string  `json:"title"`
	Minutes int     `json:"minutes"`
	Scenes  []Scene `json:"scenes"`
}

type sc struct {
	summary string
	segs    [2][2]string
}

func build(id, tenant, title string, minutes int, scenes [2]sc) Video {
	v := Video{ID: id, Tenant: tenant, Title: title, Minutes: minutes}
	span := minutes * 60 / 4
	n := 0
	for si, s := range scenes {
		scene := Scene{ID: fmt.Sprintf("%s.%d", id, si+1), Video: id, Summary: s.summary}
		for gi, g := range s.segs {
			scene.Segments = append(scene.Segments, Segment{
				ID: fmt.Sprintf("%s.%d.%d", id, si+1, gi+1), Video: id, Scene: si + 1,
				StartS: n * span, Text: g[0], Caption: g[1],
			})
			n++
		}
		v.Scenes = append(v.Scenes, scene)
	}
	return v
}

var Tenants = []string{"warehouse", "clinic"}

var Videos = []Video{
	build("v01", "warehouse", "Forklift pre-shift inspection", 12, [2]sc{
		{"Walkaround checks before the shift", [2][2]string{
			{"Before you start the shift, walk around the forklift and check the tires, forks and the mast chains for cracks or wear.", "worker crouching beside a forklift tire"},
			{"Test the horn, lights and the backup alarm. If the horn does not sound, tag the truck out of service.", "close-up of a dashboard with the horn button"}}},
		{"Power source and paperwork", [2][2]string{
			{"For electric trucks check the battery charge and the cable connectors; for propane trucks inspect the tank mount and the hose.", "propane tank mounted at the rear"},
			{"Log the checklist in the tablet, sign it, and report any defect to the supervisor before moving the truck.", "tablet showing a checklist"}}},
	}),
	build("v02", "warehouse", "Dock unloading and trailer safety", 18, [2]sc{
		{"Securing the trailer", [2][2]string{
			{"Chock the trailer wheels and engage the dock lock before anyone steps inside the trailer.", "yellow wheel chock under a trailer tire"},
			{"Inspect the trailer floor for holes or soft spots, because a damaged floor can collapse under a loaded pallet jack.", "flashlight on a damaged trailer floor"}}},
		{"Unloading order", [2][2]string{
			{"Unload from the door inward, keeping heavy pallets low and stacking boxes in stable columns.", "pallets staged on the dock"},
			{"If the load has shifted during transit, stop and call the lead; never pull a stuck carton by hand.", "shifted cartons leaning in a trailer"}}},
	}),
	build("v03", "warehouse", "Cold storage picking", 9, [2]sc{
		{"Staying warm and safe in the freezer", [2][2]string{
			{"In the freezer, take a ten minute warm-up break every two hours and wear insulated gloves, hat and boots.", "picker in a freezer aisle in an insulated jacket"},
			{"Watch for ice on the floor near the door and report any condensation leaks to maintenance.", "ice patch near the freezer door"}}},
		{"Picking accuracy", [2][2]string{
			{"Scan the location label first, then the item barcode, and confirm the quantity on the handheld before placing it in the tote.", "handheld scanner on a barcode label"},
			{"Short picks must be flagged on the scanner so the replenishment team can restock the slot.", "scanner screen with a short pick button"}}},
	}),
	build("v04", "warehouse", "Peak season returns processing", 22, [2]sc{
		{"Receiving returns", [2][2]string{
			{"Open each return box on the grading table and check the item against the return slip.", "grading table with open boxes"},
			{"Damaged goods go to the red bin and are photographed for the carrier claim.", "red bin and a phone camera"}}},
		{"Deciding what happens to each item", [2][2]string{
			{"Items in sellable condition are re-tagged and put away in the forward pick area within one day.", "re-tagged items on a cart"},
			{"Hazardous items such as lithium batteries are separated and sent to the hazmat cage with the proper label.", "hazmat cage with warning labels"}}},
	}),
	build("v05", "warehouse", "Quarterly cycle count", 15, [2]sc{
		{"Count preparation", [2][2]string{
			{"Freeze the location in the inventory system before counting so receipts and picks do not change the numbers.", "inventory screen with a locked location"},
			{"Count blind: the counter should not see the system quantity, which removes confirmation bias.", "counter with a clipboard facing away from the monitor"}}},
		{"Variance handling", [2][2]string{
			{"A variance above two percent triggers a recount by a second person before any adjustment is posted.", "two workers counting the same shelf"},
			{"Post adjustments with a reason code and have the manager approve any write-off over five hundred dollars.", "adjustment form with reason codes"}}},
	}),
	build("v06", "clinic", "Preparing for surgery: fasting and medication", 11, [2]sc{
		{"Fasting rules", [2][2]string{
			{"Stop eating solid food eight hours before surgery; clear liquids like water are fine until two hours before arrival.", "clock and a glass of water"},
			{"Chewing gum and mints count as food, so skip them on the morning of the procedure.", "pack of mints crossed out"}}},
		{"Your medications", [2][2]string{
			{"Blood thinners usually need to be paused several days before surgery, but only follow the instruction from your surgeon.", "pill organizer on a table"},
			{"Diabetes medication doses are often reduced on the fasting day; check your blood sugar in the morning and call the nurse line if it is low.", "glucose meter showing a reading"}}},
	}),
	build("v07", "clinic", "Recovering at home after knee replacement", 26, [2]sc{
		{"Wound and pain care", [2][2]string{
			{"Keep the incision dry and covered for the first week and watch for redness, warmth or drainage that could mean infection.", "bandaged knee"},
			{"Take pain medication on schedule rather than waiting for the pain to peak, and use ice for twenty minutes at a time.", "ice pack on a knee"}}},
		{"Physical therapy at home", [2][2]string{
			{"Do your ankle pumps and knee bends three times a day; movement prevents blood clots and stiffness.", "patient doing ankle pumps"},
			{"Use the walker until the therapist clears you, and remove loose rugs so you do not trip.", "walker beside a loose rug"}}},
	}),
	build("v08", "clinic", "Understanding your billing statement", 8, [2]sc{
		{"Reading the statement", [2][2]string{
			{"The statement lists the amount billed, the insurance adjustment and what you owe; what you owe is the patient responsibility line.", "statement with the patient responsibility line highlighted"},
			{"An explanation of benefits from your insurer is not a bill; compare it against the statement before paying.", "explanation of benefits letter"}}},
		{"Payment options", [2][2]string{
			{"If you cannot pay in full, ask the billing office for a monthly payment plan with no interest.", "billing office counter"},
			{"Financial assistance applications need proof of income and are reviewed within thirty days.", "application form and pay stubs"}}},
	}),
}

func ByTenant(t string) []Video {
	var out []Video
	for _, v := range Videos {
		if v.Tenant == t {
			out = append(out, v)
		}
	}
	return out
}

type Query struct {
	Tenant string `json:"tenant"`
	Text   string `json:"text"`
	Gold   string `json:"gold"`
}

// Labelled by hand, written independently of the retrieval code.
var Queries = []Query{
	{"warehouse", "how do I check the forklift tires", "v01.1.1"},
	{"warehouse", "propane truck inspection", "v01.2.1"},
	{"warehouse", "wheel chocks before unloading", "v02.1.1"},
	{"warehouse", "stop the truck rolling away from the dock", "v02.1.1"},
	{"warehouse", "what makes a pallet jack fall through", "v02.1.2"},
	{"warehouse", "my hands are going numb in the cold", "v03.1.1"},
	{"warehouse", "scanning barcode before placing in tote", "v03.2.1"},
	{"warehouse", "item not available at the slot flag it", "v03.2.2"},
	{"warehouse", "dented box photo for the courier", "v04.1.2"},
	{"warehouse", "dangerous goods from customers", "v04.2.2"},
	{"warehouse", "freeze location before counting", "v05.1.1"},
	{"warehouse", "avoid bias when counting stock", "v05.1.2"},
	{"warehouse", "what if the count does not match the system", "v05.2.1"},
	{"warehouse", "how much can a manager sign off", "v05.2.2"},
	{"clinic", "can I chew gum before surgery", "v06.1.2"},
	{"clinic", "is water allowed in the morning", "v06.1.1"},
	{"clinic", "which medicines should I hold before the operation", "v06.2.1"},
	{"clinic", "what if my sugar is too low", "v06.2.2"},
	{"clinic", "signs of infection after knee surgery", "v07.1.1"},
	{"clinic", "how to stop the ache after the operation", "v07.1.2"},
	{"clinic", "will I get a clot", "v07.2.1"},
	{"clinic", "what does my insurer's letter mean", "v08.1.2"},
	{"clinic", "cannot afford the whole bill", "v08.2.1"},
	{"clinic", "documents needed for charity care", "v08.2.2"},
}
