"""3-Replica KV Store (S1, S2, S3) with version vectors & delta write-set logs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

REPLICA_IDS = ("S1", "S2", "S3")


def zero_vector() -> dict[str, int]:
    return {rid: 0 for rid in REPLICA_IDS}


def merge_vectors(a: dict[str, int], b: dict[str, int]) -> dict[str, int]:
    return {rid: max(a[rid], b[rid]) for rid in REPLICA_IDS}


def vector_ge(a: dict[str, int], b: dict[str, int]) -> bool:
    """True iff replica vector `a` dominates required vector `b` on every slot."""
    return all(a[rid] >= b[rid] for rid in REPLICA_IDS)


def format_vec(v: dict[str, int]) -> str:
    return "[" + ", ".join(f"{rid}:{v[rid]}" for rid in REPLICA_IDS) + "]"


@dataclass(frozen=True)
class WriteOp:
    op_id: str
    origin: str
    seq: int
    key: str
    value: Any
    vector: dict[str, int]


class ReplicatedStore:
    """Single store replica with version vector and append-only write-set log."""

    def __init__(self, replica_id: str) -> None:
        if replica_id not in REPLICA_IDS:
            raise ValueError(f"Unknown replica {replica_id}")
        self.replica_id = replica_id
        self.vector: dict[str, int] = zero_vector()
        self.data: dict[str, Any] = {}
        self.write_log: list[WriteOp] = []
        self._applied_ids: set[str] = set()

    def apply_local_write(self, key: str, value: Any) -> WriteOp:
        self.vector[self.replica_id] += 1
        seq = self.vector[self.replica_id]
        op = WriteOp(
            op_id=f"{self.replica_id}#{seq}",
            origin=self.replica_id,
            seq=seq,
            key=key,
            value=value,
            vector=dict(self.vector),
        )
        self.data[key] = value
        self.write_log.append(op)
        self._applied_ids.add(op.op_id)
        return op

    def get_missing_writes(self, known_vector: dict[str, int]) -> list[WriteOp]:
        """Returns all WriteOps this replica has that exceed `known_vector`."""
        return [op for op in self.write_log if op.seq > known_vector[op.origin]]

    def apply_remote_writes(self, ops: list[WriteOp]) -> list[WriteOp]:
        applied: list[WriteOp] = []
        # Apply in origin sequence order to preserve causal consistency per origin
        for op in sorted(ops, key=lambda o: (o.seq, o.origin)):
            if op.op_id in self._applied_ids:
                continue
            self.data[op.key] = op.value
            self.vector = merge_vectors(self.vector, op.vector)
            self.write_log.append(op)
            self._applied_ids.add(op.op_id)
            applied.append(op)
        return applied

    def read_local(self, key: str) -> Any:
        return self.data.get(key)

