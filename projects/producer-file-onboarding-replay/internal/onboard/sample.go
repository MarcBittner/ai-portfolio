package onboard

// All carriers, people, numbers and sales are invented.

type Carrier struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	File  string `json:"file"`
	Delim string `json:"-"`
	Text  string `json:"text"`
}

var Carriers = []Carrier{
	{ID: "granite", Name: "Granite Mutual", File: "AGT_EXTRACT_1130.csv", Delim: ",", Text: `AGENT_NO,AGENT_NAME,NPN,LIC_STATES,LOA,CONTRACT_LVL,UPLINE_NO,EFF_DT
GM100,"Okafor, Dana",18400231,CA;NV;AZ,L;P;C,3,,01/15/2023
GM101,"Reyes, Marco",19022417,CA,L,2,GM100,03/22/2023
GM102,"Lind, Priya",17755620,CA;OR,L;AH,2,GM100,06/30/2023
GM103,"Boateng, Sam",20114983,NV,P;C,1,GM101,09/18/2023
GM104,"Haddad, June",18890345,AZ;NM,AH,1,GM100,11/27/2023
GM105,"Novak, Eli",19637702,WA;OR,L;P,2,GM102,02/14/2024
GM106,"Santos, Rina",20450119,TX,AH;L,1,GM102,05/29/2024
GM107,"Cho, Aaron",2O7731,CA,P,1,GM101,08/19/2024
`},
	{ID: "cedar", Name: "Cedar Life & Health", File: "producer_roster.txt", Delim: "|", Text: `Writing No.|Producer|National Producer Number|Appointed In|Products|Tier|Reports To|Start
C-9001|Imani Walsh|16620984|NY, NJ|Term Life, Health|Agency||2022-04-18
C-9002|Theo Brandt|17348851|NY|Term Life|Senior|C-9001|2022-10-24
C-9003|Lucia Ferrer|18273046|NJ, PA|Health|Associate|C-9001|2023-07-31
C-9004|Owen Pike|19155287|PA|Whole Life, Health|Associate|C-9002|2024-01-16
C-9005|Mei Tanaka|20038712|NY, PA|Term Life|Senior|C-9001|2024-09-23
`},
}

type Sale struct {
	ID       string `json:"id"`
	Carrier  string `json:"carrier"`
	Producer string `json:"producer"`
	State    string `json:"state"`
	Line     string `json:"line"`
	Premium  int    `json:"premium"`
}

var Sales = []Sale{
	{"S-01", "granite", "GM100", "CA", "property", 18400},
	{"S-02", "granite", "GM101", "CA", "life", 22000},
	{"S-03", "granite", "GM102", "OR", "health", 14500},
	{"S-04", "granite", "GM102", "CA", "life", 9800},
	{"S-05", "granite", "GM103", "NV", "casualty", 7600},
	{"S-06", "granite", "GM104", "NM", "health", 12200},
	{"S-07", "granite", "GM105", "WA", "property", 16700},
	{"S-08", "granite", "GM106", "TX", "health", 8900},
	{"S-09", "granite", "GM101", "NV", "life", 5400},
	{"S-10", "granite", "GM105", "OR", "life", 11300},
	{"S-11", "cedar", "C-9001", "NY", "life", 31000},
	{"S-12", "cedar", "C-9002", "NY", "life", 12800},
	{"S-13", "cedar", "C-9003", "PA", "health", 9400},
	{"S-14", "cedar", "C-9004", "PA", "life", 6700},
	{"S-15", "cedar", "C-9005", "PA", "life", 15200},
}

// Initial is the mapping a rushed first onboarding left live for Granite: one line code is missing
// and contract level 2 is read as the wrong level.
func Initial() map[string]Mapping {
	m := Fixed()
	delete(m.LineCodes, "AH")
	m.LevelCodes["2"] = "agent"
	return map[string]Mapping{"granite": m}
}

// Fixed is the correct Granite mapping.
func Fixed() Mapping {
	return Mapping{
		Columns: map[string]string{
			"producer_id": "AGENT_NO", "name": "AGENT_NAME", "npn": "NPN", "states": "LIC_STATES",
			"lines": "LOA", "level": "CONTRACT_LVL", "upline": "UPLINE_NO", "effective": "EFF_DT",
		},
		LineCodes:  map[string]string{"L": "life", "P": "property", "C": "casualty", "AH": "health"},
		LevelCodes: map[string]string{"1": "agent", "2": "senior_agent", "3": "general_agency"},
		DateFormat: "MM/DD/YYYY",
	}
}
