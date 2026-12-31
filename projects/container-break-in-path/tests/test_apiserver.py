"""The same questions put to a real Kubernetes API server, with the same files.

Needs KUBEBUILDER_ASSETS: a folder holding etcd and kube-apiserver (ci.sh fetches
one). No pods run, so network rules are only validated here, not enforced.
"""

import json
import os
import socket
import ssl
import subprocess
import time
import urllib.error
import urllib.request

import pytest
import yaml

from breakin import engine, fixes
from breakin.files import load, original

ASSETS = os.environ.get("KUBEBUILDER_ASSETS")
pytestmark = pytest.mark.skipif(not ASSETS, reason="KUBEBUILDER_ASSETS is not set")

PATHS = {"ServiceAccount": "/api/v1/namespaces/shop/serviceaccounts",
         "Secret": "/api/v1/namespaces/shop/secrets",
         "Role": "/apis/rbac.authorization.k8s.io/v1/namespaces/shop/roles",
         "RoleBinding": "/apis/rbac.authorization.k8s.io/v1/namespaces/shop/rolebindings",
         "Deployment": "/apis/apps/v1/namespaces/shop/deployments",
         "CronJob": "/apis/batch/v1/namespaces/shop/cronjobs",
         "NetworkPolicy": "/apis/networking.k8s.io/v1/namespaces/shop/networkpolicies"}


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Cluster:
    def __init__(self, port, cert):
        self.url = f"https://127.0.0.1:{port}"
        context = ssl.create_default_context(cafile=cert)
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))

    def call(self, method, path, body=None, as_account=None):
        headers = {"Authorization": "Bearer test-admin", "Content-Type": "application/json"}
        if as_account:
            headers["Impersonate-User"] = f"system:serviceaccount:shop:{as_account}"
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.url + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=20) as answer:
                return answer.status, json.load(answer)
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")

    def create(self, doc):
        status, answer = self.call("POST", PATHS[doc["kind"]], doc)
        assert status == 201, answer

    def may(self, account, verb, group, resource, name=""):
        user = f"system:serviceaccount:shop:{account}"
        _, answer = self.call("POST", "/apis/authorization.k8s.io/v1/subjectaccessreviews", {
            "apiVersion": "authorization.k8s.io/v1", "kind": "SubjectAccessReview",
            "spec": {"user": user, "groups": ["system:serviceaccounts", "system:serviceaccounts:shop",
                                              "system:authenticated"],
                     "resourceAttributes": {"namespace": "shop", "verb": verb, "group": group,
                                            "resource": resource, "name": name}}})
        return answer["status"].get("allowed", False)


@pytest.fixture(scope="module")
def cluster(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("k8s")
    key = tmp / "sa.key"
    subprocess.run(["openssl", "genrsa", "-out", key, "2048"], check=True, capture_output=True)
    (tmp / "tokens.csv").write_text('test-admin,admin,admin,"system:masters"\n')
    port, etcd_port, peer_port = free_port(), free_port(), free_port()
    etcd_url = f"http://127.0.0.1:{etcd_port}"
    log = open(tmp / "log", "w")  # noqa: SIM115 - outlives this block, closed below
    processes = [subprocess.Popen(
        [f"{ASSETS}/etcd", f"--data-dir={tmp}/etcd", f"--listen-client-urls={etcd_url}",
         f"--advertise-client-urls={etcd_url}", f"--listen-peer-urls=http://127.0.0.1:{peer_port}",
         "--unsafe-no-fsync"], stdout=log, stderr=log)]
    processes.append(subprocess.Popen(
        [f"{ASSETS}/kube-apiserver", f"--etcd-servers={etcd_url}", "--bind-address=127.0.0.1",
         f"--secure-port={port}", f"--cert-dir={tmp}/certs", "--authorization-mode=RBAC",
         f"--token-auth-file={tmp}/tokens.csv", "--service-account-issuer=https://kubernetes.default.svc",
         f"--service-account-key-file={key}", f"--service-account-signing-key-file={key}",
         "--service-cluster-ip-range=10.0.0.0/24"], stdout=log, stderr=log))
    try:
        cert = tmp / "certs" / "apiserver.crt"
        for _ in range(120):
            time.sleep(0.5)
            try:
                c = Cluster(port, cert)
                if c.call("GET", "/api/v1/namespaces/default")[0] == 200:
                    break
            except (OSError, ValueError):
                continue
        else:
            pytest.fail((tmp / "log").read_text()[-3000:])
        assert c.call("POST", "/api/v1/namespaces",
                      {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "shop"}})[0] == 201
        texts = original()
        for name in ["accounts.yaml", "roles.yaml", "secrets.yaml", "workloads.yaml", "network.yaml"]:
            for doc in yaml.safe_load_all(texts[name]):
                c.create(doc)
        yield c
    finally:
        for process in reversed(processes):
            process.kill()
            process.wait()
        log.close()


