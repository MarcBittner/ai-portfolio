# Claims

- "WAF rules can be tried before they block." | src/estatedesk/edge.py:35 | Rules() has mode count; live replay reads "would be blocked"
- "The action starts at count only, and the replay shows who would be hit." | src/estatedesk/static/index.html:41 | live page steps 2 and 3
- "Limit: the traffic is invented, nothing makes you try count only first, and one Cloudflare step names no count action." | src/estatedesk/edge.py:52 | read sample() and the rule action list
- "A renewed load balancer certificate that is not served is attached, not reissued." | src/estatedesk/certs.py:186 | ran fix() for portal.example.com: attach notice
- "The plan attaches the certificate ACM already holds instead of requesting one." | src/estatedesk/certs.py:178 | test_renewed_but_not_deployed_attaches_instead_of_reissuing passes
- "Limit: this needs a DNS validated ACM certificate with more days left than the alert window and a matching name, and the plan always assumes a load balancer." | src/estatedesk/certs.py:185 | fix() for portal with window 365 asks for a new certificate
- "A blocked move gets no Terraform." | src/estatedesk/accounts.py:105 | portal with 10.0.16.0/20 returns no Terraform
- "The notice and the list of blockers still appear." | src/estatedesk/accounts.py:104 | live page step 4
- "Limit: a new range is compared with account, main and shared blocks, not with other systems' ranges, so reusing the reporting system's range passes." | src/estatedesk/accounts.py:59 | portal with 10.20.32.0/20: not blocked
- "Wildcard names are matched strictly." | src/estatedesk/certs.py:46 | test_wildcard_covers_one_label passes
- "`*.example.com` covers one label, so it does not cover api.data.example.com." | src/estatedesk/certs.py:49 | same test
- "Limit: it compares names only, and does not fetch a live certificate." | src/estatedesk/certs.py:65 | read findings()
- "It shows 936 of 1176 attack requests would be blocked, and so would all 640 requests of a client's batch download." | src/estatedesk/edge.py:133 | live page step 2: 936 / 1176 and 640
- "Replays ten minutes of traffic against limits and rules, then writes WAF Terraform and Cloudflare rules" | src/estatedesk/edge.py:58 | read sample(): t under 600 seconds
- "**Rate limits:** the replay counts a sliding five minute window per address, login and API apart." | src/estatedesk/edge.py:11 | test_rate_limit_counts_a_sliding_window passes

## Not run

- Nothing skipped. Try it was done on the live address. The Run it block was run in a copy of the folder, without opening the local page in a browser.

## Pictures

pending

## Unsure

none
