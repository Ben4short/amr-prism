#!/usr/bin/env python3
"""Retrieve NCBI AMRFinderPlus calls for the study assemblies.

NCBI Pathogen Detection screens public assemblies with AMRFinderPlus and
publishes the per-element results in MicroBIGG-E.  This script uses that
public AMRFinderPlus output for the GCA assembly paired with each RefSeq
assembly in genomes.csv, formatting it like an AMRFinderPlus TSV for the app.

Inputs:
  study/genomes.csv

Outputs in study/amrfinder_out/:
  raw/ncbi_isolates.json
  raw/ncbi_amr.json
  amrfinder_combined.tsv
  summary.csv
  status.json
  version.txt
"""
import csv
import json
import pathlib
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "amrfinder_out"
RAW = OUT / "raw"
RAW.mkdir(parents=True, exist_ok=True)

BACKEND = "https://www.ncbi.nlm.nih.gov/pathogens/pathogens-srv/"
PAGE_SIZE = 1000

ISOLATE_FIELDS = [
    "asm_acc", "target_acc", "amrfinderplus_version",
    "refgene_db_version", "amrfinderplus_analysis_type",
]
AMR_FIELDS = [
    "asm_acc", "target_acc", "element_symbol", "element_name", "type",
    "scope", "subtype", "class", "subclass", "amr_method",
    "pct_ref_coverage", "pct_ref_identity", "closest_reference_acc",
    "closest_reference_name", "contig_acc", "start_on_contig",
    "end_on_contig", "strand", "amrfinderplus_version", "refgene_db_version",
]

COMBINED_HEADER = [
    "isolate", "species", "assembly_accession",
    "Gene symbol", "Gene name", "Sequence name", "Class", "Subclass",
    "Element type", "Element subtype", "% Identity to reference sequence",
    "% Coverage of reference sequence", "Contig id", "Start", "Stop",
    "Strand", "Method", "Accession of closest sequence",
    "Name of closest sequence", "Scope",
]


def retrieve(collection, fields, expression):
    """Retrieve every row matching expression from the Pathogen Detection API."""
    rows = []
    start = 0
    total = None
    while True:
        params = {
            "filter": expression,
            "fl": ",".join(fields),
            "limit": str(PAGE_SIZE),
            "start": str(start),
        }
        url = BACKEND + "?action=retrieve&collection=" + collection
        data = urllib.parse.urlencode(params).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = json.load(response)
        if not payload.get("success"):
            raise RuntimeError(payload.get("error") or "API request failed")
        content = payload["ngout"]["data"]["content"]
        total = payload["ngout"]["data"]["totalCount"]
        rows.extend(content)
        start += len(content)
        print(f"  {collection}: {start}/{total} rows", flush=True)
        if not content or start >= total:
            break
    return rows, total


def main():
    with (ROOT / "genomes.csv").open(newline="", encoding="utf-8-sig") as handle:
        genomes = list(csv.DictReader(handle))

    by_gca = {}
    for genome in genomes:
        gca = genome["assembly_accession"].replace("GCF_", "GCA_", 1)
        by_gca[gca] = genome

    expression = "asm_acc:(" + " OR ".join(sorted(by_gca)) + ")"
    print("Querying NCBI Pathogen Detection AMRFinderPlus results", flush=True)
    isolates, isolate_total = retrieve("isolates", ISOLATE_FIELDS, expression)
    amr_rows, amr_total = retrieve("amr", AMR_FIELDS, expression)

    (RAW / "ncbi_isolates.json").write_text(
        json.dumps(isolates, indent=2) + "\n", encoding="utf-8"
    )
    (RAW / "ncbi_amr.json").write_text(
        json.dumps(amr_rows, indent=2) + "\n", encoding="utf-8"
    )

    versions = {}
    for row in amr_rows:
        software = row.get("amrfinderplus_version") or "unknown"
        database = row.get("refgene_db_version") or "unknown"
        versions[(software, database)] = versions.get((software, database), 0) + 1
    if versions:
        software, database = max(versions, key=versions.get)
        version_note = "; ".join(
            f"{v[0]} / {v[1]} ({n} rows)" for v, n in sorted(versions.items())
        )
    else:
        software = database = "unknown"
        version_note = "No AMRFinderPlus result rows returned"
    (OUT / "version.txt").write_text(
        "Source: NCBI Pathogen Detection MicroBIGG-E (AMRFinderPlus output)\n"
        f"Software version: {software}\n"
        f"Database version: {database}\n"
        f"Observed versions: {version_note}\n",
        encoding="utf-8",
    )

    combined_rows = []
    counts = {genome["isolate_id"]: 0 for genome in genomes}
    for row in amr_rows:
        if row.get("type") != "AMR":
            continue
        gca = row.get("asm_acc", "")
        genome = by_gca.get(gca)
        if not genome:
            continue
        isolate = genome["isolate_id"]
        combined_rows.append([
            isolate,
            genome["species_label"],
            genome["assembly_accession"],
            row.get("element_symbol", ""),
            row.get("element_name", ""),
            row.get("element_name", ""),
            row.get("class", ""),
            row.get("subclass", ""),
            row.get("type", ""),
            row.get("subtype", ""),
            row.get("pct_ref_identity", ""),
            row.get("pct_ref_coverage", ""),
            row.get("contig_acc", ""),
            row.get("start_on_contig", ""),
            row.get("end_on_contig", ""),
            row.get("strand", ""),
            row.get("amr_method", ""),
            row.get("closest_reference_acc", ""),
            row.get("closest_reference_name", ""),
            row.get("scope", ""),
        ])
        counts[isolate] += 1

    combined = OUT / "amrfinder_combined.tsv"
    with combined.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(COMBINED_HEADER)
        writer.writerows(combined_rows)

    found_gcas = {row.get("asm_acc") for row in isolates}
    with (OUT / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "isolate_id", "species", "assembly_accession", "paired_genbank_accession",
            "pathogen_detection_target", "amr_rows", "status",
        ])
        for genome in genomes:
            gca = genome["assembly_accession"].replace("GCF_", "GCA_", 1)
            target_rows = [
                row for row in isolates if row.get("asm_acc") == gca
            ]
            writer.writerow([
                genome["isolate_id"],
                genome["species_label"],
                genome["assembly_accession"],
                gca,
                ";".join(sorted({r.get("target_acc", "") for r in target_rows})),
                counts[genome["isolate_id"]],
                "ok" if gca in found_gcas else "no Pathogen Detection record",
            ])

    status = {
        "source": "NCBI Pathogen Detection MicroBIGG-E (AMRFinderPlus output)",
        "genomes": len(genomes),
        "assemblies_with_targets": len(found_gcas),
        "isolate_rows_returned": isolate_total,
        "all_element_rows_returned": amr_total,
        "amr_rows_written": len(combined_rows),
        "software_version": software,
        "database_version": database,
    }
    (OUT / "status.json").write_text(
        json.dumps(status, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Done: {len(combined_rows)} AMR rows for "
        f"{sum(1 for n in counts.values() if n)}/{len(genomes)} isolates",
        flush=True,
    )


if __name__ == "__main__":
    main()
