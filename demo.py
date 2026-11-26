"""Run the full demo: python demo.py  (saves results/*.png and prints a judge-friendly summary)."""
import os
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from irrigation_qaoa import *

os.makedirs("results", exist_ok=True)
inst = FarmInstance()
Q, offset, cost, penalty = build_qubo(inst)
n = inst.n_qubits
print(f"Problem: {inst.n_zones} zones x {inst.n_slots} slots = {n} qubits, penalty A = {penalty:.2f}")

# ---- sanity check: Ising mapping reproduces QUBO energies ----------------------
energies, _ = qubo_energies(Q, offset)
h, J, const = qubo_to_ising(Q, offset)
k_test = 1234
z = 1 - 2 * index_to_bits(k_test, n)
ising_e = const + h @ z + sum(v * z[i] * z[j] for (i, j), v in J.items())
assert abs(ising_e - energies[k_test]) < 1e-9, "QUBO/Ising mismatch"

# ---- classical baselines --------------------------------------------------------
t0 = time.time()
k_opt, e_opt, _ = brute_force(Q, offset)
x_opt = index_to_bits(k_opt, n)
x_greedy = greedy(inst, cost)
x_naive = naive_schedule(inst)
c_opt, c_greedy, c_naive = (physical_cost(inst, cost, x) for x in (x_opt, x_greedy, x_naive))

# ---- QAOA -----------------------------------------------------------------------
res = run_qaoa(Q, offset, p=3, restarts=4)
x_q, c_q, draws = sample_best_feasible(inst, res.probs, cost)
feasible_mass = sum(res.probs[k] for k in range(2 ** n) if is_feasible(inst, index_to_bits(k, n)))
p_opt = res.probs[k_opt]
uniform_p = 1 / 2 ** n

print(f"\nQAOA (p=3) finished in {time.time()-t0:.1f}s, circuit depth {res.circuit.depth()}, "
      f"{res.circuit.num_nonlocal_gates()} two-qubit gates")
print(f"P(optimal schedule)   : {p_opt:.4f}   (random guess: {uniform_p:.6f}, x{p_opt/uniform_p:.0f} boost)")
print(f"P(any feasible plan)  : {feasible_mass:.3f}  (random guess: "
      f"{sum(is_feasible(inst, index_to_bits(k, n)) for k in range(2**n))/2**n:.3f})")
print(f"Approximation ratio   : {(energies.max()-res.expectation)/(energies.max()-e_opt):.3f}")

print("\n=== Daily operating cost (EUR: energy + evaporated water + crop-stress penalty) ===")
print(f"Fixed-timer (naive)   : {c_naive:6.2f}")
print(f"Greedy heuristic      : {c_greedy:6.2f}")
print(f"QAOA (best sampled)   : {c_q:6.2f}")
print(f"Exact optimum         : {c_opt:6.2f}")
print(f"Saving QAOA vs naive  : {100*(c_naive-c_q)/c_naive:.1f}%")
print("\nQAOA schedule:\n" + format_schedule(inst, x_q))

# ---- figures --------------------------------------------------------------------
fig, ax = plt.subplots(1, 3, figsize=(17, 4.5))

# (a) schedules heat-maps
names = [("Fixed timer", x_naive, c_naive), ("QAOA", x_q, c_q)]
im_ax = ax[0]
combo = np.hstack([np.asarray(x_naive).reshape(inst.n_zones, -1),
                   np.full((inst.n_zones, 1), np.nan),
                   np.asarray(x_q).reshape(inst.n_zones, -1)])
im_ax.imshow(combo, cmap="Blues", vmin=0, vmax=1.4)
im_ax.set_yticks(range(inst.n_zones)); im_ax.set_yticklabels(inst.zones)
im_ax.set_xticks(list(range(3)) + list(range(4, 7))); im_ax.set_xticklabels(inst.slots * 2, rotation=45)
im_ax.set_title(f"Left: fixed timer ({c_naive:.1f} EUR)  |  Right: QAOA ({c_q:.1f} EUR)")

# (b) convergence
ax[1].plot(res.history, color="#7c5cd8")
ax[1].axhline(e_opt, color="green", ls="--", label="exact optimum")
ax[1].set_xlabel("COBYLA evaluation"); ax[1].set_ylabel("<H> (QUBO energy)")
ax[1].set_title("QAOA training"); ax[1].legend()

# (c) probability of top outcomes
top = np.argsort(res.probs)[::-1][:10]
colors = ["green" if k == k_opt else ("#3b82d4" if is_feasible(inst, index_to_bits(k, n)) else "#cccccc") for k in top]
ax[2].bar(range(10), res.probs[top], color=colors)
ax[2].axhline(uniform_p, color="red", ls=":", label="uniform random")
ax[2].set_xlabel("top-10 bitstrings (green = optimum, blue = feasible, grey = infeasible)")
ax[2].set_ylabel("probability"); ax[2].set_title("Measurement distribution"); ax[2].legend()
plt.tight_layout(); plt.savefig("results/demo.png", dpi=130)

# ---- scaling note: p vs quality --------------------------------------------------
ps, ratios = [1, 2, 3], []
for p in ps:
    r = run_qaoa(Q, offset, p=p, restarts=3)
    ratios.append(r.probs[k_opt])
plt.figure(figsize=(5, 3.5)); plt.plot(ps, ratios, "o-", color="#3b82d4")
plt.xlabel("QAOA depth p"); plt.ylabel("P(optimal schedule)"); plt.xticks(ps); plt.tight_layout()
plt.savefig("results/depth_vs_quality.png", dpi=130)
print("\nP(optimal) vs depth:", dict(zip(ps, np.round(ratios, 4))))
print("Figures saved to results/")
