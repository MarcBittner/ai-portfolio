"""Matches pasted kubectl, runtime or application output to a likely cause and the next command."""

import re

RULES = [
    (r"no space left on device", "The disk on the kit is full",
     "Free space before importing again. Old release images are usually the largest item.",
     "df -h /var/lib && crictl rmi --prune"),
    (r"exec format error", "Image built for a different processor",
     "Carry the build that matches this kit, or leave the service out.",
     "uname -m && skopeo inspect docker-archive:images/<image>.tar | grep Architecture"),
    (r"ImagePullBackOff|ErrImagePull|Failed to pull image", "The cluster cannot get an image",
     "On a closed network every image must be in the kit registry and every manifest must point there.",
     "kubectl -n platform get deploy -o jsonpath='{..image}'"),
    (r"no matches for kind", "Manifest uses an API version this cluster has removed",
     "Change the apiVersion in the manifest, then apply again.", "kubectl api-resources && kubectl version"),
    (r"column .* does not exist|relation .* does not exist", "A database migration was skipped",
     "Run the missing migration before starting the new version.",
     "kubectl -n platform exec deploy/track-store -- psql -U app -c '\\d tracks'"),
    (r"no such host|could not resolve|Name or service not known", "A name does not resolve on this network",
     "Check the cluster DNS entry, or add the other system's address for this site.",
     "kubectl -n platform run dns --rm -it --image=<kit registry>/busybox -- nslookup <host>"),
    (r"x509|certificate (has expired|signed by unknown authority)", "Certificate is not trusted or out of date",
     "Check the clock first: a kit that sat powered off often has the wrong time. Then load the site CA.",
     "date -u && openssl s_client -connect <host>:443 -showcerts </dev/null"),
    (r"connection refused", "Reached the host, but nothing is listening on the port",
     "Check the service is running and the port matches.", "kubectl -n platform get endpoints"),
    (r"i/o timeout|timed out|context deadline exceeded", "Traffic is being dropped on the way",
     "Look at network policy, the host firewall and the route to the other system.",
     "kubectl -n platform get networkpolicy && ip route"),
    (r"OOMKilled", "A container ran out of memory", "Raise its memory limit or reduce what it loads.",
     "kubectl -n platform describe pod <pod> | grep -A5 'Last State'"),
    (r"unbound immediate PersistentVolumeClaims|pod has unbound", "Storage was never attached",
     "The storage class in the chart does not exist on this cluster.", "kubectl get storageclass,pvc -A"),
]


def diagnose(text: str) -> list:
    found = []
    lines = text.splitlines()
    for pattern, cause, advice, command in RULES:
        evidence = next((ln.strip() for ln in lines if re.search(pattern, ln, re.IGNORECASE)), None)
        if evidence:
            found.append({"cause": cause, "advice": advice, "command": command, "line": evidence[:240]})
    return found
