"""Desired fleet -> plan -> apply, with a state serial so two operators cannot overwrite each other."""

import asyncio
import random
import threading
from dataclasses import dataclass

from . import vclock

CLOUDS = ("aws", "gcp", "azure")
BOOT_S = {"aws": 95, "gcp": 70, "azure": 140}
PARALLEL_PER_CLOUD = 4
MAX_PER_CLOUD = 10


class StaleState(Exception):
    pass


@dataclass(frozen=True)
class Plan:
    base_serial: int
    create: dict[str, int]
    destroy: dict[str, int]


async def _provision(cloud: str, count: int, rng: random.Random) -> list[str]:
    gate = asyncio.Semaphore(PARALLEL_PER_CLOUD)
    notes: list[str] = []

    async def one(i: int) -> None:
        async with gate:
            for attempt in range(6):
                await asyncio.sleep(BOOT_S[cloud] * rng.uniform(0.8, 1.3))
                if rng.random() > 0.25 or attempt == 5:
                    return
                wait = 15 * 2**attempt
                notes.append(f"{cloud} GPU node {i + 1}: no capacity, retrying in {wait}s")
                await asyncio.sleep(wait)

    await asyncio.gather(*(one(i) for i in range(count)))
    return notes


class Fleet:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.serial = 1
            self.nodes = {"aws": 2, "gcp": 1, "azure": 0}

    def state(self) -> dict:
        return {"serial": self.serial, "nodes": dict(self.nodes)}

    def plan(self, desired: dict[str, int]) -> Plan:
        with self.lock:
            delta = {c: desired[c] - self.nodes[c] for c in CLOUDS}
            return Plan(self.serial, {c: d for c, d in delta.items() if d > 0},
                        {c: -d for c, d in delta.items() if d < 0})

    def apply(self, plan: Plan) -> dict:
        with self.lock:
            if plan.base_serial != self.serial:
                raise StaleState(
                    f"Refused: this plan was made against state serial {plan.base_serial}, "
                    f"the state is now at {self.serial}. Plan again."
                )
            rng = random.Random(self.serial)

            async def everything():
                notes = await asyncio.gather(*(_provision(c, n, rng) for c, n in plan.create.items()))
                return [x for group in notes for x in group], asyncio.get_running_loop().time()

            notes, seconds = vclock.run(everything())
            for c, n in plan.create.items():
                self.nodes[c] += n
            for c, n in plan.destroy.items():
                self.nodes[c] -= n
            self.serial += 1
            return {"state": self.state(), "seconds": round(seconds), "notes": notes}


def terraform(desired: dict[str, int]) -> dict:
    """Terraform JSON for the cloud part of the swarm. Consumer nodes join by themselves."""
    aws, gcp, azure = (desired[c] for c in CLOUDS)
    rg = "${azurerm_resource_group.swarm.name}"
    where = "${azurerm_resource_group.swarm.location}"
    return {
        "terraform": {"required_providers": {
            "aws": {"source": "hashicorp/aws", "version": "~> 5.0"},
            "google": {"source": "hashicorp/google", "version": "~> 6.0"},
            "azurerm": {"source": "hashicorp/azurerm", "version": "~> 4.0"},
        }},
        "variable": {
            "aws_gpu_ami": {"type": "string"},
            "gcp_project": {"type": "string"},
            "azure_subscription_id": {"type": "string"},
            "ssh_public_key": {"type": "string"},
        },
        "provider": {
            "aws": {"region": "us-west-2"},
            "google": {"project": "${var.gcp_project}", "region": "us-central1"},
            "azurerm": {"features": {}, "subscription_id": "${var.azure_subscription_id}"},
        },
        "resource": {
            "aws_instance": {"worker": {
                "count": aws, "ami": "${var.aws_gpu_ami}", "instance_type": "g5.xlarge",
                "instance_market_options": {"market_type": "spot"},
                "tags": {"Name": "swarm-aws-${count.index}", "role": "swarm-worker"},
            }},
            "google_compute_instance": {"worker": {
                "count": gcp, "name": "swarm-gcp-${count.index}", "machine_type": "g2-standard-4",
                "zone": "us-central1-a",
                "scheduling": {"preemptible": True, "automatic_restart": False, "provisioning_model": "SPOT",
                               "on_host_maintenance": "TERMINATE"},
                "boot_disk": {"initialize_params": {
                    "image": "projects/deeplearning-platform-release/global/images/family/common-cu123"}},
                "network_interface": {"network": "default"},
            }},
            "azurerm_resource_group": {"swarm": {"name": "swarm", "location": "westus2"}},
            "azurerm_virtual_network": {"swarm": {
                "name": "swarm", "resource_group_name": rg, "location": where,
                "address_space": ["10.40.0.0/16"]}},
            "azurerm_subnet": {"swarm": {
                "name": "workers", "resource_group_name": rg,
                "virtual_network_name": "${azurerm_virtual_network.swarm.name}",
                "address_prefixes": ["10.40.1.0/24"]}},
            "azurerm_network_interface": {"worker": {
                "count": azure, "name": "swarm-nic-${count.index}", "resource_group_name": rg,
                "location": where,
                "ip_configuration": {"name": "internal", "subnet_id": "${azurerm_subnet.swarm.id}",
                                     "private_ip_address_allocation": "Dynamic"}}},
            "azurerm_linux_virtual_machine": {"worker": {
                "count": azure, "name": "swarm-azure-${count.index}", "resource_group_name": rg,
                "location": where, "size": "Standard_NC4as_T4_v3", "admin_username": "swarm",
                "priority": "Spot", "eviction_policy": "Deallocate",
                "network_interface_ids": ["${azurerm_network_interface.worker[count.index].id}"],
                "admin_ssh_key": {"username": "swarm", "public_key": "${var.ssh_public_key}"},
                "os_disk": {"caching": "ReadWrite", "storage_account_type": "Premium_LRS"},
                "source_image_reference": {"publisher": "Canonical", "offer": "ubuntu-24_04-lts",
                                           "sku": "server", "version": "latest"}}},
        },
    }
