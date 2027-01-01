"""Compares this project's SELinux reader with the real tools on random policies.

Each round writes a random .te file, expands it with m4, compiles it with checkpolicy and reads the
compiled rules back. The project's own reader gets the same file. Both must refuse it, or both
must allow the same pairs.

Left out on purpose: a neverallow whose target is a set with self and another type. checkpolicy 3.5
looks only at self there and misses "allow b a" under "neverallow b { self a }". This project refuses it.

Needs m4 and checkpolicy (apt-get install m4 checkpolicy) and build/libs/app.jar.
Usage: python3 tools/compare_with_checkpolicy.py [rounds] [seed]
"""
import concurrent.futures
import pathlib
import random
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
MACROS = """define(`userdebug_or_eng', ifelse(target_build_variant, `userdebug', $1, `'))dnl
define(`full_treble_only', $1)dnl
define(`not_full_treble', `')dnl
define(`app_domain', `typeattribute $1 appdomain;')dnl
define(`binder_use', `allow $1 servicemanager:binder { call transfer };')dnl
define(`binder_call', `allow $1 $2:binder { call transfer };
allow $2 $1:binder transfer;')dnl
define(`add_service', `allow $1 $2:service_manager { add find };
neverallow { domain -$1 } $2:service_manager add;')dnl
"""
HEAD = """class binder
class service_manager
sid kernel
class binder { call transfer }
class service_manager { add find list }
"""
TAIL = """
type kernel_t;
role r;
role r types { kernel_t };
user u roles { r };
sid kernel u:r:kernel_t
"""
DOMAINS = ["d0", "d1", "d2", "untrusted_app", "priv_app", "platform_app", "shell", "system_server"]
SERVICES = ["s0", "s1", "s2"]
DOMAIN_ATTRS = ["domain", "appdomain", "coredomain", "untrusted_app_all"]
SERVICE_ATTRS = ["app_api_service", "system_api_service", "system_server_service", "protected_service", "service_manager_type"]


def name_set(r, names, attrs, complement=0.1):
    pick = r.sample(names + attrs, r.randint(1, 3))
    if len(pick) == 1 and r.random() < 0.7:
        return pick[0]
    minus = ["-" + n for n in r.sample(names, r.randint(0, 2)) if n not in pick]
    return ("~" if not minus and r.random() < complement else "") + "{ " + " ".join(pick + minus) + " }"


def rule(r, kind):
    complement = 0.01 if kind == "allow" else 0.15
    source = name_set(r, DOMAINS, DOMAIN_ATTRS, complement)
    if r.random() < 0.4:
        target = r.choice([name_set(r, DOMAINS, DOMAIN_ATTRS, complement), "self", "{ self d1 }" if kind == "allow" else "self"])
        cls, perms = "binder", ["call", "transfer"]
    else:
        target, cls, perms = name_set(r, SERVICES, SERVICE_ATTRS, complement), "service_manager", ["add", "find", "list"]
    if kind == "allow" and cls == "service_manager" and r.random() < 0.8:
        perms = ["find", "list"]  # adding breaks the platform's own neverallow rules, so it stays rare
    perm = r.choice(perms + ["{ " + " ".join(r.sample(perms, 2)) + " }", "*", "~" + r.choice(perms)] if len(perms) != 2 or cls == "binder" else perms + ["{ find list }"])
    return f"{kind} {source} {target}:{cls} {perm};"


def policy(r):
    out = [f"type {d}, domain{r.choice(['', ', coredomain', ', untrusted_app_all'])};" for d in DOMAINS[:3]]
    out += [f"type {s}, service_manager_type" + "".join(", " + a for a in r.sample(SERVICE_ATTRS[:4], r.randint(0, 2))) + ";" for s in SERVICES]
    for _ in range(r.randint(1, 5)):
        line = rule(r, "allow")
        out.append(f"userdebug_or_eng(`\n  {line}\n')" if r.random() < 0.25 else line)
    out += [rule(r, "neverallow") for _ in range(r.choice([0, 0, 0, 1, 1, 2]))]
    out += r.sample(["app_domain(d0)", "binder_use(d1)", "binder_call(d1, d2)", "add_service(d2, s1)", "typeattribute d1 appdomain;",
                     "dontaudit d0 s0:service_manager find;"], r.randint(0, 3))
    if r.random() < 0.05:
        out.append("allow ghost s0:service_manager find;")
    return "\n".join(out) + "\n"


def real(te, build):
    conf = te.with_suffix(f".{build}.conf")
    base = (ROOT / "src/main/resources/base/policy.te").read_text()
    text = subprocess.run(["m4", "-D", f"target_build_variant={build}"], input=MACROS + base + te.read_text(),
                          capture_output=True, text=True, check=True).stdout
    conf.write_text(HEAD + text + TAIL)
    binary = te.with_suffix(f".{build}.bin")
    done = subprocess.run(["checkpolicy", "-o", str(binary), str(conf)], capture_output=True, text=True)
    if done.returncode:
        if not re.search(r"neverallow|unknown type|duplicate|not allowed in this type", done.stderr + done.stdout):
            sys.exit(f"checkpolicy failed for another reason on {te}:\n{done.stderr}{done.stdout}")
        return {"refused"}
    back = te.with_suffix(f".{build}.back")
    subprocess.run(["checkpolicy", "-b", "-F", "-o", str(back), str(binary)], capture_output=True, check=True)
    found = back.read_text()
    members = {}
    for name, attributes in re.findall(r"^typeattribute (\w+) ([\w, ]+);", found, re.M):
        for attribute in attributes.split(", "):
            members.setdefault(attribute, []).append(name)
    empty = set(re.findall(r"^attribute (\w+);", found, re.M)) - set(members)
    members |= {name: [] for name in empty}
    out = set()
    for source, target, cls, perms in re.findall(r"^allow (\S+) (\S+):(\S+) (?:\{ )?([\w ]+?)(?: \})?;", found, re.M):
        for s in members.get(source, [source]):
            for t in members.get(target, [s if target == "self" else target]):
                out |= {f"{s} {t} {cls} {p}" for p in perms.split()}
    return out


def main():
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    r = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    with tempfile.TemporaryDirectory() as folder:
        files = []
        for n in range(rounds):
            files.append(pathlib.Path(folder, f"p{n:04}.te"))
            files[-1].write_text(policy(r))
        refused = allowed = different = 0
        for build in ("user", "userdebug"):
            subprocess.run(["java", "-cp", str(ROOT / "build/libs/app.jar"), "apigate.PolicyDump", folder, build], check=True, stderr=subprocess.DEVNULL)
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                for te, want in zip(files, pool.map(lambda f: real(f, build), files)):
                    got = set(pathlib.Path(f"{te}.{build}.ours").read_text().split("\n")) - {""}
                    refused += want == {"refused"}
                    allowed += want != {"refused"}
                    if got != want:
                        different += 1
                        if different <= 3:
                            print(f"DIFFERENT ({build}):\n{te.read_text()}\nonly checkpolicy: {sorted(want - got)[:8]}\nonly here: {sorted(got - want)[:8]}\n")
        print(f"{rounds} policies on 2 builds: {refused} refused, {allowed} compiled, {different} judged differently")
        sys.exit(1 if different else 0)


if __name__ == "__main__":
    main()
