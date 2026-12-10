"""Compare a validated staging config with its government-region copy.

The rules are a demo policy modelled on common federal-environment requirements,
not an official FedRAMP control mapping.
"""

import copy
import re

MIN_TLS = 1.2
MIN_LOG_RETENTION_DAYS = 365
GOV_REGISTRY = "123456789012.dkr.ecr.us-gov-west-1.amazonaws.com"
GOV_REGION = "us-gov-west-1"
SECRET_KEY = re.compile(r"password|token|api_key|secret_key", re.I)
SECRET_REF = ("vault:", "secretref:")
EXPECTED_TO_DIFFER = {"region", "image", "role_arn", "kms_key", "storage_endpoint"}


class ConfigError(ValueError):
    pass


def validate(config, name):
    if not isinstance(config, dict) or not config or len(config) > 40:
        raise ConfigError(f"{name} must be an object of 1 to 40 components")
    for component, settings in config.items():
        if not isinstance(settings, dict) or len(settings) > 40:
            raise ConfigError(f"{name}.{component} must be an object of up to 40 settings")
        for key, value in settings.items():
            if not isinstance(value, (str, int, float, bool)) or len(str(value)) > 300:
                raise ConfigError(f"{name}.{component}.{key} must be a short value")


def _tag(image):
    return image.rsplit("/", 1)[-1]


def _in_region_image(image):
    host = image.split("/", 1)[0]
    return ".dkr.ecr.us-gov-" in host and host.endswith(".amazonaws.com")


def _internal(url):
    host = re.sub(r"^[a-z]+://", "", url).split("/", 1)[0].split(":", 1)[0]
    return host.endswith((".svc", ".svc.cluster.local", ".internal"))


def _fips(url):
    return "-fips." in url and "us-gov-" in url


def _check(key, value, staging):
    """Return (rule, required value, reason) when one setting breaks a rule."""
    text = str(value)
    if key == "image":
        wanted = f"{GOV_REGISTRY}/{_tag(str(staging if staging is not None else value))}"
        if not _in_region_image(text):
            return ("registry", wanted,
                    "Images must be pulled from the registry inside the government region.")
        if staging is not None and _tag(text) != _tag(str(staging)):
            return ("untested-version", wanted,
                    "This is not the build that was validated in staging.")
    if text.startswith("arn:aws:"):
        fixed = text.replace("arn:aws:", "arn:aws-us-gov:", 1).replace("us-east-1", GOV_REGION)
        return ("partition", fixed,
                "Commercial ARNs do not resolve in GovCloud. The partition is aws-us-gov.")
    if key == "region" and not text.startswith("us-gov-"):
        return ("region", GOV_REGION, "The workload would run outside the government region.")
    if key == "storage_endpoint" and not _fips(text):
        return ("fips-endpoint", f"https://s3-fips.{GOV_REGION}.amazonaws.com",
                "AWS calls must use the FIPS endpoint in the government region.")
    if key.endswith("_url") and not _internal(text):
        name = key.removesuffix("_url").replace("_", "-")
        validated = staging is not None and _internal(str(staging))
        return ("egress", staging if validated else f"https://{name}.platform.internal",
                "Data would leave the boundary to an outside service.")
    if key == "tls_min_version" and float(text) < MIN_TLS:
        return ("tls", str(MIN_TLS), f"TLS below {MIN_TLS} is not allowed.")
    if key == "tls_verify" and value is not True:
        return ("tls", True, "Certificate verification is switched off.")
    if key == "public" and value is not False:
        return ("public-access", False, "The service is reachable from the public internet.")
    if key == "log_retention_days" and float(text) < MIN_LOG_RETENTION_DAYS:
        return ("log-retention", MIN_LOG_RETENTION_DAYS,
                f"Audit logs must be kept at least {MIN_LOG_RETENTION_DAYS} days.")
    if SECRET_KEY.search(key) and not text.startswith(SECRET_REF):
        return ("plain-secret", f"vault:platform/{key}",
                "A secret is written into the config instead of read from the secret store.")
    return None


def _shown(key, value):
    if value is not None and SECRET_KEY.search(key) and not str(value).startswith(SECRET_REF):
        return "(redacted)"
    return value


def compare(staging, restricted):
    validate(staging, "staging")
    validate(restricted, "restricted")
    findings, expected = [], []

    def add(severity, component, setting, rule, why, before, after, required):
        findings.append({"id": f"F{len(findings) + 1}", "severity": severity,
                         "component": component, "setting": setting, "rule": rule, "why": why,
                         "staging": _shown(setting, before), "restricted": _shown(setting, after),
                         "required": required})

    for component in sorted(set(staging) | set(restricted)):
        if component not in restricted:
            add("must", component, "*", "missing", "Runs in staging but not here.",
                "present", None, "deploy the component")
            continue
        if component not in staging:
            add("review", component, "*", "not-in-staging",
                "Running in the government region but never validated in staging.",
                None, "present", "add it to staging or remove it")
            continue
        s, r = staging[component], restricted[component]
        for key in sorted(set(s) | set(r)):
            before, after = s.get(key), r.get(key)
            if key not in r:
                add("must", component, key, "missing", "Set in staging, missing here.",
                    before, None, _shown(key, before))
                continue
            try:
                broken = _check(key, after, before)
            except ValueError as exc:
                raise ConfigError(f"{component}.{key} must be a number") from exc
            if broken:
                rule, required, why = broken
                add("must", component, key, rule, why, before, after, required)
            elif before != after:
                if key in EXPECTED_TO_DIFFER:
                    expected.append({"component": component, "setting": key,
                                     "staging": before, "restricted": after})
                else:
                    add("review", component, key, "drift",
                        "Differs from staging and no rule explains why.", before, after, before)
    must = sum(f["severity"] == "must" for f in findings)
    return {"verdict": "BLOCKED" if must else "READY", "must": must,
            "review": len(findings) - must, "findings": findings, "expected": expected}


def apply_fixes(staging, restricted):
    """Return the government config with every must-change finding applied."""
    fixed = copy.deepcopy(restricted)
    for f in compare(staging, restricted)["findings"]:
        if f["severity"] != "must":
            continue
        component, key = f["component"], f["setting"]
        if key == "*":
            fixed[component] = copy.deepcopy(staging[component])
            for k, v in staging[component].items():
                broken = _check(k, v, v)
                if broken:
                    fixed[component][k] = broken[1]
        elif key not in fixed[component]:
            value = staging[component][key]
            broken = _check(key, value, value)
            fixed[component][key] = broken[1] if broken else value
        else:
            fixed[component][key] = f["required"]
    return fixed
