"""Runs a small real Slurm cluster under the rules this tool writes, and under the draft they replace.

Four hosts (controller, login, two nodes) live in network namespaces on one machine. Everything runs inside
private namespaces, so it is gone when the script ends. Needs root, Slurm, munge, Open MPI with mpicc, nft and ip.
Run: python lab/real_cluster.py
"""
import os
import re
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "src"))
from defaultdeny.desk import answer  # noqa: E402

HOSTS = {"ctl1": "10.20.0.2", "login1": "10.20.0.5", "cn011": "10.20.1.11", "cn012": "10.20.1.12"}
NODES = ["cn011", "cn012"]
PATIENCE = 14


def slurm_conf(d: Path) -> str:
    return f"""ClusterName=lab
SlurmctldHost=ctl1({HOSTS["ctl1"]})
AuthType=auth/munge
SlurmUser=root
SlurmdUser=root
SlurmctldPort=6817
SlurmdPort=6818
StateSaveLocation={d}/state
SlurmdSpoolDir={d}/spool.%n
SlurmctldPidFile={d}/ctld.pid
SlurmdPidFile={d}/slurmd.%n.pid
SlurmctldLogFile={d}/ctld.log
SlurmdLogFile={d}/slurmd.%n.log
ProctrackType=proctrack/linuxproc
TaskPlugin=task/none
MpiDefault=pmix
TmpFS={d}/tmp.%n
ReturnToService=2
SelectType=select/cons_tres
SelectTypeParameters=CR_Core
DebugFlags=NO_CONF_HASH
AccountingStorageType=accounting_storage/none
JobAcctGatherType=jobacct_gather/none
NodeName=cn011 NodeAddr={HOSTS["cn011"]} CPUs=2 State=UNKNOWN
NodeName=cn012 NodeAddr={HOSTS["cn012"]} CPUs=2 State=UNKNOWN
PartitionName=main Nodes=cn011,cn012 Default=YES MaxTime=INFINITE State=UP
"""


def sh(cmd: str, **more) -> sp.CompletedProcess:
    return sp.run(cmd, shell=True, text=True, capture_output=True, **more)


def on(host: str, cmd: str, conf: Path) -> list[str]:
    return ["ip", "netns", "exec", host, "unshare", "-u", "env", f"SLURM_CONF={conf}", "bash", "-c", f"hostname {host}; {cmd}"]


class Lab:
    def __init__(self, d: Path):
        self.d, self.old, self.new = d, d / "slurm.conf", d / "slurm-new.conf"
        self.old.write_text(slurm_conf(d))
        (d / "cgroup.conf").write_text("CgroupPlugin=cgroup/v1\n")
        for name in ("state", *(f"tmp.{n}" for n in NODES)):
            (d / name).mkdir()
        inventory = "\n".join(["[controller]", f"ctl1 ansible_host={HOSTS['ctl1']}", "[login]", f"login1 ansible_host={HOSTS['login1']}",
                               "[compute]", *(f"{n} ansible_host={HOSTS[n]}" for n in NODES)])
        sample = HERE.parent / "src" / "defaultdeny" / "sample"
        self.draft = {r: (sample / f"{r}.nft").read_text() for r in ("controller", "login", "compute")}
        self.answer = answer({"inventory": inventory, "slurm": self.old.read_text(), "openmpi": "", "jobs": "",
                              "services": "from,to,protocol,ports,why\n", **self.draft})
        lines = {a["file"]: "\n".join(a["lines"]) + "\n" for a in self.answer["added"]}
        self.new.write_text(self.old.read_text() + lines["slurm.conf"])
        (d / "mca-old.conf").write_text("")
        (d / "mca-new.conf").write_text(lines["openmpi-mca-params.conf"])

    def up(self) -> None:
        cmds = ["ip link set lo up", "ip link add br0 type bridge", "ip link set br0 up"]
        for h, a in HOSTS.items():
            cmds += [f"ip netns add {h}", f"ip link add v{h} type veth peer name eth0 netns {h}", f"ip link set v{h} master br0 up",
                     f"ip -n {h} addr add {a}/16 dev eth0", f"ip -n {h} link set eth0 up", f"ip -n {h} link set lo up"]
        cmds += [f"mpicc {HERE}/ring.c -o {self.d}/ring", "mkdir -p /run/munge", "chown munge: /run/munge", "runuser -u munge -- munged --force"]
        for c in cmds:
            if (r := sh(c)).returncode:
                sys.exit(f"{c}: {r.stderr}")
        for h, c in (("ctl1", "slurmctld -c"), *((n, f"slurmd -N {n}") for n in NODES)):
            sp.run(on(h, c, self.old), check=True, capture_output=True)
        for _ in range(20):
            time.sleep(1)
            if "2   idle" in sp.run(on("login1", "sinfo", self.old), text=True, capture_output=True).stdout:
                return
        sys.exit("The nodes did not come up. See ctld.log.")

    def rules(self, files: dict[str, str] | None, only: tuple[str, ...] = ("controller", "login", "compute")) -> None:
        for h in HOSTS:
            role = {"ctl1": "controller", "login1": "login"}.get(h, "compute")
            text = files[role] if files and role in only else "flush ruleset\n"
            r = sp.run(["ip", "netns", "exec", h, "nft", "-f", "-"], input=text, text=True, capture_output=True)
            if r.returncode:
                sys.exit(f"nft refused the file for {role}: {r.stderr}")

    def start(self, kind: str, new: bool, seconds: int) -> tuple[sp.Popen, Path]:
        conf, mca, out = self.new if new else self.old, self.d / ("mca-new.conf" if new else "mca-old.conf"), self.d / "out"
        out.write_text("")
        loop = f"for i in $(seq 0 {seconds}); do echo round $i of {seconds}; [ $i = {seconds} ] || sleep 1; done"
        inner = {"srun": f"srun -N2 bash -c '{loop}'", "srun in a batch job": f"srun -N2 bash -c '{loop}'",
                 "srun of an MPI program": f"srun -N2 {self.d}/ring {seconds}",
                 "mpirun": f"mpirun {self.d}/ring {seconds}",
                 "mpirun, first message after 6 s": f"mpirun {self.d}/ring {seconds} 6"}[kind]
        if kind == "srun":
            cmd = inner
        else:
            script = self.d / "job.sh"
            script.write_text(f"#!/bin/bash\nexport SLURM_CONF={conf} OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1\n"
                              f"export OMPI_MCA_mca_base_param_files={mca}\n{inner}\necho exit $?\n")
            # sbatch -W asks ever more rarely whether the job has ended, so the queue is asked here twice a second.
            cmd = f"id=$(sbatch --parsable -N2 -n2 -o {out} {script}); while squeue -h -j $id | grep -q .; do sleep 0.5; done"
        with out.open("w") as f:
            return sp.Popen(on("login1", cmd, conf), stdout=f if kind == "srun" else sp.DEVNULL, stderr=sp.DEVNULL), out

    def finish(self, job: tuple[sp.Popen, Path], seconds: int) -> str:
        p, out = job
        began = time.time()
        try:
            code = p.wait(PATIENCE + seconds)
            if said := re.search(r"^exit (\d+)$", out.read_text(), re.M):
                code = int(said[1])
            ended = f"ended with code {code} after {time.time() - began:.0f} s"
        except sp.TimeoutExpired:
            ended = f"STILL WAITING after {PATIENCE + seconds} s"
            p.kill()
        rounds = [int(x) for x in re.findall(r"round (\d+)", out.read_text())]
        self.rules(None)
        sp.run(on("login1", "scancel -s KILL -u root; scancel -u root", self.old), capture_output=True)
        for _ in range(25):
            if "2   idle" in sp.run(on("login1", "sinfo", self.old), text=True, capture_output=True).stdout:
                break
            time.sleep(1)
        return f"{ended}, last output: round {max(rounds)}" if rounds else f"{ended}, no output"


