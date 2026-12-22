# Sandbox stand-in for: w32tm /resync /computer:DC02
Sync-DomainControllerClock -ComputerName DC02
# Sandbox stand-in for: repadmin /syncall DC02 /AdeP
Sync-ADDomain -Source DC01 -Destination DC02
