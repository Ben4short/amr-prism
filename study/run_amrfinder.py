#!/usr/bin/env python3
"""Download the study genomes and run NCBI AMRFinderPlus on each assembly.

Run inside the GitHub Actions workflow. Requires `amrfinder` on PATH.
Outputs are written to study/amrfinder_out/ and uploaded as an artifact.
"""
import csv
import json
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
MANIFEST = ROOT / "genomes.csv"
OUT = ROOT / "amrfinder_out"
DOWNLOADS = OUT / "downloads"
RAW = OUT / "raw"

for directory in (OUT, DOWNLOADS, RAW):
    directory.mkdir(parents=True, exist_ok=True)


def run(cmd):
    result = subprocess.run(cmd, text=True, capture_output=True)
    log = "\n".join([
        "$ " + " ".join(cmd),
        "exit code: " + str(result.returncode),
        "--- stdout ---",
        result.stdout or "",
        "--- stderr ---",
        result.stderr or "",
    ])
    return result, log


def download(url, destination, attempts=4):
    last = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=180) as response, destination.open("wb") as handle:
                shutil.copyfileobj(response, handle)
            return
        except Exception as exc:  # pragma: no cover - network retry
            last = exc
            print(f"download attempt {attempt} failed for {destination.name}: {exc}", file=sys.stderr)
            time.sleep(3 * attempt)
    raise last


version_result, version_log = run(["amrfinder", "-V"])
(OUT / "version.txt").write_text(version_log, encoding="utf-8")
if "Database version:" not in version_log:
    update_result, update_log = run(["amrfinder", "-u"])
    (OUT / "database_update.txt").write_text(update_log, encoding="utf-8")
    if update_result.returncode != 0:
        print("amrfinder -u failed", file=sys.stderr)
        sys.exit(1)
    version_result, version_log = run(["amrfinder", "-V"])
    (OUT / "version.txt").write_text(version_log, encoding="utf-8")

with MANIFEST.open(newline="", encoding="utf-8-sig") as handle:
    genomes = list(csv.DictReader(handle))

failures = []
summary = []
combined_rows = []
combined_header = None

for genome in genomes:
    isolate = genome["isolate_id"]
    accession = genome["assembly_accession"]
    fasta = RAW / (isolate + ".fasta")
    tsv = RAW / (isolate + ".tsv")
    log_path = RAW / (isolate + ".log")
    print(f"[{isolate}] {accession}", flush=True)

    try:
        zip_path = DOWNLOADS / (isolate + ".zip")
        url = (
            "https://api.ncbi.nlm.nih.gov/datasets/v2alpha/genome/accession/"
            + accession
            + "/download?include_annotation_type=GENOME_FASTA"
        )
        if not zip_path.exists():
            download(url, zip_path)
        with zipfile.ZipFile(zip_path) as archive:
            members = [name for name in archive.namelist() if name.endswith("_genomic.fna")]
            if not members:
                raise RuntimeError("No _genomic.fna in NCBI dataset archive")
            with archive.open(members[0]) as source, fasta.open("wb") as target:
                shutil.copyfileobj(source, target)

        cmd = ["amrfinder", "--nucleotide", str(fasta), "--name", isolate, "--output", str(tsv)]
        organism = genome.get("amrfinder_organism", "").strip()
        if organism:
            cmd += ["--organism", organism]
        result, log = run(cmd)
        log_path.write_text(log, encoding="utf-8")
        if result.returncode != 0:
            raise RuntimeError("AMRFinderPlus failed (see " + log_path.name + ")")

        with tsv.open(newline="", encoding="utf-8") as handle:
            reader = csv.reader(handle, delimiter="\t")
            header = next(reader)
            rows = list(reader)
        if combined_header is None:
            combined_header = header
        elif header != combined_header:
            raise RuntimeError("Unexpected AMRFinderPlus column layout for " + isolate)

        amr_rows = [
            row for row in rows
            if len(row) > len(header) - 1
            and row[header.index("Element type")] == "AMR"
        ]
        for row in amr_rows:
            combined_rows.append(
                [isolate, genome["species_label"], accession] + row
            )
        summary.append({
            "isolate_id": isolate,
            "species": genome["species_label"],
            "assembly_accession": accession,
            "organism_option": organism,
            "total_rows": len(rows),
            "amr_rows": len(amr_rows),
            "status": "ok",
        })
    except Exception as exc:
        message = f"[{isolate}] FAILED: {exc}"
        print(message, file=sys.stderr, flush=True)
        log_path.write_text(message + "\n", encoding="utf-8")
        summary.append({
            "isolate_id": isolate,
            "species": genome["species_label"],
            "assembly_accession": accession,
            "organism_option": genome.get("amrfinder_organism", ""),
            "total_rows": 0,
            "amr_rows": 0,
            "status": "failed: " + str(exc),
        })
        failures.append(isolate)

combined_path = OUT / "amrfinder_combined.tsv"
with combined_path.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
    writer.writerow(["isolate", "species", "assembly_accession"] + combined_header)
    writer.writerows(combined_rows)

summary_path = OUT / "summary.csv"
with summary_path.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=[
        "isolate_id", "species", "assembly_accession", "organism_option",
        "total_rows", "amr_rows", "status",
    ])
    writer.writeheader()
    writer.writerows(summary)

status = {
    "genomes": len(genomes),
    "succeeded": len(genomes) - len(failures),
    "failed": failures,
    "software_version": version_log,
    "combined_rows": len(combined_rows),
}
(OUT / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")

print(f"Done: {status['succeeded']}/{len(genomes)} genomes, {len(combined_rows)} AMR rows", flush=True)
if failures:
    sys.exit("Failed isolates: " + ", ".join(failures))
