"""Invented titles, stages and failure signatures."""

TITLES = {
    "Ember Vault": ["Windows", "PS5", "Xbox", "Switch"],
    "Harbor Rally": ["Windows", "Switch", "iOS", "Android"],
    "Lantern Grove": ["Windows", "PS5", "iOS"],
}

# Minutes per stage for a Windows build from a cold start.
STAGES = [("Validate", 4), ("Compile", 38), ("Cook assets", 52), ("Package", 14), ("Platform checks", 9),
          ("Store artifact", 5), ("Distribute", 7)]
PLATFORM_FACTOR = {"Windows": 1.0, "PS5": 1.25, "Xbox": 1.15, "Switch": 1.35, "iOS": 0.8, "Android": 0.75}
SITES = ["Home studio", "Co-development studio (Europe)", "QA partner (India)"]

CAUSES = {
    "sdk": {
        "name": "Console SDK version mismatch",
        "pattern": r"SDK version \S+ (does not match|is older than)",
        "log": "error: {platform} SDK version 8.000 does not match project pin 9.000",
        "stage": "Package",
        "platforms": ["PS5", "Xbox", "Switch"],
        "owner": "Infrastructure",
        "fix": "Pin the SDK version in the agent image and compare it before a build is given to the agent.",
        "guard": "python ci/check_sdk_pin.py",
    },
    "shader": {
        "name": "Shader fails to compile on one platform",
        "pattern": r"shader .+ failed to compile",
        "log": "LogShaderCompilers: error: shader M_WaterSurface failed to compile for {platform}",
        "stage": "Cook assets",
        "platforms": ["PS5", "Xbox", "Switch", "iOS", "Android"],
        "owner": "Rendering",
        "fix": "Compile changed shaders for every target platform before the change is accepted.",
        "guard": "python ci/compile_changed_shaders.py --all-platforms",
    },
    "asset": {
        "name": "Asset over the platform memory budget",
        "pattern": r"exceeds .*texture budget",
        "log": "CookError: T_HarborSky_8K exceeds the {platform} texture budget (341 MB of 256 MB)",
        "stage": "Cook assets",
        "platforms": ["Switch", "iOS", "Android"],
        "owner": "Art",
        "fix": "Check texture size against each platform budget when the artist submits.",
        "guard": "python ci/check_asset_budgets.py",
    },
    "disk": {
        "name": "Build agent ran out of disk",
        "pattern": r"No space left on device|not enough space on the disk",
        "log": "IOError: There is not enough space on the disk: D:\\agent\\workspace\\{platform}\\Cooked",
        "stage": "Cook assets",
        "platforms": list(PLATFORM_FACTOR),
        "owner": "Infrastructure",
        "fix": "Require 150 GB free before an agent takes a build and clear old workspaces on a timer.",
        "guard": "python ci/require_free_disk.py --gb 150",
    },
    "p4": {
        "name": "Perforce sync refused",
        "pattern": r"Perforce password \(P4PASSWD\) invalid|You don't have permission",
        "log": "p4 sync: Perforce password (P4PASSWD) invalid or unset for the {platform} build user",
        "stage": "Validate",
        "platforms": list(PLATFORM_FACTOR),
        "owner": "Infrastructure with IT",
        "fix": "Use a service account with a long-lived ticket and alert seven days before it expires.",
        "guard": "p4 login -s",
    },
    "sign": {
        "name": "Signing certificate expired",
        "pattern": r"certificate .*(expired|revoked)",
        "log": "codesign: error: the distribution certificate for {platform} has expired",
        "stage": "Package",
        "platforms": ["iOS", "Android", "Windows"],
        "owner": "Infrastructure",
        "fix": "Read certificate expiry dates every morning and renew 30 days ahead.",
        "guard": "python ci/check_certificates.py --days 30",
    },
}