def questions(shop):
    verbs = ["get", "list", "watch", "create", "update", "patch", "delete"]
    for account in shop.accounts:
        for name in ["", *shop.secrets]:
            for verb in verbs:
                yield account, verb, "", "secrets", name
        for group, resource in [*engine.WORKLOAD_KINDS, ("", "serviceaccounts/token")]:
            for verb in verbs:
                yield account, verb, group, resource, ""


def differences(cluster, shop):
    return [q for q in questions(shop) if cluster.may(*q) != engine.allows(shop, *q)]


def replace_roles(cluster, texts):
    for doc in yaml.safe_load_all(texts["roles.yaml"]):
        base = PATHS[doc["kind"]] + "/" + doc["metadata"]["name"]
        current = cluster.call("GET", base)[1]
        doc["metadata"]["resourceVersion"] = current["metadata"]["resourceVersion"]
        assert cluster.call("PUT", base, doc)[0] == 200


def test_the_server_answers_as_this_program_does(cluster):
    shop = load(original())
    time.sleep(1)  # the server's permission cache
    assert differences(cluster, shop) == []
    assert cluster.may("storefront", "list", "", "secrets")


def test_tokens_are_mounted_where_this_program_says(cluster):
    for workload in load(original()).workloads.values():
        pod = {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "probe"},
               "spec": {"serviceAccountName": workload.account,
                        "containers": [{"name": "c", "image": "x"}]}}
        status, made = cluster.call("POST", "/api/v1/namespaces/shop/pods?dryRun=All", pod)
        assert status == 201, made
        mounted = any(v["name"].startswith("kube-api-access") for v in made["spec"].get("volumes", []))
        assert mounted == workload.token_mounted, workload.name


def test_the_release_account_may_start_a_job_as_any_other_account(cluster):
    job = {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": "probe"},
           "spec": {"template": {"metadata": {"labels": {"tier": "backend"}},
                                 "spec": {"serviceAccountName": "db-backup", "restartPolicy": "Never",
                                          "containers": [{"name": "c", "image": "x"}]}}}}
    path = "/apis/batch/v1/namespaces/shop/jobs?dryRun=All"
    assert cluster.call("POST", path, job, as_account="deploy-bot")[0] == 201
    assert cluster.call("POST", path, job, as_account="storefront")[0] == 403


def test_after_the_change_the_server_refuses_the_list(cluster):
    path = "/api/v1/namespaces/shop/secrets"
    assert cluster.call("GET", path, as_account="storefront")[0] == 200
    texts = fixes.apply(original(), fixes.recommend(original(), "storefront").chosen)
    replace_roles(cluster, texts)
    try:
        for _ in range(50):
            if cluster.call("GET", path, as_account="storefront")[0] == 403:
                break
            time.sleep(0.1)
        assert cluster.call("GET", path, as_account="storefront")[0] == 403
        assert cluster.call("GET", path + "/orders-db-login", as_account="storefront")[0] == 403
        assert cluster.call("GET", path + "/storefront-session-key", as_account="storefront")[0] == 200
        assert differences(cluster, load(texts)) == []
    finally:
        replace_roles(cluster, original())
