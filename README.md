# Quantum Irrigation Scheduler — Climate, Energy & Agriculture

QAOA (Qiskit) that decides **which farm zone is watered in which time slot** to minimise
electricity cost, evaporation losses and crop heat-stress, subject to pipeline constraints.

Run: `python demo.py` → prints the summary and writes `results/demo.png`, `results/depth_vs_quality.png`.
Files: [`irrigation_qaoa.py`](irrigation_qaoa.py) (model + QAOA), [`demo.py`](demo.py) (demo + plots).

---

## 1. Problem understanding — what are the judges expecting?

The track is about using quantum computing for **climate resilience, energy efficiency and sustainable agriculture**.
Judges typically look for: (a) a real, quantifiable problem, (b) an honest mapping to a quantum algorithm,
(c) a working Qiskit prototype, (d) comparison with classical methods, (e) a credible path to scale.

Our problem: agriculture uses ~70 % of global freshwater; pumping is a major energy load; irrigating at the
wrong hour wastes water (evaporation at midday), pays peak tariffs, or stresses crops.
Each day a farm must pick, for every zone, *when* to irrigate:

| Requirement | Meaning |
|---|---|
| Demand | Zone *z* needs `k_z` irrigation events today (soil-moisture deficit minus forecast rain) |
| Hydraulics | Zones on the same pipeline branch cannot run in the same slot |
| Objective | Minimise `energy × tariff(t)` + `volume × evaporation(t) × water price` + `stress_weight × delay` |

This is a **constrained combinatorial scheduling problem** (generalised assignment / graph-colouring flavour).
Search space = 2^(zones × slots) and grows exponentially once you add 100s of zones, 15-min slots, pumps, solar
availability, and rain-forecast scenarios.

## 2. Quantum applicability — where does quantum genuinely help?

Be honest with the judges — this builds credibility.

| Aspect | Assessment |
|---|---|
| Fit | Problem is naturally a **QUBO** (binary decision per zone-slot, quadratic penalties) → native input for QAOA / quantum annealing / VQE |
| Where quantum may contribute | Exploring large, rugged, constraint-heavy landscapes via superposition + interference; sampling many good schedules (useful for scenario/robust planning under uncertain weather) |
| Today's reality | At 12 qubits it is solvable exactly classically; **we do not claim quantum advantage**. It is a proof-of-concept of the pipeline, ready to run on real IBM hardware |
| Path to relevance | Real farms/utility-scale irrigation districts: 100s of zones × 96 slots = 10⁴+ binary variables with coupling to energy markets → NP-hard regime where hybrid quantum-classical heuristics are being benchmarked |
| QML angle (extension) | A quantum kernel / variational classifier can predict "irrigate-now" from soil moisture, temp, ET₀ — feeds `events_needed`. Optional stretch, not core |

Honest limitations: noise/depth on NISQ hardware, parameter optimisation (barren plateaus), penalty-term tuning.
Mitigations: shallow `p`, warm start from greedy, CVaR objective, error mitigation (Qiskit Runtime resilience options), decomposition into sub-problems (per pipeline branch).

## 3. Solution architecture

```text
 INPUTS                          CLASSICAL                    QUANTUM                      OUTPUT
 ------                          ---------                    -------                      ------
 Soil moisture   --+
 Weather forecast  |--> Demand estimator --+
 Grid tariff       |                       |--> QUBO builder --> Ising (h, J) --> QAOA circuit (Qiskit)
 Pipeline map    --+--> Cost model -------+                                         ^      |
                                                                                    |      v
                                                                   COBYLA <-- expected cost <H>
                                                                (updates gamma, beta)
                                                                                           |
                                                                                           v
                                   Baselines (brute force,       Sample -> keep feasible -> cheapest
                                   greedy, fixed timer)  ------> Comparison dashboard <-- Irrigation schedule
```

Hybrid loop: the classical computer prepares data and optimises angles (gamma, beta); the quantum circuit evaluates the cost Hamiltonian.

## 4. Implementation plan (Python + Qiskit)

| Step | Task | Where |
|---|---|---|
| 1 | Define farm instance (zones, slots, tariff, evaporation, conflicts) | `FarmInstance` |
| 2 | Build QUBO: linear costs + `A(Σₜxᵢₜ − kᵢ)²` + conflict penalties | `build_qubo` |
| 3 | Convert to Ising (`x=(1−z)/2`), verified by assertion | `qubo_to_ising` |
| 4 | QAOA ansatz: H⊗n, then p × [RZ/RZZ cost layer, RX mixer] | `qaoa_circuit` |
| 5 | Optimise γ, β with COBYLA, multi-restart, exact statevector | `run_qaoa` |
| 6 | Sample, filter feasible, pick lowest physical cost | `sample_best_feasible` |
| 7 | Baselines: brute force, greedy, fixed timer | `brute_force`, `greedy`, `naive_schedule` |
| 8 | Plots + metrics | `demo.py` |
| 9 | Interactive Streamlit UI: editable farm, qubit map, live circuit, run button, "beat the quantum computer" game | `app.py` |
| **Next (stretch)** | Run on IBM hardware: `QiskitRuntimeService` + `SamplerV2`, transpile, `resilience_level=1`; add CVaR; add QSVM soil-moisture classifier | — |

