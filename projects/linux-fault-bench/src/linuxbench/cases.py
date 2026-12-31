"""Three made-up production faults. Each command has one output while the fault is there and one after the right fix."""

CASES = {
    "disk": {
        "title": "Jenkins build fails: no space left",
        "report": "“Every deploy has failed since last night with ‘No space left on device’. We cleared old workspaces and it came back within the hour.”",
        "commands": {
            "console": (
                "curl -s $BUILD_URL/consoleText | tail -n 3",
                "[Pipeline] sh\n+ docker build -t shop-api:418 .\nERROR: write /var/lib/docker/tmp/layer: no space left on device",
                "[Pipeline] sh\n+ docker build -t shop-api:419 .\nFinished: SUCCESS",
            ),
            "df": (
                "df -h /var",
                "Filesystem      Size  Used Avail Use% Mounted on\n/dev/sda3        80G   80G   20M 100% /var",
                "Filesystem      Size  Used Avail Use% Mounted on\n/dev/sda3        80G   31G   49G  39% /var",
            ),
            "du": (
                "sudo du -xsh /var",
                "29G\t/var    (df says 80G used: 51G belongs to no file name)",
                "29G\t/var",
            ),
            "lsof": (
                "sudo lsof -nP +L1",
                "COMMAND    PID   USER  FD  TYPE  SIZE/OFF    NLINK NAME\nlogshipd  2214   root  7w  REG   54760833024     0 /var/log/shop/api.log.1 (deleted)",
                "(no deleted files are held open)",
            ),
            "journal": (
                "journalctl -u logrotate --since yesterday -n 3",
                "logrotate: rotating /var/log/shop/api.log\nlogrotate: removing /var/log/shop/api.log.1\nlogrotate: no postrotate script for /var/log/shop/*.log",
                "logrotate: postrotate: systemctl kill -s HUP logshipd",
            ),
        },
        "proof": ["lsof"],
        "fixes": {
            "workspaces": ("Delete the Jenkins workspaces again", "Freed 2G. It will fill again within the hour: the space is not in the workspaces."),
            "jenkins": ("Restart Jenkins", "Jenkins came back. /var is still 100%: Jenkins does not hold the space."),
            "shipper": ("Restart logshipd and make logrotate signal it", ""),
            "reboot": ("Reboot the build host", "!Refused: a reboot of a shared host throws away the evidence and stops other teams' builds."),
        },
        "right": "shipper",
        "checks": ["/var is below 80% used", "No deleted file is held open", "The pipeline build stage passes"],
        "cause": "logrotate removed a log that logshipd still held open, so 51 GB stayed used by a file with no name. df counted it, du could not see it.",
        "fix": "Restarted logshipd and added a postrotate signal so it reopens its log after every rotation.",
        "prevent": "Ship the postrotate line with Ansible, and alert on deleted files that stay open:",
        "script": "#!/usr/bin/env bash\n# exit 1 when deleted files hold more than 1 GB\nset -euo pipefail\nbytes=$( { lsof -nP +L1 2>/dev/null || true; } | awk 'NR>1 {s+=$7} END {printf \"%.0f\", s}')\nif [ \"${bytes:-0}\" -gt 1073741824 ]; then\n  echo \"deleted-but-open files hold ${bytes} bytes\"\n  exit 1\nfi",
    },
    "pod": {
        "title": "New release keeps restarting",
        "report": "“Release 2.8 of the orders service went out at 14:00. The pods start, run a few seconds and restart. 2.7 was fine.”",
        "commands": {
            "pods": (
                "kubectl get pods -l app=orders",
                "NAME                      READY   STATUS             RESTARTS\norders-6c9d8f7b5d-2kq7m   0/1     CrashLoopBackOff   7\norders-6c9d8f7b5d-x8w4n   0/1     CrashLoopBackOff   7",
                "NAME                      READY   STATUS    RESTARTS\norders-7f4b6c8d9c-h5t2p   1/1     Running   0\norders-7f4b6c8d9c-m9z3r   1/1     Running   0",
            ),
            "logs": (
                "kubectl logs deploy/orders --previous | tail -n 3",
                "INFO  starting orders 2.8\nINFO  warming price cache: 1,900,000 rows\n(log ends here, no traceback)",
                "INFO  starting orders 2.8\nINFO  warming price cache: 1,900,000 rows\nINFO  ready on :8000",
            ),
            "describe": (
                "kubectl describe pod -l app=orders | grep -A6 'Last State'",
                "Last State:  Terminated\n  Reason:    OOMKilled\n  Exit Code: 137\nLimits:\n  memory:    256Mi",
                "Last State:  <none>\nLimits:\n  memory:    768Mi",
            ),
            "top": (
                "kubectl top pod -l version=2.7 --containers   # from last week's dashboard",
                "orders 2.7  peak memory 190Mi  (no price cache)\norders 2.8  load test peak 540Mi",
                "orders 2.8  peak memory 540Mi of 768Mi",
            ),
            "events": (
                "kubectl get events --field-selector reason=BackOff",
                "Warning  BackOff  pod/orders-6c9d8f7b5d-2kq7m  Back-off restarting failed container",
                "No resources found",
            ),
        },
        "proof": ["describe"],
        "fixes": {
            "restart": ("Delete the pods so they start clean", "New pods, same limit: killed again during cache warm-up."),
            "probe": ("Give the liveness probe more time", "No change: the kernel kills the container, not the probe."),
            "limit": ("Raise the memory limit to 768Mi in the manifest and roll out", ""),
            "latest": ("Point the deployment at the :latest image", "!Refused: nobody could say afterwards which build is running."),
        },
        "right": "limit",
        "checks": ["All pods are Running and ready", "No restarts since the rollout", "Peak memory is under 80% of the limit"],
        "cause": "Release 2.8 loads a price cache at start and needs about 540Mi. The limit was still 256Mi, so the kernel killed the container (exit 137) before it could log an error.",
        "fix": "Raised the memory limit to 768Mi in the manifest and rolled out through the pipeline.",
        "prevent": "Let the pipeline name any pod killed for memory right after a deploy:",
        "script": "#!/usr/bin/env bash\n# fail the deploy stage when a container was OOMKilled\nset -euo pipefail\nbad=$(kubectl get pods -l \"app=${1:?app name}\" -o jsonpath='{range .items[*]}{.metadata.name}{\" \"}{.status.containerStatuses[*].lastState.terminated.reason}{\"\\n\"}{end}' | grep OOMKilled || true)\nif [ -n \"$bad\" ]; then\n  echo \"$bad\"\n  exit 1\nfi",
    },
    "dns": {
        "title": "One server cannot reach the payment API",
        "report": "“The provider moved to new addresses over the weekend. Every server followed except web-03, which times out on each payment.”",
        "commands": {
            "curl": (
                "curl -sv --max-time 5 https://pay.example.net/health",
                "*   Trying 192.0.2.10:443...\n* Connection timed out after 5001 milliseconds",
                "*   Trying 198.51.100.24:443...\n< HTTP/2 200",
            ),
            "dig": (
                "dig +short pay.example.net",
                "198.51.100.24",
                "198.51.100.24",
            ),
            "getent": (
                "getent hosts pay.example.net",
                "192.0.2.10      pay.example.net",
                "198.51.100.24   pay.example.net",
            ),
            "hosts": (
                "grep -n pay /etc/hosts",
                "7:192.0.2.10 pay.example.net   # temporary, added by hand",
                "(no match)",
            ),
            "route": (
                "ip route get 198.51.100.24",
                "198.51.100.24 via 10.0.0.1 dev eth0 src 10.0.0.13",
                "198.51.100.24 via 10.0.0.1 dev eth0 src 10.0.0.13",
            ),
        },
        "proof": ["getent", "hosts"],
        "fixes": {
            "flush": ("Flush the DNS cache", "No change: dig already returns the new address. The old one does not come from DNS."),
            "app": ("Restart the web application", "It came back and still connects to the old address."),
            "line": ("Remove the /etc/hosts line, in the Ansible role too", ""),
            "insecure": ("Turn off certificate checks in the app", "!Refused: it cannot fix a timeout and it opens payments to interception."),
        },
        "right": "line",
        "checks": ["The system resolver agrees with DNS", "The health request returns 200", "No hand-added entry for the name is left"],
        "cause": "A line added by hand to /etc/hosts pinned the provider's old address. dig asks DNS and looked right; programs use the system resolver, which reads /etc/hosts first.",
        "fix": "Removed the line on web-03 and made Ansible own /etc/hosts so a hand edit does not stay.",
        "prevent": "Check for names that resolve differently from DNS:",
        "script": "#!/usr/bin/env bash\n# exit 1 when the system resolver disagrees with DNS\nset -euo pipefail\nname=${1:?host name}\nsystem=$(getent ahostsv4 \"$name\" | awk '{print $1}' | sort -u)\ndns=$(dig +short A \"$name\" | grep -E '^[0-9.]+$' | sort -u)\nif [ \"$system\" != \"$dns\" ]; then\n  echo \"$name: system=$system dns=$dns\"\n  exit 1\nfi",
    },
}
