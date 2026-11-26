"""Register source files saved from the providers, preserving the original bytes."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prepare(source_dir):
    if RAW.exists():
        raise ValueError("data/raw already exists. Keep it for later runs or move it aside before registering another snapshot.")
    registry = read_json(ROOT / "sources.json")
    records = []
    RAW.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=RAW.parent, prefix=".inputs-") as tmp:
        staging = Path(tmp) / "raw"
        staging.mkdir()
        for name, source in registry["files"].items():
            path = source_dir / name
            if not path.is_file():
                raise ValueError(f"Missing input {name}. Save the official response from sources.json under that filename.")
            body = path.read_bytes()
            sha = hashlib.sha256(body).hexdigest()
            matches = sha == source["sha256"]
            if source["pin"] and not matches:
                raise ValueError(f"The pinned WEO file {name} does not match the reference SHA-256. Expected {source['sha256']}, found {sha}.")
            version = source["version"]
            if name.endswith(".json"):
                document = json.loads(body)
                if name == "wdi_observations.json":
                    if not isinstance(document, list) or len(document) != 2 or not isinstance(document[0], dict) or not document[0].get("lastupdated"):
                        raise ValueError(f"Invalid WDI response in {name}. Save the raw JSON from the URL in sources.json.")
                    version = "WDI live snapshot; lastupdated=" + document[0]["lastupdated"]
            (staging / name).write_bytes(body)
            records.append({"file": name, "status": "saved", "sha256": sha, "bytes": len(body),
                            "dataset_version": version, "source_url": source["url"],
                            "publisher": source["publisher"], "matches_reference": matches})
        result = {"registered_at_utc": datetime.now(timezone.utc).isoformat(),
                  "reference_acquisition_date": registry["reference_acquisition_date"],
                  "reference_match": all(r["matches_reference"] for r in records), "files": records}
        write_json(staging / "manifest.json", result)
        staging.rename(RAW)
    return result


def check_manifest():
    if not (RAW / "manifest.json").is_file():
        raise ValueError("Local input manifest is missing. Run python -m pipeline prepare --from-dir inputs first.")
    registry = read_json(ROOT / "sources.json")["files"]
    manifest = read_json(RAW / "manifest.json")
    files = manifest["files"]
    if len(files) != len(registry) or {r["file"] for r in files} != registry.keys():
        raise ValueError("Input manifest does not contain exactly the five registered source files.")
    for record in files:
        name = record["file"]
        source = registry[name]
        if source["pin"] and record["sha256"] != source["sha256"]:
            raise ValueError(f"Input manifest does not match the pinned WEO checksum for {name}.")
        if record["matches_reference"] != (record["sha256"] == source["sha256"]):
            raise ValueError(f"Reference match is inconsistent for {name}.")
    if manifest["reference_match"] != all(r["matches_reference"] for r in files):
        raise ValueError("Reference match is inconsistent in the input manifest.")
    return manifest
