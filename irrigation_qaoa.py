"""
Quantum irrigation scheduling (Climate, Energy & Agriculture track).

Problem : decide WHICH farm zone is irrigated in WHICH time slot so that
          - every zone receives the number of irrigation events it needs,
          - zones sharing a pipeline branch never run in the same slot,
          - electricity cost (time-of-use tariff), water lost to evaporation and
            crop stress from waiting are minimised.
Method  : encode as a QUBO -> Ising Hamiltonian -> solve with QAOA (Qiskit).
Baseline: brute force (exact, only possible at this toy size) and a greedy heuristic.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
from scipy.optimize import minimize


# --------------------------------------------------------------------------- #
# 1. Problem definition (synthetic but realistic farm data)
# --------------------------------------------------------------------------- #
@dataclass
class FarmInstance:
    zones: list = field(default_factory=lambda: ["Tomato", "Maize", "Wheat", "Orchard"])
    slots: list = field(default_factory=lambda: ["05:00", "13:00", "20:00"])
    # irrigation events needed per zone today (from soil-moisture deficit minus forecast rain)
    events_needed: list = field(default_factory=lambda: [1, 1, 2, 1])
    # pump energy per event per zone (kWh, depends on pumping head / area)
    energy_kwh: list = field(default_factory=lambda: [4.0, 6.0, 5.0, 3.0])
    # water volume per event (m3)
    volume_m3: list = field(default_factory=lambda: [20.0, 30.0, 25.0, 15.0])
    # crop heat-stress sensitivity: how bad it is to wait (higher = irrigate early)
    stress_weight: list = field(default_factory=lambda: [3.0, 1.0, 0.5, 1.5])
    # time-of-use grid tariff per slot (EUR/kWh)  -> solar/off-peak vs peak
    price: list = field(default_factory=lambda: [0.10, 0.32, 0.20])
    # fraction of water lost to evaporation / wind drift / forecast rain wash-out per slot
    water_loss: list = field(default_factory=lambda: [0.05, 0.35, 0.10])
    water_price: float = 0.8          # EUR per m3
    # pairs of zones on the same pipeline branch (cannot run simultaneously)
    conflicts: list = field(default_factory=lambda: [(0, 1), (2, 3)])

    @property
    def n_zones(self):
        return len(self.zones)

    @property
    def n_slots(self):
        return len(self.slots)

    @property
    def n_qubits(self):
        return self.n_zones * self.n_slots

    def var(self, z, t):
        """Qubit index of 'zone z is irrigated in slot t'."""
        return z * self.n_slots + t


# --------------------------------------------------------------------------- #
# 2. QUBO construction
# --------------------------------------------------------------------------- #
def build_qubo(inst: FarmInstance, penalty: float | None = None):
    """Return symmetric-free upper-triangular Q (n x n) and constant offset.

    E(x) = x^T Q x + offset, x in {0,1}^n   (diagonal Q_ii acts as linear term)
    """
    n = inst.n_qubits
    Q = np.zeros((n, n))
    offset = 0.0

    # --- physical cost of each (zone, slot) event --------------------------
    cost = np.zeros((inst.n_zones, inst.n_slots))
    for z in range(inst.n_zones):
        for t in range(inst.n_slots):
            energy_cost = inst.energy_kwh[z] * inst.price[t]
            water_cost = inst.volume_m3[z] * inst.water_loss[t] * inst.water_price
            stress_cost = inst.stress_weight[z] * t        # waiting hurts sensitive crops
            cost[z, t] = energy_cost + water_cost + stress_cost
    if penalty is None:
        penalty = 2.0 * cost.max()          # strong enough to dominate any saving

    for z in range(inst.n_zones):
        for t in range(inst.n_slots):
            Q[inst.var(z, t), inst.var(z, t)] += cost[z, t]

    # --- constraint 1: sum_t x_zt == k_z  ->  A (sum_t x_zt - k_z)^2 --------
    for z in range(inst.n_zones):
        k = inst.events_needed[z]
        offset += penalty * k * k
        for t in range(inst.n_slots):
            i = inst.var(z, t)
            Q[i, i] += penalty * (1 - 2 * k)       # x^2 = x
            for t2 in range(t + 1, inst.n_slots):
                Q[i, inst.var(z, t2)] += 2 * penalty

    # --- constraint 2: conflicting zones never share a slot ----------------
    for (a, b) in inst.conflicts:
        for t in range(inst.n_slots):
            Q[inst.var(a, t), inst.var(b, t)] += penalty

    return Q, offset, cost, penalty


def qubo_energies(Q, offset):
    """Energy of all 2^n bitstrings. Index bit i == qubit i (Qiskit little-endian)."""
    n = Q.shape[0]
    idx = np.arange(2 ** n)
    bits = ((idx[:, None] >> np.arange(n)) & 1).astype(float)      # (2^n, n)
    return np.einsum("ki,ij,kj->k", bits, Q, bits) + offset, bits


def qubo_to_ising(Q, offset):
    """x = (1 - z)/2.  Returns h (n,), J dict{(i,j):val}, constant."""
    n = Q.shape[0]
    h = np.zeros(n)
    J = {}
    const = offset
    for i in range(n):
        h[i] -= Q[i, i] / 2
        const += Q[i, i] / 2
        for j in range(i + 1, n):
            q = Q[i, j]
            if q == 0:
                continue
            J[(i, j)] = q / 4
            h[i] -= q / 4
            h[j] -= q / 4
            const += q / 4
    return h, J, const


# --------------------------------------------------------------------------- #
# 3. QAOA circuit + optimisation
# --------------------------------------------------------------------------- #
def qaoa_circuit(h, J, gammas, betas):
    n = len(h)
    qc = QuantumCircuit(n)
    qc.h(range(n))
    for gamma, beta in zip(gammas, betas):
        for i in range(n):
            if h[i] != 0:
                qc.rz(2 * gamma * h[i], i)
        for (i, j), v in J.items():
            qc.rzz(2 * gamma * v, i, j)
        qc.rx(2 * beta, range(n))
    return qc


@dataclass
class QAOAResult:
    gammas: np.ndarray
    betas: np.ndarray
    expectation: float
    probs: np.ndarray
    history: list
    circuit: QuantumCircuit


def run_qaoa(Q, offset, p=2, restarts=4, maxiter=250, seed=7) -> QAOAResult:
    energies, _ = qubo_energies(Q, offset)
    scale = energies.std()                         # keep angles O(1)
    h, J, _ = qubo_to_ising(Q / scale, 0.0)
    e_scaled = energies / scale
    rng = np.random.default_rng(seed)
    history: list = []

    def expectation(params):
        qc = qaoa_circuit(h, J, params[:p], params[p:])
        probs = Statevector.from_instruction(qc).probabilities()
        return float(probs @ e_scaled), probs

    def objective(params):
        val, _ = expectation(params)
        history.append(val * scale)
        return val

    best = None
    for _ in range(restarts):
        x0 = np.concatenate([rng.uniform(0.0, 0.6, p), rng.uniform(0.0, np.pi / 2, p)])
        res = minimize(objective, x0, method="COBYLA", options={"maxiter": maxiter, "rhobeg": 0.3})
        if best is None or res.fun < best.fun:
            best = res

    val, probs = expectation(best.x)
    qc = qaoa_circuit(h, J, best.x[:p], best.x[p:])
    return QAOAResult(best.x[:p], best.x[p:], val * scale, probs, history, qc)


# --------------------------------------------------------------------------- #
# 4. Classical baselines + decoding
# --------------------------------------------------------------------------- #
def brute_force(Q, offset):
    e, bits = qubo_energies(Q, offset)
    k = int(np.argmin(e))
    return k, e[k], e


def is_feasible(inst: FarmInstance, x):
    s = np.asarray(x).reshape(inst.n_zones, inst.n_slots)
    if any(s[z].sum() != inst.events_needed[z] for z in range(inst.n_zones)):
        return False
    return all(not (s[a, t] and s[b, t]) for a, b in inst.conflicts for t in range(inst.n_slots))


def physical_cost(inst, cost, x):
    return float((np.asarray(x).reshape(inst.n_zones, inst.n_slots) * cost).sum())


def greedy(inst: FarmInstance, cost):
    """Zone-by-zone: most stress-sensitive first, take cheapest free slots."""
    s = np.zeros((inst.n_zones, inst.n_slots), dtype=int)
    for z in np.argsort(inst.stress_weight)[::-1]:
        for t in np.argsort(cost[z]):
            if s[z].sum() >= inst.events_needed[z]:
                break
            clash = any(s[b if a == z else a, t] for a, b in inst.conflicts if z in (a, b))
            if not clash:
                s[z, t] = 1
    return s.flatten()


def naive_schedule(inst: FarmInstance):
    """What many farms do today: irrigate every needed event at the first free slot (fixed timer)."""
    s = np.zeros((inst.n_zones, inst.n_slots), dtype=int)
    for z in range(inst.n_zones):
        for t in range(inst.n_slots):
            if s[z].sum() >= inst.events_needed[z]:
                break
            clash = any(s[b if a == z else a, t] for a, b in inst.conflicts if z in (a, b))
            if not clash:
                s[z, t] = 1
    return s.flatten()


def index_to_bits(k, n):
    return np.array([(k >> i) & 1 for i in range(n)])


def sample_best_feasible(inst, probs, cost, shots=2048, seed=1):
    rng = np.random.default_rng(seed)
    draws = rng.choice(len(probs), size=shots, p=probs / probs.sum())
    best, best_c = None, np.inf
    for k in np.unique(draws):
        x = index_to_bits(int(k), inst.n_qubits)
        if is_feasible(inst, x):
            c = physical_cost(inst, cost, x)
            if c < best_c:
                best, best_c = x, c
    return best, best_c, draws


def format_schedule(inst, x):
    s = np.asarray(x).reshape(inst.n_zones, inst.n_slots)
    head = f"{'Zone':<9}" + "".join(f"{t:>8}" for t in inst.slots)
    rows = [head]
    for z, name in enumerate(inst.zones):
        rows.append(f"{name:<9}" + "".join(f"{'WATER' if v else '  -':>8}" for v in s[z]))
    return "\n".join(rows)
