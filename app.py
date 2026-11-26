"""
Quantum Irrigation Scheduler - interactive demo UI.
Run:  python -m streamlit run app.py
"""
import json
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from irrigation_qaoa import (FarmInstance, brute_force, build_qubo, greedy, index_to_bits,
                             is_feasible, naive_schedule, physical_cost, qaoa_circuit,
                             qubo_energies, qubo_to_ising, run_qaoa, sample_best_feasible)

st.set_page_config(page_title="Quantum Irrigation Scheduler", layout="wide")

TEAL, PURPLE, AMBER, NAVY, GREY = "#0F9D8A", "#6B4FD8", "#E08A00", "#0B1F3A", "#8A94A3"
MAX_QUBITS = 12

st.markdown(
    f"""<style>
    .block-container {{padding-top: 1.6rem;}}
    .hero {{background:{NAVY};color:white;padding:22px 28px;border-radius:10px;margin-bottom:14px;border-left:8px solid {TEAL};}}
    .hero h1 {{margin:0;font-size:2rem;color:white;}}
    .hero p {{margin:6px 0 0 0;color:#D0D9E6;font-size:1.02rem;}}
    .card {{background:#F3F6FA;border-left:6px solid {TEAL};padding:12px 16px;border-radius:6px;margin-bottom:8px;color:#1F2328;}}
    .card.amber {{border-left-color:{AMBER};}} .card.purple {{border-left-color:{PURPLE};}}
    .card b {{color:{NAVY};}}
    </style>""",
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------- presets
def _zones(events, stress):
    return pd.DataFrame({"Zone": ["Tomato", "Maize", "Wheat", "Orchard"], "Events needed": events,
                         "Pump energy (kWh)": [4.0, 6.0, 5.0, 3.0], "Water per event (m3)": [20.0, 30.0, 25.0, 15.0],
                         "Heat-stress weight": stress})


def _slots(tariff, loss):
    return pd.DataFrame({"Slot": ["05:00", "13:00", "20:00"], "Tariff (EUR/kWh)": tariff, "Water lost (fraction)": loss})


CONF = ["Tomato - Maize", "Wheat - Orchard"]
PRESETS = {
    "Normal day": dict(zones=_zones([1, 1, 2, 1], [3.0, 1.0, 0.5, 1.5]), slots=_slots([0.10, 0.32, 0.20], [0.05, 0.35, 0.10]), conflicts=CONF),
    "Heatwave (midday evaporation is brutal)": dict(zones=_zones([2, 1, 1, 1], [4.0, 2.0, 1.0, 2.5]), slots=_slots([0.10, 0.38, 0.22], [0.06, 0.55, 0.15]), conflicts=CONF),
    "Rainy afternoon (less irrigation needed)": dict(zones=_zones([1, 0, 1, 1], [1.5, 0.5, 0.5, 1.0]), slots=_slots([0.10, 0.30, 0.18], [0.05, 0.60, 0.40]), conflicts=CONF),
}


def build_instance(zdf, sdf, conflict_labels):
    names = list(zdf["Zone"])
    pairs = []
    for lab in conflict_labels:
        a, b = lab.split(" - ")
        if a in names and b in names and a != b:
            pairs.append((names.index(a), names.index(b)))
    return FarmInstance(
        zones=names, slots=list(sdf["Slot"]),
        events_needed=[int(v) for v in zdf["Events needed"]],
        energy_kwh=[float(v) for v in zdf["Pump energy (kWh)"]],
        volume_m3=[float(v) for v in zdf["Water per event (m3)"]],
        stress_weight=[float(v) for v in zdf["Heat-stress weight"]],
        price=[float(v) for v in sdf["Tariff (EUR/kWh)"]],
        water_loss=[float(v) for v in sdf["Water lost (fraction)"]],
        conflicts=pairs)


def breakdown(inst, x):
    s = np.asarray(x).reshape(inst.n_zones, inst.n_slots)
    e = w = stress = lost = 0.0
    for z in range(inst.n_zones):
        for t in range(inst.n_slots):
            if s[z, t]:
                e += inst.energy_kwh[z] * inst.price[t]
                w += inst.volume_m3[z] * inst.water_loss[t] * inst.water_price
                stress += inst.stress_weight[z] * t
                lost += inst.volume_m3[z] * inst.water_loss[t]
    return dict(energy=e, water=w, stress=stress, lost_m3=lost, total=e + w + stress)


def schedule_fig(inst, x, title, cmap="Blues"):
    s = np.asarray(x).reshape(inst.n_zones, inst.n_slots)
    fig, ax = plt.subplots(figsize=(4.2, 0.55 * inst.n_zones + 1.1))
    ax.imshow(s, cmap=cmap, vmin=0, vmax=1.6, aspect="auto")
    ax.set_xticks(range(inst.n_slots)); ax.set_xticklabels(inst.slots)
    ax.set_yticks(range(inst.n_zones)); ax.set_yticklabels(inst.zones)
    for z in range(inst.n_zones):
        for t in range(inst.n_slots):
            if s[z, t]:
                ax.text(t, z, "water", ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    ax.set_title(title, fontsize=11)
    for sp in ax.spines.values():
        sp.set_visible(False)
    fig.tight_layout()
    return fig


def clean(ax):
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)


# --------------------------------------------------------------------------- header
st.markdown(
    """<div class="hero"><h1>Quantum Irrigation Scheduler</h1>
    <p>Which field should be watered, and when? A QAOA quantum circuit (Qiskit) balances electricity price,
    water lost to evaporation and crop heat-stress, while respecting pipeline limits.</p></div>""",
    unsafe_allow_html=True)

with st.sidebar:
    st.header("1. Choose a scenario")
    preset_name = st.selectbox("Preset", list(PRESETS), help="Loads sensible farm data. You can edit everything.")
    preset = PRESETS[preset_name]
    st.header("2. Quantum settings")
    p_layers = st.slider("QAOA depth p", 1, 3, 2, help="More layers: better quality, slower run.")
    restarts = st.slider("Optimiser restarts", 1, 4, 3, help="Random starting points for the classical optimiser.")
    st.caption("Runs on a local Qiskit statevector simulator. No IBM account needed.")

tab1, tab2, tab3, tab4 = st.tabs(["1 - The farm", "2 - Quantum model", "3 - Run and results", "4 - Why quantum?"])

# ============================ TAB 1 : farm ====================================
valid = True
with tab1:
    st.subheader("Describe your farm (edit the tables)")
    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown("**Zones** - what each field needs today")
        zdf = st.data_editor(preset["zones"], num_rows="dynamic", width="stretch", key=f"z_{preset_name}",
                             column_config={"Events needed": st.column_config.NumberColumn(min_value=0, max_value=4, step=1)})
    with c2:
        st.markdown("**Time slots** - price and weather")
        sdf = st.data_editor(preset["slots"], num_rows="dynamic", width="stretch", key=f"s_{preset_name}",
                             column_config={"Water lost (fraction)": st.column_config.NumberColumn(min_value=0.0, max_value=1.0, step=0.05)})
    zdf = zdf.dropna().reset_index(drop=True)
    sdf = sdf.dropna().reset_index(drop=True)

    names = [str(n) for n in zdf["Zone"]]
    all_pairs = [f"{a} - {b}" for i, a in enumerate(names) for b in names[i + 1:]]
    default_conf = [c for c in preset["conflicts"] if c in all_pairs]
    conflicts = st.multiselect("Zones sharing a pipeline branch (cannot run in the same slot)", all_pairs,
                               default=default_conf, key=f"c_{preset_name}_{'_'.join(names)}")

    n_z, n_s = len(zdf), len(sdf)
    n_q = n_z * n_s
    if n_z < 2 or n_s < 2:
        st.error("Need at least 2 zones and 2 slots."); valid = False
    elif len(set(names)) != n_z or sdf["Slot"].nunique() != n_s:
        st.error("Zone names and slot labels must be unique."); valid = False
    elif n_q > MAX_QUBITS:
        st.error(f"{n_z} zones x {n_s} slots = {n_q} qubits. This simulator demo supports up to {MAX_QUBITS}. "
                 "Remove a zone or slot."); valid = False
    elif (zdf["Events needed"] > n_s).any():
        st.error("A zone needs more events than there are slots."); valid = False

    if valid:
        inst = build_instance(zdf, sdf, conflicts)
        m1, m2, m3 = st.columns(3)
        m1.metric("Decisions (qubits)", n_q)
        m2.metric("Possible schedules", f"{2 ** n_q:,}")
        m3.metric("Required irrigation events", int(zdf["Events needed"].sum()))

        fig, ax = plt.subplots(figsize=(7, 2.8))
        xs = np.arange(n_s)
        ax.bar(xs - 0.2, inst.price, 0.4, color=AMBER, label="Tariff (EUR/kWh)")
        ax.bar(xs + 0.2, inst.water_loss, 0.4, color=TEAL, label="Water lost (fraction)")
        ax.set_xticks(xs); ax.set_xticklabels(inst.slots); ax.legend(frameon=False, fontsize=9)
        ax.set_title("Why timing matters: price and evaporation both change through the day", fontsize=10)
        clean(ax); fig.tight_layout(); st.pyplot(fig)
        st.markdown(
            '<div class="card amber"><b>Goal:</b> give every zone exactly the events it needs, never run two zones '
            'of the same pipeline together, and minimise <b>energy cost + evaporated water + crop stress</b>.</div>',
            unsafe_allow_html=True)

if not valid:
    st.stop()

Q, offset, cost_table, penalty = build_qubo(inst)
energies, _ = qubo_energies(Q, offset)
k_opt, e_opt, _ = brute_force(Q, offset)
x_opt = index_to_bits(k_opt, n_q)
x_naive, x_greedy = naive_schedule(inst), greedy(inst, cost_table)
has_feasible = is_feasible(inst, x_opt)

# ============================ TAB 2 : quantum model ===========================
with tab2:
    st.subheader("How the farm becomes a quantum problem")
    a, b = st.columns(2)
    with a:
        st.markdown(
            f'<div class="card"><b>Step 1 - one qubit per decision.</b><br>Qubit q(zone, slot) = 1 means '
            f'"water this zone in this slot". Here: {n_z} zones x {n_s} slots = <b>{n_q} qubits</b>.</div>'
            f'<div class="card amber"><b>Step 2 - cost.</b><br>energy x tariff + water x evaporation x price + stress x delay '
            f'(added on each qubit).</div>'
            f'<div class="card purple"><b>Step 3 - rules become penalties.</b><br>'
            f'(a) each zone gets exactly the events it needs; (b) zones on one pipeline never share a slot. '
            f'Breaking a rule adds a big penalty A = {penalty:.1f}.</div>'
            f'<div class="card"><b>Step 4 - QUBO to Ising to circuit.</b><br>The lowest-energy bitstring is the best valid '
            f'schedule. QAOA prepares a quantum state that favours low-energy bitstrings.</div>',
            unsafe_allow_html=True)
        st.markdown("**Qubit map**")
        st.dataframe(pd.DataFrame({
            "Qubit": [f"q{i}" for i in range(n_q)],
            "Meaning": [f"{inst.zones[z]} @ {inst.slots[t]}" for z in range(n_z) for t in range(n_s)],
            "Solo cost (EUR)": [round(cost_table[z, t], 2) for z in range(n_z) for t in range(n_s)]}),
            width="stretch", hide_index=True, height=250)
    with b:
        fig, ax = plt.subplots(figsize=(5.2, 4.6))
        vmax = np.abs(Q).max()
        im = ax.imshow(Q, cmap="RdBu_r", vmin=-vmax, vmax=vmax)
        ax.set_title("QUBO matrix Q: diagonal = cost of each decision,\noff-diagonal = rules linking decisions", fontsize=10)
        ax.set_xlabel("qubit"); ax.set_ylabel("qubit")
        fig.colorbar(im, ax=ax, shrink=0.8); fig.tight_layout(); st.pyplot(fig)

    st.markdown("**The quantum circuit (QAOA, one layer shown)**")
    h, J, const = qubo_to_ising(Q, offset)
    demo_qc = qaoa_circuit(h, J, [0.4], [0.3])
    try:
        st.pyplot(demo_qc.draw("mpl", fold=-1, scale=0.55))
    except Exception:
        st.code(str(demo_qc.draw("text", fold=140)))
    st.caption("H = put every decision in superposition. RZ/RZZ = encode costs and rules. RX = mix, so good schedules can "
               "reinforce each other. A classical optimiser tunes the angles; the full run repeats this p times.")

# ============================ TAB 3 : run =====================================
with tab3:
    st.subheader("Run the quantum optimiser")
    if not has_feasible:
        st.warning("No schedule satisfies all rules (demand versus pipeline conflicts). Relax a conflict or reduce events.")
    key = json.dumps([zdf.values.tolist(), sdf.values.tolist(), sorted(conflicts), p_layers, restarts], default=str)
    if st.session_state.get("key") != key:
        st.session_state.pop("res", None)
    if st.button("Run quantum optimisation", type="primary", disabled=not has_feasible):
        with st.spinner(f"Running QAOA on {n_q} qubits (p={p_layers}, {restarts} restarts)..."):
            t0 = time.time()
            res = run_qaoa(Q, offset, p=p_layers, restarts=restarts)
            st.session_state.update(key=key, res=res, elapsed=time.time() - t0)

    res = st.session_state.get("res")
    if res is None:
        st.info("Press the button. Typical run time: 5-30 seconds depending on depth and restarts.")
    else:
        x_q, c_q, _ = sample_best_feasible(inst, res.probs, cost_table)
        if x_q is None:
            st.error("QAOA found no valid schedule in 2,048 samples. Increase depth or restarts, or rerun.")
        else:
            feas = np.array([is_feasible(inst, index_to_bits(k, n_q)) for k in range(2 ** n_q)])
            bd = {nm: breakdown(inst, x) for nm, x in (("Fixed timer", x_naive), ("Greedy", x_greedy),
                                                        ("Quantum (QAOA)", x_q), ("Exact optimum", x_opt))}
            c_naive, c_best = bd["Fixed timer"]["total"], bd["Exact optimum"]["total"]
            st.success(f"Finished in {st.session_state['elapsed']:.1f}s on {n_q} qubits "
                       f"({res.circuit.num_nonlocal_gates()} two-qubit gates, depth {res.circuit.depth()}).")
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Daily cost - quantum", f"{c_q:.2f} EUR",
                      f"{-100 * (c_naive - c_q) / c_naive:.1f}% vs fixed timer", delta_color="inverse")
            k2.metric("Water lost to evaporation", f"{bd['Quantum (QAOA)']['lost_m3']:.1f} m3",
                      f"{bd['Quantum (QAOA)']['lost_m3'] - bd['Fixed timer']['lost_m3']:+.1f} m3 vs timer", delta_color="inverse")
            k3.metric("Valid plans in quantum state", f"{100 * res.probs[feas].sum():.1f}%", f"random: {100 * feas.mean():.1f}%")
            k4.metric("Matches exact optimum?", "Yes" if abs(c_q - c_best) < 1e-6 else "Close",
                      f"P(optimal) x{res.probs[k_opt] * 2 ** n_q:.0f} vs random")

            st.markdown("### Schedules compared")
            for col, (nm, x, cm) in zip(st.columns(3), [("Fixed timer", x_naive, "Greys"), ("Greedy heuristic", x_greedy, "Oranges"),
                                                        ("Quantum (QAOA)", x_q, "Purples")]):
                col.pyplot(schedule_fig(inst, x, f"{nm}: {physical_cost(inst, cost_table, x):.2f} EUR", cm))

            st.markdown("### Where the saving comes from")
            bdf = pd.DataFrame(bd).T[["energy", "water", "stress", "total"]]
            bdf.columns = ["Electricity (EUR)", "Evaporated water (EUR)", "Crop stress (EUR)", "Total (EUR)"]
            st.dataframe(bdf.round(2), width="stretch")

            st.markdown("### What the quantum computer actually did")
            g1, g2 = st.columns(2)
            with g1:
                fig, ax = plt.subplots(figsize=(5.5, 3.4))
                ax.plot(res.history, color=PURPLE, lw=1)
                ax.axhline(e_opt, color="green", ls="--", label="exact optimum")
                ax.set_ylim(0, min(max(res.history), energies.mean()) * 1.05)
                ax.set_xlabel("optimiser step"); ax.set_ylabel("average energy of quantum state")
                ax.set_title("Training: the circuit learns to favour cheap, valid plans", fontsize=10)
                ax.legend(frameon=False); clean(ax); fig.tight_layout(); st.pyplot(fig)
            with g2:
                fig, ax = plt.subplots(figsize=(5.5, 3.4))
                bins = np.linspace(energies.min(), np.percentile(energies, 99), 40)
                ax.hist(energies, bins=bins, weights=np.full(len(energies), 1 / len(energies)), alpha=0.55, color=GREY, label="random guessing")
                ax.hist(energies, bins=bins, weights=res.probs, alpha=0.75, color=PURPLE, label="QAOA state")
                ax.axvline(e_opt, color="green", ls="--", label="optimum")
                ax.set_yscale("log"); ax.set_xlabel("schedule energy (lower = better)"); ax.set_ylabel("probability")
                ax.set_title("Probability shifts toward low-energy schedules", fontsize=10)
                ax.legend(frameon=False, fontsize=8); clean(ax); fig.tight_layout(); st.pyplot(fig)

            rows = []
            for r, k in enumerate(np.argsort(res.probs)[::-1][:8], 1):
                xb = index_to_bits(int(k), n_q)
                ok = is_feasible(inst, xb)
                rows.append({"Rank": r, "Probability": f"{res.probs[k]:.4f}", "Valid": "yes" if ok else "no",
                             "Cost (EUR)": f"{physical_cost(inst, cost_table, xb):.2f}" if ok else "-",
                             "Optimal": "yes" if k == k_opt else ""})
            st.markdown("**Most likely measurement outcomes**")
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

            st.markdown("### Your turn: can you beat the quantum computer?")
            st.caption("Tick cells to build your own schedule. We check the rules and compare the cost.")
            grid = pd.DataFrame(np.asarray(x_naive).reshape(n_z, n_s).astype(bool), index=inst.zones, columns=inst.slots)
            edited = st.data_editor(grid, key=f"manual_{abs(hash(key))}", width="stretch")
            xm = edited.values.astype(int).flatten()
            if is_feasible(inst, xm):
                cm = physical_cost(inst, cost_table, xm)
                msg = f"Your plan costs {cm:.2f} EUR. Quantum plan: {c_q:.2f} EUR. Best possible: {c_best:.2f} EUR."
                if cm <= c_best + 1e-9:
                    st.balloons(); st.success("You found the optimum! " + msg)
                elif cm <= c_q + 1e-9:
                    st.success("You matched the quantum plan. " + msg)
                else:
                    st.info("Quantum plan is cheaper. " + msg)
            else:
                st.error("Your plan breaks a rule: wrong number of events for a zone, or two zones on one pipeline in the same slot.")

