# Hardware Inventory and Capability Assessment

> **Update 3 November 2026:** the live inventory for T-001, with a fresh reading and findings H-1 to H-5, is [`docs/HARDWARE_INVENTORY.md`](../docs/HARDWARE_INVENTORY.md). This file keeps the 2 November reading and the assessment.

Only Darshan's row was read from a real machine (this session, 2 November 2026). Others must be collected in task T-001. Do not assign GPU work to an unmeasured machine.

| Attribute | Jason | Mithun | Darshan | Nahyan |
|---|---|---|---|---|
| Machine | MacBook Air, model unknown | Unknown | HP Victus 15-fa1xxx | Gaming laptop, model unknown |
| CPU | Unknown | Unknown | Intel Core i5-13420H, 8 cores, 12 threads | Unknown |
| RAM | Unknown | Unknown | 15.6 GB | Unknown |
| GPU | Apple integrated | Unknown | NVIDIA RTX 4050 Laptop + Intel UHD | Unknown |
| VRAM | Unified memory | Unknown | 6 GB (6141 MiB) | Unknown |
| Storage free | Unknown | Unknown | C: 55 GB, D: 131 GB | Unknown |
| OS | macOS | Unknown | Windows 11 Home | Unknown |
| Acceleration | Metal | Unknown | NVIDIA CUDA stack, driver 592.82 | Unknown |
| Models space | Unknown | Unknown | Use D:, about 100 GB | Unknown |
| Docker | Unknown | Unknown | 29.5.3 | Unknown |
| Ollama | Unknown | Unknown | Installed, with gemma2:2b and llama3:8b | Unknown |
| Network | Unknown | Unknown | Not measured | Unknown |

**Collect per person:**

```bash
# Windows: run in PowerShell
Get-CimInstance Win32_Processor | Select Name,NumberOfCores; Get-CimInstance Win32_VideoController | Select Name; nvidia-smi
```

```bash
# macOS
system_profiler SPHardwareDataType SPDisplaysDataType
```

## Assessment

| Workload | Darshan's machine | Note |
|---|---|---|
| App development, Docker | Good | 16 GB is tight with Docker and a browser plus LLM |
| Docling and OCR | Expected fine | CPU and GPU both possible, to be measured |
| 4 to 9B models | Expected to fit with quantisation | Measured in E-03 |
| 26B+ models | Unlikely | Needs 12 to 16 GB GPU |
| Run hub and worker at once | Possible for demos only | Memory pressure |

**Likely team roles (subject to T-001):** Darshan and Nahyan run workers and benchmarks; Jason uses the mock worker; the hub for team testing should be whichever machine stays on most.

**Partner hardware:** the stakeholder suggests one laptop costing Rs 1 to 1.5 lakh (R2 57:44). A benchmark on our 6 GB machine is a useful lower bound for that budget, and one 12 to 16 GB run is advisable before committing.
