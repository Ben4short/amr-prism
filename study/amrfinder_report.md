# AMRFinderPlus screen · final-year study

Generated 2026-11-29 11:33 UTC

## Methods

- Gene calls: published AMRFinderPlus results from NCBI Pathogen Detection
  (MicroBIGG-E), retrieved for the GCA assembly paired with each RefSeq genome.
- Software/database versions are recorded per row in `amrfinder_out/status.json`;
  the most frequent pair is AMRFinderPlus 4.2.7 with database 2026-03-24.1.
- Input: 50 NCBI RefSeq complete assemblies, 10 per study species (see `genomes.csv`).
- Only rows with element type `AMR` were retained; versions and all source rows
  are preserved in `amrfinder_out/raw/`.
- Lab AST phenotypes remain blank until entered in the Lab results view.

## Gene calls per isolate

| Isolate | Species | AMR rows |
|---|---|---:|
| EC-01 | Escherichia coli | 3 |
| EC-02 | Escherichia coli | 4 |
| EC-03 | Escherichia coli | 19 |
| EC-04 | Escherichia coli | 3 |
| EC-05 | Escherichia coli | 4 |
| EC-06 | Escherichia coli | 3 |
| EC-07 | Escherichia coli | 4 |
| EC-08 | Escherichia coli | 20 |
| EC-09 | Escherichia coli | 10 |
| EC-10 | Escherichia coli | 4 |
| PM-01 | Proteus mirabilis | 2 |
| PM-02 | Proteus mirabilis | 39 |
| PM-03 | Proteus mirabilis | 37 |
| PM-04 | Proteus mirabilis | 31 |
| PM-05 | Proteus mirabilis | 37 |
| PM-06 | Proteus mirabilis | 13 |
| PM-07 | Proteus mirabilis | 24 |
| PM-08 | Proteus mirabilis | 30 |
| PM-09 | Proteus mirabilis | 28 |
| PM-10 | Proteus mirabilis | 30 |
| KP-01 | Klebsiella pneumoniae | 12 |
| KP-02 | Klebsiella pneumoniae | 5 |
| KP-03 | Klebsiella pneumoniae | 5 |
| KP-04 | Klebsiella pneumoniae | 75 |
| KP-05 | Klebsiella pneumoniae | 41 |
| KP-06 | Klebsiella pneumoniae | 39 |
| KP-07 | Klebsiella pneumoniae | 40 |
| KP-08 | Klebsiella pneumoniae | 39 |
| KP-09 | Klebsiella pneumoniae | 5 |
| KP-10 | Klebsiella pneumoniae | 25 |
| EF-01 | Enterococcus spp. | 22 |
| EF-02 | Enterococcus spp. | 3 |
| EF-03 | Enterococcus spp. | 27 |
| EF-04 | Enterococcus spp. | 20 |
| EF-05 | Enterococcus spp. | 20 |
| EF-06 | Enterococcus spp. | 21 |
| EF-07 | Enterococcus spp. | 27 |
| EF-08 | Enterococcus spp. | 21 |
| EF-09 | Enterococcus spp. | 22 |
| EF-10 | Enterococcus spp. | 21 |
| PA-01 | Pseudomonas aeruginosa | 8 |
| PA-02 | Pseudomonas aeruginosa | 9 |
| PA-03 | Pseudomonas aeruginosa | 9 |
| PA-04 | Pseudomonas aeruginosa | 9 |
| PA-05 | Pseudomonas aeruginosa | 10 |
| PA-06 | Pseudomonas aeruginosa | 23 |
| PA-07 | Pseudomonas aeruginosa | 11 |
| PA-08 | Pseudomonas aeruginosa | 13 |
| PA-09 | Pseudomonas aeruginosa | 18 |
| PA-10 | Pseudomonas aeruginosa | 21 |

Total AMR rows: 966

## Outputs

- `amrfinder_out/amrfinder_combined.tsv` — combined AMR-only table.
- `amrfinder_out/raw/ncbi_amr.json` — full source rows from MicroBIGG-E.
- `amrfinder_out/raw/ncbi_isolates.json` — target/version metadata.
- `amrfinder_out/status.json` — provenance and counts.
- `amr-prism-study.json` — app dataset with gene calls and blank lab results.