# ============================ TAB 4 : why quantum =============================
with tab4:
    st.subheader("What does quantum computing contribute here?")
    a, b = st.columns(2)
    with a:
        st.markdown(
            '<div class="card"><b>The fit.</b> Irrigation timing is a yes/no choice per zone and slot with rules linking the '
            'choices. That is a QUBO, the native input of QAOA and quantum annealers.</div>'
            '<div class="card purple"><b>The scaling problem.</b> Options double with every extra decision: '
            '100 zones x 24 slots is 2<sup>2400</sup> schedules. Real farms add pumps, solar output and rain scenarios.</div>'
            '<div class="card amber"><b>The quantum idea.</b> A circuit holds all schedules in superposition and uses '
            'interference to raise the probability of cheap, valid ones. Sampling gives many good plans, handy for '
            'uncertain weather.</div>', unsafe_allow_html=True)
        sizes = np.array([4, 8, 12, 16, 24, 48, 96])
        fig, ax = plt.subplots(figsize=(5.2, 3))
        ax.semilogy(sizes, 2.0 ** sizes, "o-", color=PURPLE)
        ax.set_xlabel("decisions (zones x slots)"); ax.set_ylabel("possible schedules")
        ax.axvline(n_q, color=TEAL, ls="--", label=f"this demo: {n_q}")
        ax.legend(frameon=False); ax.set_title("Search space explodes", fontsize=10)
        clean(ax); fig.tight_layout(); st.pyplot(fig)
    with b:
        st.markdown(
            '<div class="card amber"><b>Honest status.</b> At 12 qubits a classical computer finds the exact answer instantly. '
            'We do not claim quantum advantage today. This demo validates the full hybrid pipeline: model, circuit, '
            'optimiser, validation against three classical baselines.</div>'
            '<div class="card"><b>What is next.</b> Run on IBM quantum hardware with error mitigation, add CVaR and warm starts, '
            'split large farms by pipeline branch, and add a quantum ML model that predicts irrigation demand from soil data.</div>'
            '<div class="card purple"><b>Impact.</b> Cheaper pumping, less water lost to evaporation, healthier crops, and '
            'load shifted to cheap or solar hours.</div>', unsafe_allow_html=True)
        st.markdown("**Quantum versus classical, at a glance**")
        st.dataframe(pd.DataFrame({
            "Method": ["Fixed timer", "Greedy heuristic", "Brute force", "QAOA (this demo)"],
            "Finds best plan?": ["No", "Sometimes", "Always", "Yes at this size"],
            "Scales to 1000s of decisions?": ["Yes", "Yes", "No", "Hybrid with decomposition"]}),
            width="stretch", hide_index=True)