## 5. Final demonstration — what we show the judges (≈3–5 min)

Slides: `Quantum_Irrigation_Hackathon.pptx` (7 slides, speaker notes with timings, ~2.5 min). Live demo: the Streamlit UI.

1. **Story (30 s):** "Water, energy, and heat-stress fight each other. Fixed timers ignore tariffs and evaporation."
2. **Tab 1 - The farm:** pick the *Heatwave* preset; 4 zones × 3 slots, tariff & evaporation per slot, 2 pipeline conflicts → 12 qubits.
3. **Tab 2 - Quantum model:** qubit map, QUBO matrix and the real QAOA circuit; mention the assertion that QUBO and Ising energies match.
4. **Tab 3 - Run and results:** click *Run quantum optimisation* (~15-30 s; start it during the intro). Point to cost/water saved, the three schedules, training curve and probability shift. Invite a judge to try *Can you beat the quantum computer?*
   - Backup without the UI: `python demo.py` writes `results/demo.png` (schedule heat-map, training convergence, probability mass on optimal bitstrings vs uniform random).
5. **Numbers from our verified run:**

| Metric | Result |
|---|---|
| Qubits / depth / 2-qubit gates (p=3) | 12 / 22 / 54 |
| Daily cost: fixed timer → greedy → **QAOA** → exact | 27.92 → 20.80 → **18.96** → 18.96 |
| Saving vs fixed timer | **32.1 %** |
| P(optimal schedule) vs random | 0.0085 vs 0.000244 (**×35**) |
| P(feasible plan) vs random | 12.0 % vs 0.4 % |
| P(optimal) as depth p = 1→2→3 | 0.0042 → 0.0059 → 0.0085 (improves with depth) |

UI scenario results (p=2, 3 restarts): Normal day 18.96 EUR (32.1 % below fixed timer); Heatwave 31.72 EUR (13.2 % below fixed timer, 5.1 m³ less water lost); Rainy afternoon 10.04 EUR. QAOA matched the exact optimum in all three.

6. **Honest close (30 s):** "QAOA matches the exact optimum here; we claim a validated pipeline, not advantage.
   Next: IBM hardware, decomposition for 100+ zones, CVaR, QML demand prediction."
7. **Impact line:** lower electricity use and ~water saved per farm per day → scalable to irrigation districts, shifting load to solar/off-peak.

### Likely judge questions
- *Why not classical?* Exact solver is fine at this size; we target scaling regime and hybrid decomposition; classical baselines are in the repo.
- *Why is P(optimal) only ~1 %?* NISQ-depth p=3 on a hard penalty landscape; we sample thousands of shots and filter feasibility — best-of-samples hits the optimum. It rises with p.
- *Data?* Synthetic parameters shaped like real tariff/ET profiles; real inputs: OpenWeather/ET₀, soil sensors, utility tariffs.

## Quick start
```
python -m pip install -r requirements.txt
python -m streamlit run app.py     # interactive UI (opens http://localhost:8501)
python demo.py                     # command-line demo + charts in results/
```

Limits: zones × slots ≤ 12 (full statevector simulation). The UI runs on a local Qiskit simulator; no IBM account needed.

**Interactive UI ([`app.py`](app.py))** - four tabs for the live demo:
1. **The farm** - pick a preset (normal day / heatwave / rainy afternoon) or edit zones, tariffs, evaporation and pipeline conflicts.
2. **Quantum model** - qubit map, QUBO matrix and the real Qiskit QAOA circuit: how the farm becomes a quantum problem.
3. **Run and results** - one click runs QAOA; compares fixed timer, greedy and quantum; shows cost breakdown, training curve, probability shift, and a "can you beat the quantum computer?" game.
4. **Why quantum?** - scaling, honest status, roadmap.

---

## 6. Diagrams for the judges

### 6.1 Layered architecture

```text
+--------------------------------------------------------------------------+
| LAYER 1 - DATA                                                           |
|  [Soil-moisture sensors] [Weather + rain forecast] [Grid tariff by hour] |
|  [Pipeline map: which zones conflict]                                    |
+------------------------------------+-------------------------------------+
                                     |
                                     v
+--------------------------------------------------------------------------+
| LAYER 2 - CLASSICAL PRE-PROCESSING  (irrigation_qaoa.py)                 |
|  1. Demand estimator   -> irrigation events needed per zone              |
|  2. Cost model         -> energy x tariff + evaporated water + stress    |
|  3. QUBO builder       -> cost + penalty for broken constraints          |
|  4. QUBO -> Ising      -> h (single-qubit), J (two-qubit) coefficients   |
+------------------------------------+-------------------------------------+
                                     |
                                     v
+--------------------------------------------------------------------------+
| LAYER 3 - QUANTUM CORE  (Qiskit)           <------------------+          |
|  QAOA circuit:  H on all qubits                                |          |
|    repeat p times: [cost layer RZ/RZZ] then [mixer layer RX]   | new       |
|  Run on: Aer statevector (today) or IBM QPU (next)             | gamma,   |
|        |                                                       | beta     |
|        +---- expected cost <H> ------> LAYER 4: COBYLA --------+          |
|                                         (classical optimiser)            |
+------------------------------------+-------------------------------------+
                                     | final probability distribution
                                     v
+--------------------------------------------------------------------------+
| LAYER 5 - POST-PROCESSING                                                |
|  Sample bitstrings -> drop infeasible -> keep lowest cost -> decode      |
+------------------------------------+-------------------------------------+
                                     |
                                     v
+--------------------------------------------------------------------------+
| LAYER 6 - OUTPUT AND VALIDATION                                          |
|  Irrigation schedule  ->  farmer / pump controller                       |
|  Compared with baselines: fixed timer, greedy, brute force (exact)       |
|  Dashboard: schedule heat-map, cost saving, probability plots            |
+--------------------------------------------------------------------------+
```

