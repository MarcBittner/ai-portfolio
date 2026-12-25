# What backs the README

- "Leave it connected puts five plant systems in reach. Pull the plug costs $118,700 of production in 30 hours." | tests/test_plan.py:32 | `test_pulling_the_plug_by_hand`: heat treat 13 h at 6,500 plus packing 18 h at 1,900
- "The page also says what the office loses." | tests/test_plan.py:191 | `test_the_cut_names_what_else_it_closes`: office to servers by policy 10, office to dmz by policy 16
- "The program push to the machines is lost, and one job appears under By hand, in this order, due before 08:10." | src/cutoff/sample/plant.yaml:22 | page opened, files2 set to Suspected: six hours after 02:10
- "Labels and batch records are gone whatever you choose." | tests/test_plan.py:59 | `test_a_confirmed_server_is_off_whatever_you_decide`: both lost in the three choices
- "Bring back first says which connection must be back by 15:10 and which by 19:10." | src/cutoff/incident.py:233 | page opened, mes2 set to Confirmed: 13 h and 17 h after 02:10
- "The paper records now start too late, and heat treat stops for 45 minutes." | src/cutoff/incident.py:169 | page opened with one person: down 03:10 to 03:55
- "With more than 12 policies in play, it finds a cut that needs each of its policies, perhaps not the fewest." | src/cutoff/incident.py:454 | a config with 20 policies in play and 10 shared needs: cut of 3, and leaving out one of the 3 lets the malware in again
- "A line with a confirmed system of its own is down until the cleaning is done." | tests/test_plan.py:165 | `test_a_line_whose_own_machine_is_confirmed_is_down_until_the_cleaning_is_done`
