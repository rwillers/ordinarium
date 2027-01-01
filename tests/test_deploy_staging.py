import json
from unittest.mock import patch

import pytest

from scripts.cloudflare import deploy_staging as staging


@pytest.mark.parametrize(
    "deployment,version,shares,strict",
    [
        (staging.REVIEWED_DEPLOYMENT, staging.REVIEWED_VERSION, [100], False),
        ("new", staging.REVIEWED_VERSION, [100], True),
        (staging.REVIEWED_DEPLOYMENT, "new", [100], True),
        (staging.REVIEWED_DEPLOYMENT, staging.REVIEWED_VERSION, [50, 50], True),
        (staging.REVIEWED_DEPLOYMENT, staging.REVIEWED_VERSION, [99], True),
    ],
)
def test_only_reviewed_deployment_is_exempt(
    tmp_path, deployment, version, shares, strict
):
    config = tmp_path / "release.json"
    config.write_text(
        json.dumps(
            {
                "name": "ordinarium-app-staging",
                "vars": {"DEPLOYMENT_ENV": "staging"},
                "secrets": {"required": ["SECRET_KEY"]},
            }
        )
    )
    status = {
        "id": deployment,
        "versions": [{"version_id": version, "percentage": share} for share in shares],
    }
    with patch.object(
        staging.subprocess, "check_output", return_value=json.dumps(status)
    ), patch.object(staging.subprocess, "run") as run:
        staging.deploy(config, ["--tag", "sha"])
    assert json.loads(config.read_text())["secrets"]["required"] == [
        "SECRET_KEY",
        "ESV_API_TOKEN",
    ]
    command = run.call_args.args[0]
    assert ("--strict" in command) == strict
    assert "--tag" in command and "sha" in command
    assert run.call_args.kwargs["check"]


def test_production_is_rejected(tmp_path):
    config = tmp_path / "release.json"
    original = '{"name":"ordinarium-app-production"}'
    config.write_text(original)
    with pytest.raises(ValueError):
        staging.deploy(config, [])
    assert config.read_text() == original