def inside(d: Path) -> None:
    lab = Lab(d)
    lab.up()
    print(sh("slurmd -V").stdout.strip(), "|", sh("mpirun --version").stdout.split("\n")[0], "|", sh("nft --version").stdout.strip(), flush=True)

    def say(what: str, result: str) -> None:
        print(f"{what}: {result}", flush=True)

    kinds = ("srun", "srun in a batch job", "srun of an MPI program", "mpirun")
    for name, files, new in (("no rules, no ranges", None, False), ("the draft, no ranges", lab.draft, False),
                             ("the written rules and ranges", lab.answer["files"], True)):
        for kind in kinds:
            lab.rules(files)
            say(f"{name} | {kind}", lab.finish(lab.start(kind, new, 2), 2))
    for name, files in (("written rules loaded under a running job", lab.answer["files"]),
                        ("same, with the bridge", lab.answer["bridged"])):
        for kind in (*kinds, "mpirun, first message after 6 s"):
            lab.rules(None)
            job = lab.start(kind, False, 8)
            time.sleep(4)
            lab.rules(files)
            say(f"{name} | {kind}", lab.finish(job, 8))
    unlisted = {**lab.answer["files"], "compute": "\n".join(x for x in lab.answer["files"]["compute"].split("\n") if "PMIx" not in x)}
    lab.rules(unlisted)
    say("the written rules without the PMIx line | srun of an MPI program", lab.finish(lab.start("srun of an MPI program", True, 2), 2))
    quiet = lab.answer["bridged"]["login"].replace("ip saddr @controller tcp dport 32768-60999 accept", "ip saddr @controller tcp dport 32768-60999 drop")
    lab.rules({"login": quiet}, ("login",))
    say("only controller to srun closed | srun", lab.finish(lab.start("srun", False, 2), 2))


if __name__ == "__main__":
    if os.environ.get("LAB_INSIDE"):
        sh("mount -t tmpfs none /run; mkdir -p /run/netns /run/munge")
        with tempfile.TemporaryDirectory(prefix="lab") as tmp:
            hosts = Path(tmp) / "hosts"
            hosts.write_text("127.0.0.1 localhost\n" + "".join(f"{a} {h}\n" for h, a in HOSTS.items()))
            sh(f"mount --bind {hosts} /etc/hosts")
            inside(Path(tmp))
            sh("umount /etc/hosts")
        sys.exit()
    sys.exit(sp.run(["unshare", "-n", "-m", "-p", "--fork", "--mount-proc", "--kill-child", sys.executable, __file__],
                    env={**os.environ, "LAB_INSIDE": "1"}).returncode)
