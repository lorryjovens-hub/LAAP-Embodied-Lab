from dataclasses import asdict
from laap_embodied.runtime import Body, Capability, SimBody, Kernel, Ledger, Action, digest

def main():
    ledger = Ledger()
    kernel = Kernel(ledger)
    for name in ("desk-lamp-sim", "companion-display-sim"):
        body = Body(name, "sim-1", Capability("level", "1", 0, 100, "percent"))
        kernel.register(SimBody(body))
        lease = kernel.acquire(name, "laap-agent", 30)
        action = Action(name + "-1", lease.owner, name, digest(asdict(body)),
                        lease.epoch, 40, lease.expires_at)
        kernel.propose(action)
        kernel.approve(action, "demo-operator")
        print(name, kernel.execute(action))
        kernel.release(lease)
    ledger.verify()
    ledger.close()

if __name__ == "__main__":
    main()
