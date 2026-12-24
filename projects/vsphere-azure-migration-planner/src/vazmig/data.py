"""Invented sample estate: a vCenter inventory export for a plant data center."""

HEADER = ("name,power,os,vcpu,ram_gb,disk_gb,cpu_p95,mem_p95,vlan,role,depends_on,restore_tested_days,note")

VLANS = {
    "app": "10.20.10.0/24",
    "data": "10.20.20.0/24",
    "files": "10.20.30.0/24",
    "plant": "10.20.40.0/24",
    "identity": "10.20.5.0/24",
    "users": "10.30.0.0/16",
}

ROWS = """\
dc-01,on,Windows Server 2022,4,16,120,22,48,identity,domain-controller,,21,
erp-app-01,on,Windows Server 2019,8,32,220,31,55,app,app,erp-sql-01:1433;fs-01:445;dc-01:389,30,
erp-app-02,on,Windows Server 2019,8,32,220,28,52,app,app,erp-sql-01:1433;fs-01:445;dc-01:389,30,
erp-sql-01,on,Windows Server 2019,16,128,2400,44,71,data,sql,dc-01:389,14,
portal-web-01,on,Ubuntu 22.04,4,8,60,12,34,app,web,portal-api-01:8443,40,
portal-api-01,on,Ubuntu 22.04,4,16,80,18,41,app,web,erp-sql-01:1433;dc-01:636,40,
report-01,on,Windows Server 2016,8,64,500,9,27,app,app,erp-sql-01:1433;fs-01:445,45,
fs-01,on,Windows Server 2019,4,16,4200,11,38,files,fileserver,dc-01:445,12,
grower-sync-01,on,Ubuntu 20.04,2,8,100,15,39,app,web,erp-sql-01:1433,150,
label-print-01,on,Windows Server 2012 R2,2,8,90,8,31,plant,app,erp-sql-01:1433,200,prints case labels for the packing line
scale-gw-01,on,Windows Server 2016,2,4,60,14,40,plant,app,mes-01:5000,60,USB license dongle for the truck scale software
mes-01,on,Windows Server 2019,8,32,400,35,58,plant,app,erp-sql-01:1433;dc-01:389,25,line controllers need a reply within 5 ms
historian-01,on,Windows Server 2019,8,64,1800,29,62,plant,sql,mes-01:5000,25,collects sensor readings from the line
badge-01,on,Windows Server 2016,2,8,80,6,29,app,app,dc-01:389,90,the door readers in the building talk to this box directly
build-01,on,Ubuntu 22.04,8,16,300,47,44,app,app,,120,
old-ftp-01,off,Windows Server 2008 R2,2,4,200,0,0,files,fileserver,,400,nobody has logged in since spring
"""

SAMPLE_CSV = HEADER + "\n" + ROWS

CLUSTER = {"hosts": 6, "cores_per_host": 32, "ram_gb_per_host": 512}
