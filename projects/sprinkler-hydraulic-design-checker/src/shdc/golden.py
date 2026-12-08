SAMPLES = [
    {"title": "Office floor: pipe too small",
     "text": "Light hazard office floor: 5 branch lines with 4 heads each, heads 12 ft apart, lines 12 ft apart. 1 inch branch lines and a 2 inch main. Water test: 85 psi static, 75 psi residual at 800 gpm."},
    {"title": "Workshop: supply too weak",
     "text": "Ordinary hazard group 2 workshop, 6 branch lines, 5 sprinklers per line, 11 ft head spacing, lines 11 ft apart, 1.5 inch branches and a 2.5 inch main. Water supply 70 psi static, 55 psi residual at 700 gpm."},
    {"title": "Storage room: heads too far apart",
     "text": "Light hazard storage room, 4 branches, 3 heads per branch, heads 16 ft apart, branches 16 ft apart, 1.5 inch branch, 2.5 inch main. 65 psi static 60 psi residual at 900 gpm."},
]

PARSE_CASES = [
    (SAMPLES[0]["text"], {"hazard": "light", "branches": 5, "heads_per_branch": 4, "head_spacing": 12, "line_spacing": 12, "branch_size": "1", "main_size": "2", "static": 85, "residual": 75, "test_flow": 800}),
    (SAMPLES[1]["text"], {"hazard": "ordinary2", "branches": 6, "heads_per_branch": 5, "head_spacing": 11, "line_spacing": 11, "branch_size": "1.5", "main_size": "2.5", "static": 70, "residual": 55, "test_flow": 700}),
    (SAMPLES[2]["text"], {"hazard": "light", "branches": 4, "heads_per_branch": 3, "head_spacing": 16, "line_spacing": 16, "branch_size": "1.5", "main_size": "2.5", "static": 65, "residual": 60, "test_flow": 900}),
    ("Ordinary hazard group 1 retail unit, three branch lines, six heads per line, 10 ft head spacing, lines 12 ft apart, 2 inch branches, 3 inch main, 80 psi static and 70 psi residual at 1000 gpm.",
     {"hazard": "ordinary1", "branches": 3, "heads_per_branch": 6, "head_spacing": 10, "line_spacing": 12, "branch_size": "2", "main_size": "3", "static": 80, "residual": 70, "test_flow": 1000}),
    ("Light hazard hotel corridor with two branch lines and 8 heads per branch, 10 ft apart heads, branches 10 ft apart, 1.25 inch branch lines, 2 inch feed main. 55 psi static, 45 psi residual at 500 gpm.",
     {"hazard": "light", "branches": 2, "heads_per_branch": 8, "head_spacing": 10, "line_spacing": 10, "branch_size": "1.25", "main_size": "2", "static": 55, "residual": 45, "test_flow": 500}),
    ("Ordinary hazard parking garage, 4 branch lines, 4 heads per line, 12 ft head spacing, 12 ft line spacing, 2 inch branch, 4 inch main, 90 psi static, 75 psi residual at 1200 gpm",
     {"hazard": "ordinary1", "branches": 4, "heads_per_branch": 4, "head_spacing": 12, "line_spacing": 12, "branch_size": "2", "main_size": "4", "static": 90, "residual": 75, "test_flow": 1200}),
    ("Light hazard school wing: six branch lines, five heads per branch, heads 13 ft apart, lines 13 ft apart, 1.5 inch branch, 3 inch main.",
     {"hazard": "light", "branches": 6, "heads_per_branch": 5, "head_spacing": 13, "line_spacing": 13, "branch_size": "1.5", "main_size": "3"}),
    ("Ordinary hazard group 2 print shop, 5 branches with 4 sprinklers each, 9 ft head spacing, 9 ft line spacing, 1.5 inch branch lines, 2.5 inch main, 75 psi static, 60 psi residual at 800 gpm.",
     {"hazard": "ordinary2", "branches": 5, "heads_per_branch": 4, "head_spacing": 9, "line_spacing": 9, "branch_size": "1.5", "main_size": "2.5", "static": 75, "residual": 60, "test_flow": 800}),
]

VERDICT_CASES = [
    {"name": "office, 1 inch branches", "params": {"branches": 5, "heads_per_branch": 4, "branch_size": "1", "main_size": "2", "static": 85, "residual": 75}, "fail": {"velocity"}, "fixable": True},
    {"name": "workshop, weak supply", "params": dict(PARSE_CASES[1][1]), "fail": {"supply", "velocity"}, "fixable": True},
    {"name": "storage, wide spacing", "params": dict(PARSE_CASES[2][1]), "fail": {"coverage"}, "fixable": False},
    {"name": "generous design", "params": {"branches": 3, "heads_per_branch": 3, "branch_size": "2", "main_size": "3"}, "fail": set(), "fixable": True},
    {"name": "undersized main", "params": {"hazard": "ordinary2", "branches": 6, "heads_per_branch": 5, "head_spacing": 10, "line_spacing": 10,
                "branch_size": "1.5", "main_size": "2", "static": 80, "residual": 70}, "fail": {"supply", "velocity"}, "fixable": True},
]
