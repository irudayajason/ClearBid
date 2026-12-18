# Hardware Inventory (T-001)

| Field | Value |
|---|---|
| Task | T-001, owner Mithun, all members contribute |
| Status | **Incomplete: 1 of 4 machines measured** |
| Date | 3 November 2026 |
| Supersedes | Nothing. `registers/HARDWARE_INVENTORY.md` keeps the 2 November reading and the capability assessment |

**Rule:** every value below was printed by the machine itself. A value nobody measured is "Not provided". Values remembered or guessed by a person are not entered here. GPU work (E-03, worker runs) is assigned only to measured machines.

## 1. Inventory

| Attribute | Jason | Mithun | Darshan | Nahyan |
|---|---|---|---|---|
| Measured on | Not provided | Not provided | 3 Nov 2026, OS commands in this session | Not provided |
| Machine | Not provided (said to be a MacBook Air) | Not provided | HP Victus 15-fa1xxx | Not provided (said to be a gaming laptop) |
| CPU | Not provided | Not provided | Intel Core i5-13420H, 8 cores, 12 threads | Not provided |
| RAM (reported by OS) | Not provided | Not provided | 15.6 GB | Not provided |
| GPU | Not provided | Not provided | NVIDIA GeForce RTX 4050 Laptop; Intel UHD | Not provided |
| VRAM | Not provided | Not provided | 6141 MiB (nvidia-smi) | Not provided |
| GPU driver, CUDA | Not provided | Not provided | 592.82; driver supports CUDA up to 13.1 | Not provided |
| Disk | Not provided | Not provided | Samsung SSD 477 GB; C: 51.1 GB free, D: 130.7 GB free | Not provided |
| OS | Not provided | Not provided | Windows 11 Home Single Language, build 26300 | Not provided |
| Docker | Not provided | Not provided | Client 29.5.3. **Engine was not running**, so the server version and GPU access were not checked | Not provided |
| WSL | Not provided | Not provided | WSL 2, default distribution `docker-desktop` | Not provided |
| GPU inside Docker | Not provided | Not provided | **Not tested** | Not provided |
| Ollama | Not provided | Not provided | 0.40.13; models `gemma2:2b`, `llama3:8b-instruct-q4_0` | Not provided |
| Python | Not provided | Not provided | 3.14.0 (see finding H-2) | Not provided |
| Node.js | Not provided | Not provided | 24.19.0 | Not provided |

## 2. Findings

| ID | Finding | Effect | Action |
|---|---|---|---|
| H-1 | Only one GPU machine is measured, with 6 GB VRAM | E-03 can only give the lower bound for the Rs 1 to 1.5 lakh laptop (R2 57:44) | Measure Nahyan's machine; arrange one 12 to 16 GB run before buying |
| H-2 | Darshan's default Python is 3.14.0; Document 04 pins 3.13.x because `outlines` needs a version below 3.14 | Worker setup on this machine would break | **Resolved 3 Nov 2026:** Python 3.13.0 is also installed (`py -0p`); P1 and P2 virtual environments use it |
| H-3 | Docker engine was stopped, so GPU access from containers is unverified | The worker may need to run outside Docker on Windows | Docker Desktop started 3 Nov 2026 (engine 29.5.3, 7.6 GB to the VM). GPU-in-Docker still **not tested**; P1 benchmarks ran natively |
| H-6 | NVML (GPU monitoring) intermittently returns "Unknown Error" on this laptop | Some GPU memory samples are missing in benchmark runs | Sampler skips and counts failed samples (`nvml_errors` in results) |
| H-7 | Another PostgreSQL already uses port 5432 on this machine | Compose port clash | Project database uses 55432 (`TIP_DB_PORT`) |
| H-4 | Installed Ollama models are not on the shortlist, and Llama models are rejected on licence grounds | They must not be used for benchmarks or demos | Pull shortlisted models during E-03 |
| H-5 | 15.6 GB RAM is tight for hub, worker, browser and a model at once | Solo profile demos only on this machine | Keep the hub on another machine for team testing |

## 3. How each member reports

Run the script for your OS from the repository root and paste the output into a pull request that edits only your column.

```bash
powershell -ExecutionPolicy Bypass -File tools/collect_hardware.ps1
```

```bash
bash tools/collect_hardware.sh
```

GPU-in-Docker check, only once Docker is running:

```bash
docker run --rm --gpus all nvidia/cuda:12.6.3-base-ubuntu24.04 nvidia-smi
```

## 4. Allocation rule until all four are measured

| Work | Machine |
|---|---|
| E-01 parser and OCR benchmarks | Darshan's machine (measured) |
| E-03 model benchmark | Darshan's machine; Nahyan's once measured |
| Team 1 development | Any machine with Docker; mock worker needs no GPU |
| Shared hub for team testing | Decision O-06, open |
