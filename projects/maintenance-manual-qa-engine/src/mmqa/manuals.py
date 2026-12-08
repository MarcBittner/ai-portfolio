"""Synthetic maintenance manuals (fictional equipment). A section is a procedure, a table or plain text."""

DOCS = {
    "HPU": "HPU-200 Hydraulic Power Unit, Service Manual",
    "GBX": "GBX-40 Gearbox, Field Guide",
    "SB": "Safety Bulletin SB-12",
}

SECTIONS = [
    {"doc": "HPU", "sec": "3.1", "title": "Replace the return-line filter", "page": 34, "kind": "procedure", "lines": [
        "WARNING: Stop the unit and release stored pressure before opening the filter housing. Pressurised oil can penetrate skin.",
        "1. Lock out the unit (see SB-12 section 1) and wait 10 minutes for the oil to cool below 50 C.",
        "2. Place a drip tray under filter housing FH-2 and unscrew the housing by hand.",
        "3. Remove the used element HF-2210 and clean the housing seat with a lint-free cloth.",
        "4. Fit a new element HF-2210 with a new O-ring; wet the O-ring with clean ISO VG 46 oil.",
        "5. Tighten the housing to 25 N·m. Do not use a wrench above 25 N·m.",
        "6. Restart the unit and check for leaks for 5 minutes; then reset the filter hour counter.",
    ]},
    {"doc": "HPU", "sec": "3.2", "title": "Bleed the hydraulic circuit", "page": 36, "kind": "procedure", "lines": [
        "1. Fill the reservoir to the upper mark on the sight glass with ISO VG 46 oil.",
        "2. Open bleed screw BS-4 on the pump head by half a turn.",
        "3. Run the pump at idle speed (600 rpm) until oil without bubbles flows from BS-4, about 3 minutes.",
        "4. Close BS-4 and tighten to 8 N·m.",
        "5. Raise speed to 1500 rpm for 2 minutes and top up the reservoir if the level drops below the lower mark.",
    ]},
    {"doc": "HPU", "sec": "3.3", "title": "Replace the pump shaft seal", "page": 41, "kind": "procedure", "lines": [
        "WARNING: Depressurise the circuit and lock out the unit before removing the pump cover. The pump cover is held by a stored spring load.",
        "1. Drain the reservoir to the lower mark and disconnect the pump from the motor coupling.",
        "2. Remove the six cover bolts and the pump cover.",
        "3. Press out the old shaft seal and clean the bore. Do not scratch the bore.",
        "4. Press in the new seal from kit SK-118 with the lip facing the pump.",
        "5. Refit the cover and tighten the six cover bolts to 48 N·m in a cross pattern.",
        "6. Reconnect the coupling, bleed the circuit (section 3.2) and run for 10 minutes at 1500 rpm, then check for leaks.",
    ]},
    {"doc": "HPU", "sec": "4.1", "title": "Fault codes", "page": 52, "kind": "table",
     "caption": "HPU-200 fault codes", "header": ["Code", "Meaning", "Action"], "rows": [
         ["E-212", "Oil temperature above 85 C", "Check cooler fan CF-30 and the cooler fins; clean or replace the fan."],
         ["E-309", "Filter differential pressure high", "Replace the return-line filter element HF-2210 (section 3.1)."],
         ["E-417", "Reservoir level low", "Check for leaks, then top up with ISO VG 46 oil to the upper mark."],
         ["E-504", "Pump pressure below 150 bar", "Check the setting of relief valve RV-77, then inspect the pump shaft seal (section 3.3)."],
     ]},
    {"doc": "HPU", "sec": "4.2", "title": "Torque specifications", "page": 53, "kind": "table",
     "caption": "HPU-200 torque specifications", "header": ["Part", "Fastener", "Torque"], "rows": [
         ["HF-2210", "filter housing", "25 N·m"],
         ["SK-118", "pump cover bolts (6)", "48 N·m"],
         ["RV-77", "relief valve locknut", "35 N·m"],
         ["CF-30", "cooler fan mount bolts", "12 N·m"],
         ["BS-4", "bleed screw", "8 N·m"],
     ]},
    {"doc": "HPU", "sec": "5.1", "title": "Preventive maintenance schedule", "page": 58, "kind": "table",
     "caption": "HPU-200 maintenance intervals", "header": ["Interval", "Task", "Detail"], "rows": [
         ["500 h", "Inspect return-line filter", "Replace element HF-2210 if the clogging indicator is red."],
         ["2000 h", "Change hydraulic oil", "Use ISO VG 46 oil, 38 L; also replace the filter element HF-2210."],
         ["4000 h", "Replace pump shaft seal", "Use seal kit SK-118, see section 3.3."],
     ]},
    {"doc": "HPU", "sec": "5.2", "title": "Hydraulic oil specification", "page": 59, "kind": "text", "lines": [
        "Use ISO VG 46 mineral hydraulic oil. The reservoir holds 38 L. "
        "Change the oil when the water content exceeds 0.1 percent or when the oil is darker than the reference chart.",
        "Never mix mineral and synthetic oils in the same circuit.",
    ]},
    {"doc": "GBX", "sec": "2.1", "title": "Change the gear oil", "page": 12, "kind": "procedure", "lines": [
        "WARNING: Gear oil can be above 90 C after operation. Let the gearbox cool for 30 minutes and wear heat-resistant gloves.",
        "1. Lock out the drive (see SB-12 section 1).",
        "2. Place a 6 L container under drain plug DP-1 and remove the plug.",
        "3. Let the oil drain for 15 minutes and clean the magnetic plug.",
        "4. Refit drain plug DP-1 with a new washer and tighten to 60 N·m.",
        "5. Fill 4.5 L of 75W-90 synthetic gear oil through fill port FP-2 until oil reaches the level plug.",
        "6. Run the gearbox unloaded for 5 minutes and recheck the level.",
    ]},
    {"doc": "GBX", "sec": "2.2", "title": "Vibration check", "page": 15, "kind": "procedure", "lines": [
        "1. Run the gearbox at rated speed for 20 minutes until the temperature is stable.",
        "2. Measure vibration velocity in mm/s RMS at bearing housing BH-2 in the radial direction.",
        "3. Compare with the limits: below 4.5 mm/s is normal, 4.5 to 7.1 mm/s needs a re-check in 100 hours, above 7.1 mm/s triggers fault G-205.",
        "4. If G-205 is active, inspect the bearings and the shaft alignment before returning to service.",
    ]},
    {"doc": "GBX", "sec": "3.1", "title": "Fault codes", "page": 22, "kind": "table",
     "caption": "GBX-40 fault codes", "header": ["Code", "Meaning", "Action"], "rows": [
         ["G-101", "Oil temperature above 95 C", "Reduce load, check the oil level and the cooling air path."],
         ["G-205", "Bearing vibration above 7.1 mm/s", "Stop the drive and follow the vibration check (section 2.2)."],
         ["G-330", "Oil pressure below 1.2 bar", "Check the oil level and replace the oil filter OF-9."],
     ]},
    {"doc": "GBX", "sec": "3.2", "title": "Torque specifications", "page": 23, "kind": "table",
     "caption": "GBX-40 torque specifications", "header": ["Part", "Fastener", "Torque"], "rows": [
         ["DP-1", "drain plug", "60 N·m"],
         ["FP-2", "fill port plug", "40 N·m"],
         ["BH-2", "bearing housing bolts", "85 N·m"],
         ["OF-9", "oil filter canister", "30 N·m"],
     ]},
    {"doc": "SB", "sec": "1", "title": "Lockout and tagout before service", "page": 4, "kind": "procedure", "lines": [
        "WARNING: Never start service work before the energy sources are locked out and verified at zero.",
        "1. Stop the equipment with the normal stop control.",
        "2. Open and lock the main isolator; attach your personal tag and lock.",
        "3. Release stored energy: depressurise hydraulic circuits and block moving parts.",
        "4. Try to start the equipment to confirm that it cannot move, then return the controls to off.",
    ]},
    {"doc": "SB", "sec": "2", "title": "Hot oil handling and protective equipment", "page": 6, "kind": "text", "lines": [
        "Wear heat-resistant gloves, safety glasses and a face shield when handling oil above 50 C. "
        "Collect spills at once with absorbent pads and dispose of used oil as hazardous waste.",
    ]},
]
