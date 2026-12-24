# KPI churn panel re-measure with the startup warm-up, b6695da, 2026-12-24

Measured by remote aito-core 4 on a cloud box: 4 CPUs, 16 GB RAM. No other job was running. Generated data only.

- **Engine**: the same build as coldload/ (scratch/kpi-coldload-2026-12-24): aito-core master 6834d9174a stage, version 2.13.3-dev+6834d9174a46. Not rebuilt.
  - Run on 127.0.0.1:9171, auth off, JDK 17.0.21.1, -Xmx1536m, env `ecommerce-rnd`.
- **Data**: the engine state of the earlier run had been deleted, so the 8 tables were reloaded with the same data_loader command.
  - The counts read back equal the files (`counts.txt`).
- **Server**: `scripts/kpi_verify_server.py --live-aito --live-reads --warm --port 8612` at b6695da, and the unchanged `scripts/kpi_first_screen_timing.py`. Python 3.13.18.
- **Runs**:
  - A: 3 warmed-cold runs. Each has a fresh engine JVM and a fresh server, and the timing starts once the `warm:` line is printed.
  - B: 1 during-warm-up run. A fresh engine and server, with the timing started as soon as :8612 listened.
  - C: 3 warm runs on B's server.
- **Warm lines**: `warm-lines.tsv` has, per fresh server, the time until it listened, the time from server start until the `warm:` line, and the line itself.
- **Load averages and timings**: before and after each run, in `load-notes.txt`.

| run | first_screen_s | churn_panel_wall_s | /forecast?kpi=churn s | /actions?kpi=churn s | non-200 |
|---|---|---|---|---|---|
| warmed-cold1 | 1.51 | 3.07 | 0.006 | 3.068 | - |
| warmed-cold2 | 1.546 | 2.804 | 0.013 | 2.803 | - |
| warmed-cold3 | 1.617 | 3.178 | 0.011 | 3.175 | - |
| during-warmup | 12.432 | 4.161 | 1.333 | 4.152 | - |
| warm1 | 0.924 | 2.19 | 0.006 | 2.189 | - |
| warm2 | 0.874 | 1.936 | 0.008 | 1.934 | - |
| warm3 | 0.897 | 1.966 | 0.013 | 1.964 | - |
