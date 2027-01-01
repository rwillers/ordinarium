import importlib.util
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
SCRIPTS = ROOT / "scripts" / "cloudflare"
sys.path.insert(0, str(SCRIPTS))


def _module(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


deployment_manifest = _module("deployment_manifest")
production_configs = _module("render_production_configs")
staging_verifier = _module("verify_staging_deployment")
release_images = _module("prepare_release_images")


COMMIT = "a" * 40
IMAGE_DIGESTS = {
    "ordinarium-web": "1" * 64,
    "ordinarium-documents": "2" * 64,
    "ordinarium-pco-jobs": "3" * 64,
    "ordinarium-email-jobs": "4" * 64,
}


def _deployment(identifier, version_id):
    return {
        "id": identifier,
        "versions": [{"version_id": version_id, "percentage": 100}],
    }


def _version(version_id):
    return {
        "id": version_id,
        "annotations": {
            "workers/tag": COMMIT,
            "workers/message": f"GitHub staging deployment {COMMIT}",
        },
    }


def _containers():
    return [
        {
            "name": name,
            "state": "ready",
            "image": (
                "registry.cloudflare.com/04d97a760786b6d5cc30242a4851976e/"
                f"{name}@sha256:{digest}"
            ),
        }
        for name, digest in IMAGE_DIGESTS.items()
    ]


def _production_containers():
    return [
        {
            "name": name.replace("ordinarium-", "ordinarium-production-", 1),
            "state": item["state"],
            "image": item["image"],
        }
        for item in _containers()
        for name in [item["name"]]
    ]


def _image_config(containers):
    return {
        "containers": [
            {"name": item["name"], "image": item["image"]} for item in containers
        ]
    }


def _manifest():
    return deployment_manifest.create_manifest(
        COMMIT,
        _deployment("app-deployment", "app-version"),
        _version("app-version"),
        _deployment("alert-deployment", "alert-version"),
        _version("alert-version"),
        _containers(),
        "12345",
    )


def test_pull_request_workflows_validate_without_deploying():
    workflow_names = ["ci.yml", "cloudflare-worker.yml", "container-images.yml"]
    workflows = [
        (ROOT / ".github" / "workflows" / name).read_text() for name in workflow_names
    ]

    assert all("pull_request:" in workflow for workflow in workflows)
    assert all("wrangler deploy" not in workflow for workflow in workflows)
    assert "Run D1 and container integration contracts" in workflows[0]
    assert "Run container integration smoke test" in workflows[2]


def test_python_ci_is_complete_once_parallel_and_docs_aware():
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    test_requirements = (ROOT / "requirements-test.txt").read_text()

    assert "push:" not in workflow
    assert "dorny/paths-filter@v4" in workflow
    assert "predicate-quantifier: every" in workflow
    assert "- '!**/*.md'" in workflow
    assert "pytest -q -n auto --durations=25" in workflow
    for path in (
        "tests/test_database_gateways.py",
        "tests/test_d1_migrations.py",
        "tests/test_phase4_persistence_workflows.py",
        "tests/container",
    ):
        assert workflow.count(path) == 2
        assert f"--ignore={path}" in workflow
    assert "pytest-xdist==3.8.0" in test_requirements


def test_staging_workflow_migrates_deploys_verifies_and_records_release():
    workflow = (
        ROOT / ".github" / "workflows" / "deploy-cloudflare-staging.yml"
    ).read_text()

    assert "push:" in workflow and "branches: [main]" in workflow
    assert "name: cloudflare-staging" in workflow
    assert "cancel-in-progress: false" in workflow
    assert "actions: read" in workflow
    assert "fetch-depth: 0" in workflow
    assert "Detect D1 migration changes" in workflow
    assert "detect_d1_migration_changes.py" in workflow
    assert "GH_TOKEN: ${{ github.token }}" in workflow
    assert "github.event.before" not in workflow
    assert "steps.d1_migrations.outputs.required == 'true'" in workflow
    assert workflow.index("Apply compatible D1 migrations") < workflow.index(
        "Deploy application with exact container digests"
    )
    assert workflow.index("Verify staging Access credentials") < workflow.index(
        "Apply compatible D1 migrations"
    )
    assert workflow.index("Deploy alert classifier") < workflow.index(
        "Deploy application with exact container digests"
    )
    assert "verify_staging_deployment.py" in workflow
    assert "prepare_release_images.py" in workflow
    assert "--containers-rollout=immediate" in workflow
    assert (
        "--expected-images-config wrangler.staging.release.generated.json" in workflow
    )
    assert '--containers-output "$RUNNER_TEMP/containers.json"' in workflow
    capture_step = workflow.split("- name: Capture immutable deployment metadata", 1)[1]
    assert "wrangler containers list" not in capture_step
    assert "staging-release-${{ github.sha }}" in workflow


def test_staging_access_preflight_checks_health_and_login(monkeypatch, capsys):
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_ID", "client.access")
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_SECRET", "secret")
    paths = []

    class Headers:
        @staticmethod
        def get_content_type():
            return "text/html"

    def request(_base_url, path, _headers):
        paths.append(path)
        if path == "/health":
            return 200, Headers(), b'{"status": "ok"}'
        return (
            200,
            Headers(),
            b'<input name="csrf_token">'
            b"challenges.cloudflare.com/turnstile/v0/api.js",
        )

    monkeypatch.setattr(staging_verifier, "_request", request)

    staging_verifier.verify_access("https://staging.example.com")

    assert paths == ["/health", "/login"]
    output = capsys.readouterr().out
    assert "client_secret(length=6, sha256=" in output
    assert "authenticated staging probes passed" in output


def test_staging_request_identifies_the_github_readiness_client(monkeypatch):
    observed = {}

    class Response:
        status = 200
        headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        @staticmethod
        def read():
            return b"ok"

    def open_request(request, timeout):
        observed["user_agent"] = request.get_header("User-agent")
        observed["accept"] = request.get_header("Accept")
        observed["timeout"] = timeout
        return Response()

    monkeypatch.setattr(staging_verifier, "urlopen", open_request)

    status, _headers, body = staging_verifier._request(
        "https://staging.example.com", "/health", {"X-Test": "value"}
    )

    assert (status, body) == (200, b"ok")
    assert observed == {
        "user_agent": staging_verifier.USER_AGENT,
        "accept": "application/json, text/html;q=0.9, */*;q=0.8",
        "timeout": 30,
    }


def test_staging_readiness_does_not_retry_access_rejection(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_ID", "client.access")
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_SECRET", "secret")
    monkeypatch.setattr(
        staging_verifier, "_container_snapshot", lambda *_args: _containers()
    )
    monkeypatch.setattr(
        staging_verifier,
        "_request",
        lambda *_args: (_ for _ in ()).throw(
            staging_verifier.StagingRequestError(
                "/health", 403, "content-type=text/html; cf-ray=test"
            )
        ),
    )
    monkeypatch.setattr(
        staging_verifier.time,
        "sleep",
        lambda *_args: pytest.fail("non-retryable rejection slept"),
    )

    with pytest.raises(RuntimeError, match=r"/health returned HTTP 403"):
        staging_verifier.verify_staging(
            "https://staging.example.com",
            "wrangler",
            "config",
            stable_samples=1,
        )


def test_staging_readiness_persists_the_stable_container_snapshot(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_ID", "client.access")
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_SECRET", "secret")
    first = _containers()
    second = _containers()
    second[0]["image"] = second[0]["image"].replace("1" * 64, "9" * 64)
    snapshots = iter([first, second, second])
    edge_checks = []
    sleeps = []
    output = tmp_path / "containers.json"

    monkeypatch.setattr(
        staging_verifier, "_container_snapshot", lambda *_args: next(snapshots)
    )
    monkeypatch.setattr(
        staging_verifier,
        "_verify_edge_routes",
        lambda *_args: edge_checks.append(True),
    )
    monkeypatch.setattr(staging_verifier.time, "sleep", sleeps.append)

    staging_verifier.verify_staging(
        "https://staging.example.com",
        "wrangler",
        "config",
        attempts=3,
        stable_samples=2,
        containers_output=output,
    )

    assert json.loads(output.read_text()) == second
    assert edge_checks == [True, True, True]
    assert sleeps == [10, 10]


def test_staging_readiness_wakes_the_web_container_before_digest_checks(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_ID", "client.access")
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_SECRET", "secret")
    events = []
    monkeypatch.setattr(
        staging_verifier,
        "_verify_edge_routes",
        lambda *_args: events.append("edge-probe"),
    )
    monkeypatch.setattr(
        staging_verifier,
        "_container_snapshot",
        lambda *_args: events.append("container-snapshot") or _containers(),
    )

    staging_verifier.verify_staging(
        "https://staging.example.com",
        "wrangler",
        "config",
        attempts=1,
        stable_samples=1,
    )

    assert events == ["edge-probe", "container-snapshot"]


def test_staging_readiness_reports_actual_transient_container_state(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_ID", "client.access")
    monkeypatch.setenv("CLOUDFLARE_ACCESS_CLIENT_SECRET", "secret")
    snapshot = _containers()
    snapshot[0]["state"] = "deploying"
    monkeypatch.setattr(
        staging_verifier, "_container_snapshot", lambda *_args: snapshot
    )
    monkeypatch.setattr(staging_verifier, "_verify_edge_routes", lambda *_args: None)
    monkeypatch.setattr(staging_verifier.time, "sleep", lambda *_args: None)

    with pytest.raises(RuntimeError, match=r"state:deploying"):
        staging_verifier.verify_staging(
            "https://staging.example.com",
            "wrangler",
            "config",
            attempts=1,
        )


def test_staging_readiness_rejects_a_stale_configured_or_serving_generation():
    snapshot = _containers()
    expected = {item["name"]: item["image"] for item in snapshot}
    for item in snapshot:
        item["summary_image"] = item["image"]
        item["health"] = {"errors": [], "instances": {"healthy": 1, "failed": 0}}
        item["version"] = 2
        item["serving_instances"] = []
    web = next(item for item in snapshot if item["name"] == "ordinarium-web")
    web["serving_instances"] = [{"state": "running", "version": 1}]
    snapshot[0]["image"] = snapshot[0]["image"].replace("1" * 64, "9" * 64)
    snapshot[0]["summary_image"] = snapshot[0]["image"]

    error = staging_verifier._container_snapshot_error(
        snapshot, staging_verifier.STAGING_CONTAINERS, expected
    )

    assert "image:unexpected" in error
    assert "serving-generation:unexpected" in error


def test_staging_readiness_accepts_an_active_serving_instance():
    snapshot = _containers()
    expected = {item["name"]: item["image"] for item in snapshot}
    for item in snapshot:
        item["summary_image"] = item["image"]
        item["version"] = 2
        item["serving_instances"] = []
        item["health"] = {
            "errors": [],
            "instances": {"active": 0, "healthy": 1, "failed": 0},
        }
    web = next(item for item in snapshot if item["name"] == "ordinarium-web")
    web["health"]["instances"].update(active=1, healthy=0)
    web["serving_instances"] = [{"state": "running", "version": 2}]

    assert (
        staging_verifier._container_snapshot_error(
            snapshot, staging_verifier.STAGING_CONTAINERS, expected
        )
        is None
    )


def test_container_snapshot_uses_application_detail_image_and_health(monkeypatch):
    summaries = _containers()
    for index, item in enumerate(summaries):
        item["id"] = f"application-{index}"
        item["image"] = item["image"].replace("@sha256:", ":old@sha256:")
    details = {
        item["id"]: {
            "version": index + 10,
            "configuration": {"image": _containers()[index]["image"]},
            "health": {"errors": [], "instances": {"healthy": 1, "failed": 0}},
        }
        for index, item in enumerate(summaries)
    }
    instances = {
        summaries[0]["id"]: [
            {
                "id": "web-instance",
                "state": "running",
                "version": details[summaries[0]["id"]]["version"],
            }
        ]
    }

    def wrangler_json(command):
        if command[1:3] == ["containers", "list"]:
            return summaries
        if command[1:3] == ["containers", "instances"]:
            return instances[command[3]]
        return details[command[3]]

    monkeypatch.setattr(staging_verifier, "_wrangler_json", wrangler_json)

    snapshot = staging_verifier._container_snapshot(
        "wrangler", "config", staging_verifier.STAGING_CONTAINERS
    )

    assert {item["image"] for item in snapshot} == {
        item["image"] for item in _containers()
    }
    assert all(item["summary_image"] != item["image"] for item in snapshot)
    assert all(item["health"]["instances"]["healthy"] == 1 for item in snapshot)
    web = next(item for item in snapshot if item["name"] == "ordinarium-web")
    assert web["serving_instances"] == [
        {"id": "web-instance", "state": "running", "version": web["version"]}
    ]


def test_staging_cli_forwards_the_verified_container_snapshot(monkeypatch, tmp_path):
    output = tmp_path / "containers.json"
    expected_config = tmp_path / "expected.json"
    expected_config.write_text(json.dumps(_image_config(_containers())))
    observed = {}
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "verify_staging_deployment.py",
            "--base-url",
            "https://staging.example.com",
            "--wrangler",
            "wrangler",
            "--config",
            "wrangler.jsonc",
            "--containers-output",
            str(output),
            "--expected-images-config",
            str(expected_config),
        ],
    )
    monkeypatch.setattr(
        staging_verifier,
        "verify_staging",
        lambda base_url, wrangler, config, **options: observed.update(
            {
                "base_url": base_url,
                "wrangler": wrangler,
                "config": config,
                **options,
            }
        ),
    )

    staging_verifier._main()

    assert observed == {
        "base_url": "https://staging.example.com",
        "wrangler": "wrangler",
        "config": "wrangler.jsonc",
        "containers_output": str(output),
        "expected_images": {item["name"]: item["image"] for item in _containers()},
    }


def test_production_workflow_is_manual_gated_and_exact_release_only():
    workflow = (
        ROOT / ".github" / "workflows" / "promote-cloudflare-production.yml"
    ).read_text()

    assert "workflow_dispatch:" in workflow
    assert "pull_request:" not in workflow and "push:" not in workflow
    assert "ENABLE_CLOUDFLARE_PRODUCTION_DEPLOY == 'true'" in workflow
    assert "name: cloudflare-production" in workflow
    assert workflow.count("ref: ${{ github.sha }}") == 2
    assert workflow.index("&require-current-main") < workflow.index(
        "deployment_manifest.py validate"
    )
    assert (
        workflow.index("name: cloudflare-production")
        < workflow.index("*require-current-main")
        < workflow.index("npm run queues:ensure")
        < workflow.index("d1 migrations apply")
    )
    assert "deployment_manifest.py validate" in workflow
    assert "render_production_configs.py" in workflow
    assert "pinned container digests" in workflow
    assert "--public-production" in workflow
    assert "Require reconciled production data" in workflow
    assert "EXISTS (SELECT 1 FROM users)" in workflow
    assert "--containers-rollout=immediate" in workflow
    assert "--expected-images-config wrangler.production.generated.json" in workflow


def test_production_readiness_is_public_and_requires_production_containers(
    monkeypatch,
):
    observed = {}
    monkeypatch.setattr(
        staging_verifier,
        "_container_snapshot",
        lambda _wrangler, _config, expected: (
            observed.update(expected=expected) or _production_containers()
        ),
    )
    monkeypatch.setattr(
        staging_verifier,
        "_verify_edge_routes",
        lambda _base_url, headers: observed.update(headers=headers),
    )

    staging_verifier.verify_production(
        "https://ordinarium.com",
        "wrangler",
        "production.json",
        attempts=1,
        stable_samples=1,
    )

    assert observed == {
        "expected": staging_verifier.PRODUCTION_CONTAINERS,
        "headers": {},
    }


def test_production_workflow_uploads_complete_worker_secrets_atomically():
    workflow = (
        ROOT / ".github" / "workflows" / "promote-cloudflare-production.yml"
    ).read_text()
    app_config = json.loads((ROOT / "cloudflare" / "wrangler.jsonc").read_text())
    required = app_config["secrets"]["required"]

    assert len(required) == 13
    assert len(set(required)) == len(required)
    for secret in required:
        assert f"{secret}: ${{{{ secrets.{secret} }}}}" in workflow
    assert "length == 13" in workflow
    assert (
        '--secrets-file "$RUNNER_TEMP/ordinarium-production-worker-secrets.json"'
        in workflow
    )
    assert "if: ${{ always() }}" in workflow


def test_release_manifest_requires_exact_worker_versions_and_image_digests():
    manifest = _manifest()

    assert manifest["commit_sha"] == COMMIT
    assert set(manifest["container_images"]) == set(IMAGE_DIGESTS)
    assert all("@sha256:" in image for image in manifest["container_images"].values())
    deployment_manifest.validate_manifest(manifest, COMMIT)

    manifest["container_images"][
        "ordinarium-web"
    ] = "registry.cloudflare.com/account/ordinarium-web:mutable"
    with pytest.raises(ValueError, match="not pinned by digest"):
        deployment_manifest.validate_manifest(manifest, COMMIT)


def test_release_manifest_reports_the_actual_container_state():
    containers = _containers()
    containers[0]["state"] = "deploying"

    with pytest.raises(ValueError, match=r"state='deploying'"):
        deployment_manifest.create_manifest(
            COMMIT,
            _deployment("app-deployment", "app-version"),
            _version("app-version"),
            _deployment("alert-deployment", "alert-version"),
            _version("alert-version"),
            containers,
        )


def test_release_image_config_is_pinned_to_the_exact_built_digests():
    source = {
        "name": "ordinarium-app-staging",
        "containers": [
            {
                "name": item["name"],
                "image": f"../containers/{item['name']}/Dockerfile",
                "image_build_context": "..",
            }
            for item in _containers()
        ],
    }
    images = {item["name"]: item["image"] for item in _containers()}

    rendered = release_images.render_pinned_config(source, images)

    assert {item["name"]: item["image"] for item in rendered["containers"]} == images
    assert all("image_build_context" not in item for item in rendered["containers"])
    assert all("image_build_context" in item for item in source["containers"])


def test_release_image_digest_resolution_rejects_the_wrong_repository():
    repository = (
        "registry.cloudflare.com/04d97a760786b6d5cc30242a4851976e/ordinarium-web"
    )
    expected = f"{repository}@sha256:{'1' * 64}"

    assert release_images._digest_reference([expected], repository) == expected
    with pytest.raises(RuntimeError, match="expected one immutable digest"):
        release_images._digest_reference(
            [expected.replace("ordinarium-web", "ordinarium-documents")],
            repository,
        )


def test_production_renderer_uses_separate_resources_and_tested_images():
    app_source = json.loads((ROOT / "cloudflare" / "wrangler.jsonc").read_text())
    alert_source = json.loads(
        (ROOT / "cloudflare" / "wrangler.alerts.jsonc").read_text()
    )

    app, alerts = production_configs.render_configs(
        app_source,
        alert_source,
        _manifest(),
        "ordinarium.com",
        "production-database-id",
        "production-turnstile-site-key",
        "alerts@example.com",
    )

    assert app["name"] == "ordinarium-app-production"
    assert app["routes"] == [
        {"pattern": "ordinarium.com", "custom_domain": True},
        {"pattern": "www.ordinarium.com", "custom_domain": True},
    ]
    assert app["vars"]["APP_ORIGIN"] == "https://ordinarium.com"
    assert app["vars"]["SCHEDULED_RECONCILIATION_ENABLED"] == "true"
    assert app["d1_databases"][0]["database_name"] == "ordinarium-app-production"
    assert alerts["name"] == "ordinarium-alerts-production"
    assert all(
        container["name"].startswith("ordinarium-production-")
        for container in app["containers"]
    )
    assert all("@sha256:" in container["image"] for container in app["containers"])
    assert all(
        "image_build_context" not in container for container in app["containers"]
    )
    assert "ordinarium-app-staging-" not in json.dumps({"app": app, "alerts": alerts})


@pytest.mark.parametrize(
    "ref,dispatch,release,live,expected",
    [
        ("refs/heads/main", "a", "a", "a", True),
        ("refs/heads/main", "b", "a", "b", False),
        ("refs/heads/main", "a", "a", "b", False),  # advanced during approval
        ("refs/heads/topic", "a", "a", "a", False),
        ("refs/heads/main", "a", "a", "", False),
        ("refs/heads/main", "a", "a", None, False),
    ],
)
def test_production_main_guard(ref, dispatch, release, live, expected):
    workflow = (
        ROOT / ".github/workflows/promote-cloudflare-production.yml"
    ).read_text()
    step = workflow.split("&require-current-main", 1)[1].split("\n\n", 1)[0]
    guard = textwrap.dedent(step.split("run: |\n", 1)[1])
    fake_gh = """
        gh() {
            [[ "$*" == "api repos/example/app/git/ref/heads/main --jq .object.sha" ]] || return 2
            echo "$LIVE_SHA"
            return "$API_STATUS"
        }
    """
    result = subprocess.run(
        ["bash", "-e", "-c", fake_gh + guard],
        env={
            "GITHUB_REPOSITORY": "example/app",
            "GITHUB_REF": ref,
            "GITHUB_SHA": dispatch * 40,
            "COMMIT_SHA": release * 40,
            "LIVE_SHA": (live if live is not None else release) * 40,
            "API_STATUS": "1" if live is None else "0",
        },
        capture_output=True,
    )
    assert (result.returncode == 0) == expected
