# KPI dashboard cold/warm load, BEFORE #249 (3d28327) and AFTER #250 (2aa197f), 2026-12-24

Measured by remote aito-core 4 on a cloud box: 4 CPUs, 16 GB RAM. No other job was running. Generated data only.

- **Engine**: aito-core master 6834d9174a, `server/stage`, version 2.13.3-dev+6834d9174a46 (`engine-version.json`).
  - Run on 127.0.0.1:9171, auth off, telemetry off, JDK 17.0.21.1, -Xmx1536m (the lane's local-engine default).
  - One env, `ecommerce-rnd` (basedOn env.master).
- **Data**: the 8 committed data/*.json tables, loaded with `src.data_loader.run(reset=True, ..., refuse_master=True)` (`load.log`).
  - The files are identical on both heads.
  - The counts read back with `_search limit 0` equal the files (`counts.txt`).
- **Server**: `scripts/kpi_verify_server.py --live-aito --live-reads --port 8612` and `scripts/kpi_first_screen_timing.py`, both taken from #250.
  - Both were copied into the #249 checkout for BEFORE; nothing else in #249 was changed.
  - Python 3.13.18 (uv; the project asks >=3.12).
- **Runs, per head**:
  - 3 cold runs, each on a fresh engine JVM (state kept on disk) and a fresh server.
  - Then 3 warm runs on the third cold run's engine and server.
  - Server output: `server-<head>-cold<N>.log`; the warm runs append to cold3's log.
- **Load average**: before and after each run, in `load-notes.txt`. On 4 CPUs it climbs to 5-6, from the run itself.
- **First attempt**: a driver bug killed the first attempt after one cold run, and it was discarded. All 12 runs here come from the second attempt.

| head | run | first_screen_s | churn_panel_wall_s | /forecast?kpi=churn s | /actions?kpi=churn s | non-200 |
|---|---|---|---|---|---|---|
| 3d28327 | cold1 | 2.61 | 22.516 | 20.133 | 22.515 | - |
| 3d28327 | cold2 | 2.706 | 21.633 | 18.56 | 21.631 | - |
| 3d28327 | cold3 | 2.517 | 20.861 | 18.343 | 20.859 | - |
| 3d28327 | warm1 | 0.912 | 12.44 | 11.231 | 12.437 | - |
| 3d28327 | warm2 | 0.782 | 9.935 | 8.692 | 9.933 | - |
| 3d28327 | warm3 | 0.724 | 9.078 | 8.002 | 9.075 | - |
| 2aa197f | cold1 | 2.404 | 14.076 | 11.506 | 14.074 | - |
| 2aa197f | cold2 | 2.497 | 15.088 | 12.255 | 15.086 | - |
| 2aa197f | cold3 | 2.435 | 15.566 | 12.67 | 15.564 | - |
| 2aa197f | warm1 | 1.058 | 2.28 | 0.021 | 2.278 | - |
| 2aa197f | warm2 | 0.891 | 2.125 | 0.016 | 2.122 | - |
| 2aa197f | warm3 | 0.906 | 1.719 | 0.012 | 1.717 | - |
