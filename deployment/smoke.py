"""Build, prepare, deploy, exercise failure/rollback, and retain deployment evidence.

Default input is a synthetic fixture. --bundle uses an explicitly supplied real
ZIP; no dataset is downloaded or included in the distributable images.
"""

import argparse
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def smoke(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {"schemaVersion": 1, "result": "running", "checks": []}
    env = os.environ.copy()
    project = f"sail-check-{os.getpid()}-{time.time_ns()}"
    compose = ["docker", "compose", "-p", project, "-f", str(ROOT / "compose.yaml")]
    uid = str(os.getuid()) if hasattr(os, "getuid") else "1000"
    gid = str(os.getgid()) if hasattr(os, "getgid") else "1000"
    log = (output / "commands.log").open("w", encoding="utf-8")

    def run(command, *, required=True):
        print("RUN " + subprocess.list2cmdline(list(map(str, command))), flush=True)
        result = subprocess.run(
            list(map(str, command)),
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        )
        log.write(
            subprocess.list2cmdline(list(map(str, command)))
            + "\n"
            + result.stdout
            + "\n"
        )
        log.flush()
        if required and result.returncode:
            raise RuntimeError(result.stdout[-6000:])
        return result

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    base = f"http://127.0.0.1:{port}"

    def request(path, method="GET", body=None, expected=200, origin=None):
        headers = {"Origin": origin or base, "Content-Type": "application/json"}
        req = urllib.request.Request(
            base + path,
            method=method,
            headers=headers,
            data=json.dumps(body).encode() if body is not None else None,
        )
        try:
            response = urllib.request.urlopen(req, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            check(bool(response.headers.get("X-Request-Id")), "Missing request ID")
            data = response.read()
            check(
                response.status == expected,
                f"{path}: expected {expected}, got {response.status}",
            )
            return (
                json.loads(data)
                if data
                and "application/json" in response.headers.get("Content-Type", "")
                else data
            )

    def wait_status(path, expected=200):
        # Docker Desktop bind mounts may take a moment to observe a host write.
        deadline = time.monotonic() + 10
        while True:
            try:
                return request(path, expected=expected)
            except RuntimeError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.2)

    try:
        commit = run(["git", "rev-parse", "HEAD"]).stdout.strip()
        dirty = bool(run(["git", "status", "--porcelain"]).stdout.strip())
        release = commit + ("-dirty" if dirty else "")
        report.update(
            commit=commit,
            dirty=dirty,
            release=release,
            inputKind="real_bundle" if args.bundle else "synthetic_fixture",
        )
        report["sourceSha256"] = {
            str(p.relative_to(ROOT)): digest(p)
            for p in sorted(ROOT.rglob("*"))
            if p.is_file()
            and not any(
                part.startswith(".")
                or part
                in {
                    "node_modules",
                    "__pycache__",
                    "tmp",
                    "output",
                    "dist",
                    "test-results",
                }
                for part in p.relative_to(ROOT).parts
            )
            and p.suffix
            in {".py", ".mjs", ".js", ".css", ".json", ".yaml", ".yml", ".sh"}
        }
        report["sourceSha256"]["Dockerfile"] = digest(ROOT / "Dockerfile")
        report["sourceSha256"][".dockerignore"] = digest(ROOT / ".dockerignore")
        if args.bundle:
            bundle = args.bundle.resolve()
            config = json.loads(
                (ROOT / "frontend/config/reproduction-bundle.json").read_text(
                    encoding="utf-8"
                )
            )
            checksum = args.sha256 or config["sha256"]
        else:
            sys.path[:0] = [
                str(ROOT / "frontend/tests"),
                str(ROOT / "frontend/scripts"),
            ]
            from data_bundle import build_bundle
            from test_library_analysis import analysis_fixture

            source, _, _ = analysis_fixture(output)
            bundle = output / "synthetic.zip"
            _, checksum = build_bundle(source, bundle, ["r"])
        check(digest(bundle) == checksum, "Bundle checksum mismatch")
        report["bundleSha256"] = checksum
        images = {
            target: f"sail-data-{target}:{release}" for target in ("prepare", "web")
        }
        # Build from current source bytes, with fake local artifacts present.
        # Never seed or remove files in the developer's real frontend directories.
        context = output / "build-context"
        context.mkdir()
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        for name in tracked.decode("utf-8").split("\0"):
            if not name or not (ROOT / name).is_file():
                continue
            target = context / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        canaries = [
            ".env",
            ".git/config",
            "frontend/.env.local",
            "frontend/.local/private-canary.txt",
            "frontend/.local/nested/private.py",
            "frontend/dist/index.html",
            "frontend/dist/old-build-canary.txt",
            "frontend/node_modules/local-package/index.js",
            "frontend/test-results/private-canary.txt",
            "frontend/playwright-report/index.html",
            "frontend/src/.env.private",
            "frontend/src/cache/private.bin",
            "frontend/scripts/__pycache__/private.pyc",
            "sail_data/__pycache__/private.pyc",
            "experiments/predictor/.env",
            "experiments/predictor/results/private-canary.json",
            "experiments/predictor/runs/private-canary.json",
            "experiments/predictor/__pycache__/private.pyc",
        ]
        for name in canaries:
            path = context / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic local artifact; never package", encoding="utf-8")
        report["buildContextCanaries"] = canaries
        for target, name in images.items():
            run(
                [
                    "docker",
                    "build",
                    "--target",
                    target,
                    "--build-arg",
                    f"SAIL_RELEASE={release}",
                    "-t",
                    name,
                    context,
                ]
            )
            # web legitimately contains a new dist/index.html; the old marker
            # and all other local files must be absent from both images.
            forbidden = [
                f"/app/{p}" for p in canaries if p != "frontend/dist/index.html"
            ]
            if target == "prepare":
                forbidden.append("/app/frontend/dist")
            run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--entrypoint",
                    "node",
                    name,
                    "-e",
                    "const fs=require('node:fs'); for(const p of "
                    + json.dumps(forbidden)
                    + "){if(fs.existsSync(p))throw new Error('Local artifact copied: '+p)}",
                ]
            )
        report["checks"].append(
            "both_images_exclude_seeded_local_artifacts_and_old_build"
        )
        report["images"] = {
            target: json.loads(run(["docker", "image", "inspect", name]).stdout)[0][
                "Id"
            ]
            for target, name in images.items()
        }
        report["imageTags"] = images
        report["docker"] = json.loads(
            run(["docker", "version", "--format", "{{json .Server}}"]).stdout
        )
        runtime = output / "runtime"
        runtime.mkdir()
        prepared = runtime / "prepared"
        reviews = output / "reviews"
        reviews.mkdir()
        for path in (bundle.parent, runtime, reviews):
            check("," not in str(path), "Docker bind paths cannot contain commas")
        run(
            [
                "docker",
                "run",
                "--rm",
                "--user",
                f"{uid}:{gid}",
                "--mount",
                f"type=bind,source={bundle.parent},target=/input,readonly",
                "--mount",
                f"type=bind,source={runtime},target=/data",
                images["prepare"],
                "--bundle",
                f"/input/{bundle.name}",
                "--sha256",
                checksum,
                "--output",
                "/data/prepared",
            ]
        )
        report["reproduction"] = json.loads(
            (prepared / "reproduction-report.json").read_text(encoding="utf-8")
        )
        report["checks"].append("prepared_from_checksummed_inputs")
        env.update(
            SAIL_WEB_IMAGE=images["web"],
            SAIL_DATA_DIR=str(prepared),
            SAIL_REVIEWS_DIR=str(reviews),
            SAIL_UID=uid,
            SAIL_GID=gid,
            SAIL_PORT=str(port),
        )
        run([*compose, "up", "-d", "--wait", "--wait-timeout", "90"])
        report["readiness"] = request("/health/ready")
        check(report["readiness"]["release"] == release, "Wrong image is serving")
        request("/health/live")
        check(b"<html" in request("/").lower(), "Missing UI")
        catalog = request("/api/catalog")
        for race in catalog["races"]:
            if race["status"] in {"gps_ready", "analysis_ready"}:
                request(f"/api/races/{race['id']}?generation={catalog['generation']}")
                request(
                    f"/api/maneuvers/{race['id']}?generation={catalog['generation']}"
                )
        report["checks"].append("ui_catalog_sessions_maneuvers_and_health")
        metrics = request("/health/metrics")
        check(metrics["requests"]["completed"] > 0, "HTTP counters missing")
        check(metrics["memoryBytes"]["rss"] > 0, "Memory sample missing")
        check(
            metrics["lastObservedGeneration"] == catalog["generation"],
            "Data version missing",
        )
        check(
            metrics["predictorStatusUrl"] == "/api/catalog",
            "Missing predictor status link",
        )
        report["observability"] = {"beforeFailure": metrics}
        state = json.loads((prepared / "predictor/current.json").read_bytes())
        status = catalog.get("predictor", {})
        check(
            status.get("current") and not status.get("failedAt"),
            "Predictor not current",
        )
        check(status.get("modelId") == state["modelId"], "Wrong model is serving")
        windows = 0
        for predicted_id, metadata in state["races"].items():
            prediction = request(
                f"/api/predictions/{predicted_id}?generation={catalog['generation']}"
            )
            count = sum(len(values) for values in prediction["boats"].values())
            check(
                prediction["modelId"] == state["modelId"], "Prediction model mismatch"
            )
            check(count == metadata["windows"], "Prediction coverage mismatch")
            windows += count
        if args.bundle:
            check(windows > 0, "Real bundle has no predictions to verify")
        report["predictor"] = dict(
            modelId=state["modelId"],
            decision=state["review"],
            races=len(state["races"]),
            windows=windows,
            current=status["current"],
        )
        report["checks"].append("predictor_manifest_monitoring_and_prediction_api")
        race_id = catalog["defaultRaceId"]
        review_url = f"/api/reviews/{race_id}"
        review = request(review_url)
        review["settings"]["markWindowS"] = 7
        request(
            review_url, "PUT", review, expected=403, origin="https://example.invalid"
        )
        saved = request(review_url, "PUT", review)
        check(saved["revision"] == 1, "Review not persisted")
        run([*compose, "down"])
        archive = output / "reviews-backup.zip"
        restored = output / "restored-reviews"
        backup = json.loads(
            run(
                [
                    sys.executable,
                    "deployment/reviews_backup.py",
                    "backup",
                    "--source",
                    reviews,
                    "--archive",
                    archive,
                ]
            ).stdout
        )
        run(
            [
                sys.executable,
                "deployment/reviews_backup.py",
                "restore",
                "--archive",
                archive,
                "--target",
                restored,
                "--sha256",
                backup["sha256"],
            ]
        )
        env["SAIL_REVIEWS_DIR"] = str(restored)
        report["reviewBackup"] = backup
        run([*compose, "up", "-d", "--wait", "--wait-timeout", "90"])
        check(request(review_url) == saved, "Review lost after replacing container")
        report["checks"].append("review_backup_restored_to_new_directory")
        report["checks"].append(
            "reviews_survive_container_replacement_and_reject_foreign_origin"
        )
        run(
            [
                *compose,
                "exec",
                "-T",
                "web",
                "node",
                "-e",
                "try{require('fs').writeFileSync('/data/.write-probe','x');process.exit(1)}catch(e){if(e.code!=='EROFS')throw e}",
            ]
        )
        report["checks"].append("analysis_volume_is_read_only")
        # Faults only affect the fresh test output, never a user's library.
        catalog_file = prepared / "catalog.json"
        original = catalog_file.read_bytes()
        try:
            catalog_file.write_bytes(b"{")
            wait_status("/health/ready", expected=503)
            request("/health/live")
            request("/api/catalog", expected=500)
        finally:
            catalog_file.write_bytes(original)
        wait_status("/health/ready")
        report["checks"].append("readiness_detects_broken_catalog_and_recovers")
        metrics = request("/health/metrics")
        check(metrics["requests"]["serverErrors"] >= 2, "Failures not counted")
        report["observability"]["afterRecovery"] = metrics
        container = run([*compose, "ps", "-q", "web"]).stdout.strip()
        raw_logs = run(["docker", "logs", container]).stdout.splitlines()
        events = []
        for line in raw_logs:
            try:
                event = json.loads(line)
                if isinstance(event, dict) and event.get("event") == "http_request":
                    events.append(event)
            except ValueError:
                pass
        failures = [
            event
            for event in events
            if event.get("status") == 500 and event.get("route") == "/api/catalog"
        ]
        check(
            bool(failures) and failures[-1]["errorCode"] == "INVALID_JSON",
            "Failure log missing",
        )
        check(
            all(
                event.get("requestId") and event.get("durationMs") >= 0
                for event in events
            ),
            "Missing request diagnostics",
        )
        report["observability"]["verifiedHttpLogCount"] = len(events)
        report["checks"].append("versioned_http_logs_metrics_and_failure_diagnostics")
        # The maneuvers endpoint depends on the generation report after startup.
        report_file = prepared / "library" / catalog["generation"] / "report.json"
        original_report = report_file.read_bytes()
        try:
            report_file.unlink()
            wait_status("/health/ready", expected=503)
            wait_status(f"/api/maneuvers/{race_id}", expected=404)
            request("/health/live")
        finally:
            report_file.write_bytes(original_report)
        wait_status("/health/ready")
        request(f"/api/maneuvers/{race_id}")
        report["checks"].append(
            "readiness_detects_missing_maneuver_report_and_recovers"
        )
        bad = output / "invalid-release-data"
        bad.mkdir()
        (bad / "catalog.json").write_text("{", encoding="utf-8")
        env["SAIL_DATA_DIR"] = str(bad)
        rejected = run(
            [*compose, "up", "-d", "--wait", "--wait-timeout", "25"], required=False
        )
        check(rejected.returncode != 0, "Broken release was accepted")
        run([*compose, "logs", "--no-color"], required=False)
        env["SAIL_DATA_DIR"] = str(prepared)
        run([*compose, "up", "-d", "--wait", "--wait-timeout", "90"])
        request("/health/ready")
        check(request(review_url) == saved, "Rollback lost reviews")
        report["checks"].append("invalid_release_rejected_and_previous_pair_restored")
        run(
            [
                "docker",
                "run",
                "--rm",
                "--entrypoint",
                "sh",
                images["web"],
                "-c",
                "test ! -e /app/.git && test ! -e /app/frontend/.local && test ! -e /app/frontend/node_modules && test ! -e /data/catalog.json",
            ]
        )
        report["checks"].append("runtime_image_excludes_datasets_git_and_dependencies")
        report["result"] = "passed"
        return report
    except Exception as error:
        report.update(result="failed", error=str(error))
        raise
    finally:
        if "SAIL_WEB_IMAGE" in env:
            run([*compose, "logs", "--no-color"], required=False)
            run([*compose, "down"], required=False)
        (output / "deployment-report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        log.close()
        print(f"Evidence: {output / 'deployment-report.json'}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--sha256")
    smoke(parser.parse_args())
