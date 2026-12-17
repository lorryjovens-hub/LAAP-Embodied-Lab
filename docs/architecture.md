# NER V0.2 architecture
Nexus/Agent Harness proposes intent; Action IR binds identity, body manifest digest, fencing epoch, target and deadline. An independent runtime validates a scoped lease and human approval before recording dispatch. A simulator checks revision, fence, deadline and envelope again. An observation verifies the effect; unknown outcomes quarantine the body until explicit reconciliation. The append-only SQLite journal is the local execution authority. On restart, outstanding approvals and leases are invalidated and dispatched-but-unsettled actions become unknown.
## Ownership
- LAAP-AGI: cognition and planning; model text is never authority.
- LAAP-Hardware-SDK: firmware, hardware transport, Relay/LHP and device registration.
- Embodied Lab: research execution contracts, experiments, simulation and conformance tests.
- Future physical controller: sole authority for local interlocks and observed physical state.
## Boundaries
V0.2 is single-thread/single-coordinator research code; do not open the same database concurrently. No remote authentication, real hardware, emergency stop certification, distributed lease consensus, external hash anchoring or migration from V0.1. A monotonic timestamp is local to its process/boot; a wire protocol must define clock offset and authenticated expiry separately. Simulated reconciliation is an operator attestation, not proof of physical safety.
