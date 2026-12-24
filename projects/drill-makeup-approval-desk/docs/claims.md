# Claims and where they are proved

- "**Two web servers on one database cannot give away one seat twice.**" | src/MakeupDesk/Data/Store.cs:224 | `Two_requests_for_the_last_seat_from_two_servers_never_overfill_the_day` on SQLite and SQL Server 2022; with the lock removed the race tests fail on both
