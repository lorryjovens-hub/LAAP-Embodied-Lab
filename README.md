# LAAP Embodied Lab — V0.2
Native Embodied Runtime (NER): one logical brain, multiple bodies.
This independent research repository complements LAAP-Hardware-SDK; it does not replace LHP, Relay or firmware. V0.2 consolidates the V0.1 simulation ideas into a new typed runtime API (not a database migration).
## Run
Python 3.11+, standard library only.
```sh
python -m unittest discover -s tests -v
python -m examples.demo
```
Implemented: typed manifests, simulation-only driver boundary, scoped expiring control leases, fencing, revision checks, digest-bound approval, durable hash-chained event log, uncertain-effect quarantine, explicit reconciliation and restart recovery.
**Simulation only. No real GPIO, motor, vehicle or network transport is enabled.** One coordinator thread/process per database; no distributed consensus, authenticated operator service or safety certification. Never connect this runtime to physical actuators.
See [architecture](docs/architecture.md), [upstream references](docs/upstream.md), [integration roadmap](docs/integration.md).