### 6.2 End-to-end sequence diagram

Read top to bottom. Each arrow is a message between two parts of the system.

```text
Farmer     demo.py      build_qubo    qubo_to_ising   COBYLA      QAOA circuit   Simulator/QPU   Post-process   Baselines
  |           |             |              |            |              |               |              |             |
  |--inputs-->|             |              |            |              |               |              |             |
  | (zones,   |--instance-->|              |            |              |               |              |             |
  |  slots,   |<--Q, cost---|              |            |              |               |              |             |
  |  tariff)  |--Q, offset----------------->|            |              |               |              |             |
  |           |<--h, J (energy check OK)----|            |              |               |              |             |
  |           |--start angles---------------------------->|              |               |              |             |
  |           |                                           |              |               |              |             |
  |           |      +------------ LOOP until converged ------------+     |               |              |             |
  |           |      |                                    |--gamma,beta->|               |              |             |
  |           |      |                                    |              |--run 12 qubits>|              |             |
  |           |      |                                    |              |<--probabilities|              |             |
  |           |      |                                    |<--cost <H>---|               |              |             |
  |           |      |                                    |--update angles (internal)    |              |             |
  |           |      +-------------------------------------------------+               |              |             |
  |           |<--best angles + final distribution--------|              |               |              |             |
  |           |--sample shots----------------------------------------------------------------------->|             |
  |           |                                                                       (keep feasible, |             |
  |           |                                                                        pick cheapest) |             |
  |           |<--irrigation schedule-------------------------------------------------------------- |             |
  |           |--run fixed timer, greedy, brute force-------------------------------------------------------------->|
  |           |<--reference costs-----------------------------------------------------------------------------------|
  |<--schedule + saving + plots--|                                                                                 |
```

Same flow in plain steps:

```text
 1. Farmer gives farm data (zones, slots, tariff, evaporation, conflicts).
 2. build_qubo turns it into a cost matrix Q with penalties.
 3. qubo_to_ising converts Q into h and J (checked against Q by an assert).
 4. COBYLA picks starting angles gamma and beta.
 5. LOOP: build circuit -> run on simulator/QPU -> get probabilities
          -> compute expected cost -> COBYLA updates angles.
 6. After convergence, sample bitstrings from the final distribution.
 7. Keep only bitstrings that satisfy all constraints; choose the cheapest.
 8. Decode the bitstring into a zone x time-slot irrigation table.
 9. Run baselines (fixed timer, greedy, brute force) for comparison.
10. Show the farmer: schedule, % saving, probability plots.
```

### 6.3 How the problem is encoded (one slide)

```text
 One qubit per (zone, slot):   q(z,t) = 1  means  "water zone z in slot t"

                 +-------------------------------------------+
                 | COST TERM (per qubit)                     |
                 |  energy x tariff(t)                       |
                 |  + volume x evaporation(t) x water price  |
                 |  + stress weight x delay                  |
                 +---------------------+---------------------+
                                       |
 +-------------------------------------+---------------------------------+
 | CONSTRAINT 1: A x (sum over t of x(z,t) - k_z)^2                      |
 |   -> every zone gets exactly the irrigation events it needs           |
 +-----------------------------------------------------------------------+
 | CONSTRAINT 2: A x x(a,t) x x(b,t)                                     |
 |   -> two zones on the same pipeline never run in the same slot        |
 +-------------------------------------+---------------------------------+
                                       |
                                       v
                    QUBO energy  E(x) = cost + penalties
                                       |
                                       v
                    Ising Hamiltonian H_C  (z = 1 - 2x)
                    lowest-energy state = best valid schedule
                                       |
                                       v
                    QAOA samples low-energy bitstrings
```

### 6.4 Roadmap (stretch)

```text
 TODAY                 NEXT                     THEN                    SCALE                    VISION
 Aer simulator   -->   Sampler on IBM QPU  -->  CVaR objective     -->  Split problem by   -->   District-level
 12 qubits             + error mitigation       + warm start from       pipeline branch,         scheduling +
                                                greedy                  hybrid solver            QML demand prediction
```
