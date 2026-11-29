#!/usr/bin/env python3
"""Turn AMRFinderPlus results into app-ready study data.

Inputs:
  study/amrfinder_out/amrfinder_combined.tsv
  study/genomes.csv
  study/amrfinder_out/version.txt

Outputs:
  study/amr-prism-study.json     importable dataset with gene calls, blank lab results
  study/amrfinder_report.md      methods and run summary
  patches assets/js/data.js      embeds the gene calls into AMR.STUDY
"""
import csv
import datetime as dt
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
STUDY = ROOT / "study"
OUT = STUDY / "amrfinder_out"
COMBINED = OUT / "amrfinder_combined.tsv"
GENOMES = STUDY / "genomes.csv"
VERSION = OUT / "version.txt"
DATA_JS = ROOT / "assets" / "js" / "data.js"

DRUG_PANEL = [
    "ampicillin", "amoxicillin", "cefuroxime", "ceftriaxone",
    "cefepime", "ciprofloxacin", "gentamicin", "imipenem",
]


def js_string(value):
    return json.dumps(str(value or ""), ensure_ascii=False)


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def main():
    if not COMBINED.exists():
        raise SystemExit("Missing " + str(COMBINED) + ". Run the AMRFinderPlus workflow first.")

    with COMBINED.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))

    with GENOMES.open(newline="", encoding="utf-8-sig") as handle:
        genomes = list(csv.DictReader(handle))

    version = VERSION.read_text(encoding="utf-8") if VERSION.exists() else "AMRFinderPlus version unavailable"
    software = re.search(r"Software version:\s*(\S+)", version)
    database = re.search(r"Database version:\s*(\S+)", version)
    software_version = software.group(1) if software else "unknown"
    database_version = database.group(1) if database else "unknown"

    genes_by_isolate = {}
    for row in rows:
        isolate = row["isolate"]
        gene = {
            "symbol": row.get("Gene symbol", ""),
            "name": row.get("Sequence name", "") or row.get("Gene symbol", ""),
            "class": row.get("Class", "") or "",
            "subclass": row.get("Subclass", "") or "",
            "mechanism": "",
            "type": "AMR",
            "subtype": row.get("Element subtype", "") or "",
            "identity": number(row.get("% Identity to reference sequence")),
            "coverage": number(row.get("% Coverage of reference sequence")),
            "contig": row.get("Contig id", "") or "",
            "start": row.get("Start", "") or "",
            "stop": row.get("Stop", "") or "",
            "strand": row.get("Strand", "") or "",
            "method": row.get("Method", "") or "",
            "accession": row.get("Accession of closest sequence", "") or "",
            "product": row.get("Name of closest sequence", "") or "",
            "scope": row.get("Scope", "") or "",
        }
        if not gene["symbol"]:
            continue
        genes_by_isolate.setdefault(isolate, []).append(gene)

    isolates = []
    counts = []
    for genome in genomes:
        isolate_id = genome["isolate_id"]
        genes = genes_by_isolate.get(isolate_id, [])
        counts.append((isolate_id, genome["species_label"], len(genes)))
        isolates.append({
            "id": isolate_id,
            "species": genome["species_label"],
            "source": "Public genome",
            "collectionDate": "",
            "location": "",
            "age": "",
            "sex": "",
            "notes": (
                "RefSeq " + genome["assembly_accession"] + " (" + genome["organism_name"] + "). "
                "AMRFinderPlus " + software_version + " / database " + database_version + ". "
                "Enter the lab AST result in Lab results."
            ),
            "genes": genes,
            "phenotypes": [],
            "images": [],
        })

    dataset = {
        "id": "fy-study-2026-amrfinder",
        "name": "Final-year study · AMRFinderPlus gene calls",
        "description": (
            "Fifty public RefSeq genomes (10 each of E. coli, P. mirabilis, K. pneumoniae, "
            "Enterococcus spp. and P. aeruginosa) screened with AMRFinderPlus "
            + software_version + " (database " + database_version + "). "
            "Lab AST phenotypes are blank and ready for entry."
        ),
        "createdAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "source": "NCBI RefSeq + AMRFinderPlus",
        "drugPanel": DRUG_PANEL,
        "images": [],
        "isolates": isolates,
    }
    json_path = STUDY / "amr-prism-study.json"
    json_path.write_text(json.dumps(dataset, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Build the embedded STUDY_GENES object for data.js.
    blocks = []
    for isolate_id in sorted(genes_by_isolate):
        entries = []
        for gene in genes_by_isolate[isolate_id]:
            fields = [
                "name", "class", "subclass", "mechanism", "type", "subtype",
                "contig", "start", "stop", "strand", "method", "accession", "product", "scope",
            ]
            parts = ["symbol: " + js_string(gene["symbol"])]
            parts += [k + ": " + js_string(gene[k]) for k in fields]
            parts += [
                "identity: " + (str(gene["identity"]) if gene["identity"] is not None else "null"),
                "coverage: " + (str(gene["coverage"]) if gene["coverage"] is not None else "null"),
            ]
            entries.append("      { " + ", ".join(parts) + " }")
        blocks.append("    " + js_string(isolate_id) + ": [\n" + ",\n".join(entries) + "\n    ]")
    genes_js = "  const STUDY_GENES = {\n" + ",\n".join(blocks) + "\n  };\n" if blocks else "  const STUDY_GENES = {};\n"

    source = DATA_JS.read_text(encoding="utf-8")
    start_markers = [
        marker for marker in (
            "  /* Final-year study scaffold",
            "  /* Final-year study ·",
        ) if marker in source
    ]
    if not start_markers:
        raise SystemExit("Could not find the study scaffold marker in assets/js/data.js")
    end_marker = "  AMR.STUDY = {"
    start = min(source.index(marker) for marker in start_markers)
    end = source.index(end_marker, start)
    replacement = (
        "  /* Final-year study · 5 species x 10 public genomes.                  */\n"
        "  /* Gene calls below come from AMRFinderPlus; lab phenotypes are blank. */\n"
        + genes_js
        + "  const STUDY_SPECIES = [\n"
        "    { code: 'EC', name: 'Escherichia coli' },\n"
        "    { code: 'PM', name: 'Proteus mirabilis' },\n"
        "    { code: 'KP', name: 'Klebsiella pneumoniae' },\n"
        "    { code: 'EF', name: 'Enterococcus spp.' },\n"
        "    { code: 'PA', name: 'Pseudomonas aeruginosa' }\n"
        "  ];\n\n"
        "  const STUDY_ISOLATES = [];\n"
        "  STUDY_SPECIES.forEach(function (sp) {\n"
        "    for (let i = 1; i <= 10; i++) {\n"
        "      const id = sp.code + '-' + String(i).padStart(2, '0');\n"
        "      STUDY_ISOLATES.push(iso({\n"
        "        id: id,\n"
        "        species: sp.name,\n"
        "        source: 'Public genome',\n"
        "        collectionDate: '',\n"
        "        location: '',\n"
        "        age: '',\n"
        "        sex: '',\n"
        "        notes: 'Public RefSeq genome screened with AMRFinderPlus. Enter the lab AST result in Lab results.',\n"
        "        genes: (STUDY_GENES[id] || []).slice(),\n"
        "        phenotypes: [],\n"
        "        images: []\n"
        "      }));\n"
        "    }\n"
        "  });\n\n"
    )
    DATA_JS.write_text(source[:start] + replacement + source[end:], encoding="utf-8")

    report = [
        "# AMRFinderPlus screen · final-year study",
        "",
        "Generated " + dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "",
        "## Methods",
        "",
        "- Gene calls: published AMRFinderPlus results from NCBI Pathogen Detection",
        "  (MicroBIGG-E), retrieved for the GCA assembly paired with each RefSeq genome.",
        "- Software/database versions are recorded per row in `amrfinder_out/status.json`;",
        "  the most frequent pair is AMRFinderPlus " + software_version + " with database " + database_version + ".",
        "- Input: 50 NCBI RefSeq complete assemblies, 10 per study species (see `genomes.csv`).",
        "- Only rows with element type `AMR` were retained; versions and all source rows",
        "  are preserved in `amrfinder_out/raw/`.",
        "- Lab AST phenotypes remain blank until entered in the Lab results view.",
        "",
        "## Gene calls per isolate",
        "",
        "| Isolate | Species | AMR rows |",
        "|---|---|---:|",
    ]
    report += ["| " + a + " | " + b + " | " + str(c) + " |" for a, b, c in counts]
    report += [
        "",
        "Total AMR rows: " + str(len(rows)),
        "",
        "## Outputs",
        "",
        "- `amrfinder_out/amrfinder_combined.tsv` — combined AMR-only table.",
        "- `amrfinder_out/raw/ncbi_amr.json` — full source rows from MicroBIGG-E.",
        "- `amrfinder_out/raw/ncbi_isolates.json` — target/version metadata.",
        "- `amrfinder_out/status.json` — provenance and counts.",
        "- `amr-prism-study.json` — app dataset with gene calls and blank lab results.",
        "",
    ]
    (STUDY / "amrfinder_report.md").write_text("\n".join(report), encoding="utf-8")

    total = sum(c for _, _, c in counts)
    print("Wrote study JSON, report, and embedded", total, "AMR gene calls into data.js")


if __name__ == "__main__":
    main()
