# Design Report — Client-Centric Session Proxy Simulator (Lecture 07)

## 1. Architecture Overview
- **Stores (`S1`, `S2`, `S3`)**: Three eventually consistent replicas with independent write logs and replica version vectors $V_{S_i} = [v_{S1}, v_{S2}, v_{S3}]$.
- **Session Proxy**: Intercepts all client reads/writes, maintaining per-session vectors:
  - $V_{\text{write}}$: highest version vector of writes issued by this client session.
  - $V_{\text{read}}$: highest version vector previously observed by this client session.

## 2. Guarantee Enforcement Invariants
Before serving `READ(key)` from target replica $S_k$, the proxy computes the required dependency vector:
$$V_{\text{req}} = \max(V_{\text{read}}, V_{\text{write}})$$

1. **Read-Your-Writes (RYW)**: Requires $V_{S_k} \ge V_{\text{write}}$ component-wise so a client never fails to observe its own prior writes after switching replicas.
2. **Monotonic Reads (MR)**: Requires $V_{S_k} \ge V_{\text{read}}$ component-wise so subsequent reads never regress to an older state when routed to a lagging replica.

## 3. Stale-Replica Stall & Write-Set Delta Recovery
When $V_{S_k} \not\ge V_{\text{req}}$:
1. The proxy **stalls** the client read and logs which session guarantee(s) would be violated.
2. It queries peer replicas for missing `WriteOp` deltas (`op.seq > S_k.vector[op.origin]`).
3. Deltas are applied in causal sequence order onto $S_k$, merging $V_{S_k} \leftarrow \max(V_{S_k}, op.\text{vector})$.
4. Once $V_{S_k} \ge V_{\text{req}}$ holds, the proxy updates $V_{\text{read}} \leftarrow \max(V_{\text{read}}, V_{S_k})$ and serves the fresh value.

## 4. Trade-offs
- **Pros**: Preserves high availability and low latency for eventually consistent stores while providing intuitive per-session consistency to mobile/load-balanced clients.
- **Cons**: Routing to a lagging replica incurs an on-demand stall latency proportional to the missing write-set delta; session state must travel with the client or live in a sticky proxy tier.

