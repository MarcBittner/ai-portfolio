AUTHOR = {"name": "Author", "uplink": "eth0", "private": "eth1", "private_up": True, "console": True}
READER = {"name": "Reader", "uplink": "ens3", "private": "ens4", "private_up": False, "console": False}

NAT_GUIDE = """# Set up a Linux host as NAT gateway and firewall

The app server has no public address. After this guide it reaches the internet through the gateway.

## Before you start

- You have a Linux server with two network interfaces, and you are root.
- The app server is 10.30.0.10 and uses 10.30.0.1 as its default gateway.

## 1. Set the private address

```bash
ip addr add 10.30.0.1/24 dev eth1
ip -4 -br addr show dev eth1
```

You should see:

```text
eth1  UP  10.30.0.1/24
```

## 2. Turn on forwarding

```bash
sysctl -w net.ipv4.ip_forward=1
```

## 3. Block all traffic by default

```bash
nft add table inet filter
nft add chain inet filter input '{ type filter hook input priority 0 ; policy drop ; }'
nft add chain inet filter forward '{ type filter hook forward priority 0 ; policy drop ; }'
```

## 4. Allow the traffic you need

```bash
nft add rule inet filter input iifname "lo" accept
nft add rule inet filter input ct state established,related accept
nft add rule inet filter input tcp dport 22 accept
nft add rule inet filter forward iifname "eth1" accept
nft add rule inet filter forward ct state established,related accept
```

## 5. Hide the private network behind the gateway

```bash
nft add table ip nat
nft add chain ip nat postrouting '{ type nat hook postrouting priority 100 ; }'
nft add rule ip nat postrouting oifname "eth0" masquerade
```

## 6. Test from the app server

```bash app
ping -c 3 203.0.113.80
```

You should see:

```text
3 packets transmitted, 3 received, 0% packet loss
```
"""

ROUTE_GUIDE = """# Send traffic for the partner network through the inspection host

The partner network is 203.0.113.0/24. The inspection host is 10.30.0.2, on the private side of the gateway.

## Before you start

- You are root on the gateway.
- `<lan>`: the private interface

## 1. Connect the gateway to the private network

```bash
ip addr add 10.30.0.1/24 dev <lan>
ip link set <lan> up
```

## 2. Add the route

```bash
ip route add 203.0.113.0/24 via 10.30.0.2
```

## 3. Check the route

```bash
ip route show
```

You should see this line:

```text
203.0.113.0/24 via 10.30.0.2 dev <lan>
```
"""

SAMPLES = [{"id": "nat", "name": "NAT gateway and firewall", "guide": NAT_GUIDE},
           {"id": "route", "name": "Route through an inspection host", "guide": ROUTE_GUIDE}]
