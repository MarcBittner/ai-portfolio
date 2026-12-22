#!/usr/bin/env bash
# Apply these manifests to a throwaway kind cluster, run the review once, save what happened.
#   ./kind-check.sh [app-image]     without an image, builds the stand-in in standin/
# Needs docker, kind, kubectl. Creates and deletes only its own cluster.
# Four kind nodes need fs.inotify.max_user_instances of about 512 (a host setting; not changed here).
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cluster="cr-check-$(date +%s)-$$"
work=$(mktemp -d)
export KUBECONFIG="$work/kubeconfig"
out="$here/kind-check-output.txt"
ns=cache-readiness
image=${1:-}
created=""

finish() {
  status=$?
  if [ -n "$created" ]; then
    if [ "$status" != 0 ] && kubectl get namespace $ns >/dev/null 2>&1; then
      kubectl -n $ns get pods -o wide || true
      kubectl -n $ns get events --sort-by=.lastTimestamp | tail -20 || true
    fi
    kind delete cluster --name "$cluster"
  fi
  rm -rf "$work"
  exit "$status"
}
trap finish EXIT

cat >"$work/kind.yaml" <<YAML
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
    labels: { topology.kubernetes.io/zone: zone-a }
  - role: worker
    labels: { topology.kubernetes.io/zone: zone-b }
  - role: worker
    labels: { topology.kubernetes.io/zone: zone-c }
YAML

created=1
kind create cluster --name "$cluster" --config "$work/kind.yaml" --wait 180s
# 4 GB for the whole cluster.
docker update --memory 1300m --memory-swap 1300m "$cluster-control-plane" >/dev/null
for w in worker worker2 worker3; do docker update --memory 900m --memory-swap 900m "$cluster-$w" >/dev/null; done

standin=""
if [ -z "$image" ]; then
  image=cachecheck:standin
  standin=yes
  docker build -q --provenance=false -t "$image" "$here/standin" >/dev/null
fi
kind load docker-image --name "$cluster" "$image"

mkdir "$work/k8s"
cp -r "$here/namespace.yaml" "$here/app" "$here/redis-test" "$work/k8s/"
sed -i "s|newName: .*|newName: ${image%:*}|; s|newTag: .*|newTag: ${image##*:}|" "$work/k8s/app/kustomization.yaml"

kubectl apply -f "$work/k8s/namespace.yaml"
random() { head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9'; }
# Passwords exist only in this cluster and are never printed.
random >"$work/admin"
random >"$work/review"
kubectl -n $ns create secret generic redis-test-admin --from-file=password="$work/admin" >/dev/null
kubectl -n $ns create secret generic cachecheck-redis --from-literal=username=review --from-file=password="$work/review" >/dev/null
rm "$work/admin" "$work/review"

kubectl apply -k "$work/k8s/redis-test"
kubectl -n $ns rollout status statefulset/redis-test --timeout=300s
kubectl -n $ns wait --for=condition=complete job/redis-test-create --timeout=300s

cli() { kubectl -n $ns exec redis-test-0 -- redis-cli "$@"; }
for _ in $(seq 60); do
  if cli info replication | grep -q 'slave0\|master_link_status:up' && cli cluster info | grep -q cluster_state:ok; then break; fi
  sleep 2
done

kubectl apply -k "$work/k8s/app"
kubectl -n $ns rollout status deployment/cachecheck --timeout=180s

review() { # review <job name>: run the CronJob now, print its log and result
  kubectl -n $ns create job "$1" --from=cronjob/cachecheck-review >/dev/null
  result=""
  for _ in $(seq 90); do
    [ "$(kubectl -n $ns get job "$1" -o jsonpath='{.status.succeeded}')" = 1 ] && { result=succeeded; break; }
    [ "$(kubectl -n $ns get job "$1" -o jsonpath='{.status.failed}')" = 1 ] && { result=failed; break; }
    sleep 2
  done
  kubectl -n $ns logs "job/$1" -c review
  echo "job $1: ${result:-timed out}"
}

{
  echo "# kind-check.sh, run $(date -u +%Y-%m-%dT%H:%M:%SZ) UTC"
  echo "# $(kind version | cut -d' ' -f1-2), node $(kubectl get nodes -o jsonpath='{.items[0].status.nodeInfo.kubeletVersion}')"
  echo "# image: $image${standin:+ (STAND-IN, not the product)}"
  echo
  echo "## pods and zones"
  kubectl -n $ns get pods -o custom-columns=POD:.metadata.name,NODE:.spec.nodeName,IP:.status.podIP,PHASE:.status.phase
  kubectl get nodes -L topology.kubernetes.io/zone --no-headers | awk '{print $1" "$NF}' | sed "s/$cluster/kind/"
  echo
  echo "## cluster"
  cli cluster info | grep -E 'cluster_state|cluster_slots_assigned|cluster_known_nodes|cluster_size' | tr -d '\r'
  echo
  echo "## review, all replicas up"
  review review-healthy
  echo
  # probe <namespace> <pod name> <label value or ""> <command>: run once in a restricted pod, print its log
  probe() {
    kubectl -n "$1" run "$2" --image=redis:7.4-alpine --restart=Never --quiet ${3:+--labels=app.kubernetes.io/name=$3} \
      --overrides='{"spec":{"securityContext":{"runAsNonRoot":true,"runAsUser":999,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"'"$2"'","image":"redis:7.4-alpine","command":["sh","-c","'"$4"'"],"securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]}}}]}}' >/dev/null
    kubectl -n "$1" wait --for=jsonpath='{.status.phase}'=Succeeded "pod/$2" --timeout=90s >/dev/null
    kubectl -n "$1" logs "$2"
  }
  echo "## metrics, read through the Service from the monitoring namespace"
  kubectl create namespace monitoring >/dev/null
  probe monitoring scraper "" "wget -qO- -T 10 http://cachecheck.$ns:8080/metrics"
  echo
  echo "## network policy: redis-cli ping, 8 second limit (exit 0 means it got through)"
  ping="timeout 8 redis-cli -h redis-test-0.redis-test.$ns ping >/dev/null 2>&1; r=\$?; [ \$r = 1 ] && r=0; echo exit=\$r"
  echo "control, pod labelled cachecheck: $(probe $ns allowed cachecheck "$ping")"
  echo "pod without the label:            $(probe $ns outsider "" "$ping")"
  echo
  echo "## scale the test cluster to 3 pods: the replicas go away"
  kubectl -n $ns scale statefulset/redis-test --replicas=3
  kubectl -n $ns wait --for=delete pod/redis-test-3 pod/redis-test-4 pod/redis-test-5 --timeout=120s >/dev/null
  sleep 15
  echo
  echo "## review, replicas gone (the Job should fail)"
  review review-degraded
} 2>&1 | sed "s/$cluster/kind/g" | tee "$out"
