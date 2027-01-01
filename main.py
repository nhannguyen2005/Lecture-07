"""Lecture 07 — Client-Centric Session Proxy Simulator (MR & RYW Guarantees)."""

from __future__ import annotations

from session_proxy import SessionProxy
from store import format_vec


def main() -> None:
    print("=" * 88)
    print("INT1405 Lecture 07 — Client-Centric Session Proxy Simulator (S1, S2, S3)")
    print("=" * 88)

    proxy = SessionProxy()

    # Scenario 1: Read-Your-Writes (RYW) across replica switch S1 -> stale S2
    print("\n[SCENARIO 1] Read-Your-Writes (RYW): Client-A writes on S1, then switches to stale S2")
    proxy.write("Client-A", "balance", 500, target="S1")
    proxy.read("Client-A", "balance", target="S2")

    # Scenario 2: Monotonic Reads (MR) across replica switch S2 -> stale S3
    print("\n[SCENARIO 2] Monotonic Reads (MR): Another write lands on S2; Client-A reads S2 then stale S3")
    proxy.write("Client-B", "profile", "v2-updated", target="S2")
    proxy.read("Client-A", "profile", target="S2")
    # Load balancer now routes Client-A to S3 which has vector [0, 0, 0]
    proxy.read("Client-A", "profile", target="S3")

    # Scenario 3: Fresh independent session reads from S3 without unnecessary stalls
    print("\n[SCENARIO 3] Independent Session: Client-C reads already-recovered S3 (no stall)")
    proxy.read("Client-C", "balance", target="S3")

    print("\n[TRACE LOG]")
    for line in proxy.trace:
        print(" ", line)

    print("\n[FINAL REPLICA CONVERGENCE]")
    for rid, store in proxy.stores.items():
        print(f"  {rid}: V={format_vec(store.vector)} | data={store.data}")


if __name__ == "__main__":
    main()

