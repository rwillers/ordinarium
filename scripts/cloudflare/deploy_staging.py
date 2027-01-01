"""Deploy the pinned staging release, preserving the dashboard ESV secret."""

import argparse
import json
import subprocess
from pathlib import Path

# This exception expires when the reviewed dashboard deployment is replaced.
REVIEWED_DEPLOYMENT = "be9949f6-0c2d-446a-9c03-3a4ea08fdfce"
REVIEWED_VERSION = "f89bce15-3526-4e68-aa31-385915272227"


def strict_flags(status):
    versions = status["versions"]
    if (
        status["id"] == REVIEWED_DEPLOYMENT
        and len(versions) == 1
        and versions[0]["version_id"] == REVIEWED_VERSION
        and versions[0]["percentage"] == 100
    ):
        return []
    return ["--strict"]


def deploy(config, options):
    release = json.loads(config.read_text())
    if (
        release["name"] != "ordinarium-app-staging"
        or release["vars"]["DEPLOYMENT_ENV"] != "staging"
    ):
        raise ValueError("Expected the staging Worker")
    required = release["secrets"]["required"]
    if "ESV_API_TOKEN" not in required:
        required.append("ESV_API_TOKEN")
    config.write_text(json.dumps(release, indent=2) + "\n")

    wrangler = ["./node_modules/.bin/wrangler"]
    target = ["--config", str(config)]
    status = json.loads(
        subprocess.check_output([*wrangler, "deployments", "status", *target, "--json"])
    )
    flags = strict_flags(status)
    if not flags:
        print(
            "Reconciling reviewed staging ESV deployment",
            REVIEWED_DEPLOYMENT,
            flush=True,
        )
    subprocess.run([*wrangler, "deploy", *target, *options, *flags], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--containers-rollout", choices=["immediate"], required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--message", required=True)
    args = parser.parse_args()
    deploy(
        args.config,
        [
            "--containers-rollout=immediate",
            "--tag",
            args.tag,
            "--message",
            args.message,
        ],
    )
