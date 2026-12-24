# Claims

- "27 invented companies in 10 themes with a seeded 60-month price history." | src/index_chat/data.py:6 | printed len(UNIVERSE), len(THEMES), MONTHS: 27 10 60
- "sessions are kept in memory, up to 500 of them with 30 versions each, and are lost on restart." | src/index_chat/api.py:17 | read MAX_SESSIONS and MAX_VERSIONS
- "starts at 1000 after a 12-month warm-up so momentum has data." | src/index_chat/backtest.py:8 | read START_MONTH and BASE
- "Six numbered rules written from the stored settings" | src/index_chat/methodology.py | read rulebook(): six lines
- "Index level over four years, with metrics compared to the previous version" | src/index_chat/backtest.py:8 | months 12 to 59 of 60
