"""Client-Centric Session Proxy enforcing Monotonic Reads & Read-Your-Writes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from store import (
    REPLICA_IDS,
    ReplicatedStore,
    WriteOp,
    format_vec,
    merge_vectors,
    vector_ge,
    zero_vector,
)


@dataclass
class SessionState:
    session_id: str
    v_read: dict[str, int] = field(default_factory=zero_vector)
    v_write: dict[str, int] = field(default_factory=zero_vector)


class SessionProxy:
    """Sits between client apps and replicated stores (S1, S2, S3)."""

    def __init__(self, stores: dict[str, ReplicatedStore] | None = None) -> None:
        self.stores = stores or {rid: ReplicatedStore(rid) for rid in REPLICA_IDS}
        self.sessions: dict[str, SessionState] = {}
        self.trace: list[str] = []

    def _session(self, session_id: str) -> SessionState:
        if session_id not in self.sessions:
            self.sessions[session_id] = SessionState(session_id)
        return self.sessions[session_id]

    def write(self, session_id: str, key: str, value: Any, target: str) -> dict[str, Any]:
        sess = self._session(session_id)
        store = self.stores[target]
        op = store.apply_local_write(key, value)
        sess.v_write = merge_vectors(sess.v_write, op.vector)

        msg = (
            f"[WRITE] {session_id} -> {target}: {key}={value!r} ({op.op_id}) | "
            f"{target}.V={format_vec(store.vector)} | V_write={format_vec(sess.v_write)}"
        )
        self.trace.append(msg)
        return {"op": op, "v_write": dict(sess.v_write), "v_read": dict(sess.v_read)}

    def read(self, session_id: str, key: str, target: str) -> dict[str, Any]:
        sess = self._session(session_id)
        store = self.stores[target]

        # Required dependency vector combines BOTH Monotonic Reads (V_read) and Read-Your-Writes (V_write)
        required = merge_vectors(sess.v_read, sess.v_write)
        stalled = False
        fetched_ops: list[WriteOp] = []
        violated: list[str] = []

        if not vector_ge(store.vector, sess.v_write):
            violated.append("Read-Your-Writes")
        if not vector_ge(store.vector, sess.v_read):
            violated.append("Monotonic-Reads")

        if not vector_ge(store.vector, required):
            stalled = True
            self.trace.append(
                f"[STALL] {session_id} routed to STALE {target} {format_vec(store.vector)} "
                f"< required {format_vec(required)} (enforcing {', '.join(violated)})"
            )
            fetched_ops = self._recover_stale_replica(store, required)
            assert vector_ge(store.vector, required), "Replica failed to converge after recovery"

        value = store.read_local(key)
        sess.v_read = merge_vectors(sess.v_read, store.vector)

        self.trace.append(
            f"[READ ] {session_id} <- {target}: {key}={value!r} | stalled={stalled} | "
            f"fetched={[op.op_id for op in fetched_ops]} | V_read={format_vec(sess.v_read)}"
        )
        return {
            "key": key,
            "value": value,
            "replica": target,
            "stalled": stalled,
            "enforced": violated,
            "fetched_ops": [op.op_id for op in fetched_ops],
            "v_read": dict(sess.v_read),
            "v_write": dict(sess.v_write),
        }

    def _recover_stale_replica(
        self, stale: ReplicatedStore, required: dict[str, int]
    ) -> list[WriteOp]:
        """Pulls missing write-set deltas from up-to-date peer replicas until `stale.vector >= required`."""
        collected: list[WriteOp] = []
        for peer_id, peer in self.stores.items():
            if peer_id == stale.replica_id:
                continue
            missing = peer.get_missing_writes(stale.vector)
            # Only pull deltas needed to satisfy the lagging slots
            relevant = [op for op in missing if op.seq <= required[op.origin] or op.seq > stale.vector[op.origin]]
            if relevant:
                applied = stale.apply_remote_writes(relevant)
                if applied:
                    collected.extend(applied)
                    self.trace.append(
                        f"  [RECOVER] {stale.replica_id} pulled {[op.op_id for op in applied]} "
                        f"from {peer_id} -> {stale.replica_id}.V={format_vec(stale.vector)}"
                    )
        return collected

