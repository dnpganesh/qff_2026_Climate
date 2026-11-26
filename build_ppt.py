"""Builds Quantum_Irrigation_Hackathon.pptx (7 slides, ~2.5-3 min).  python build_ppt.py"""
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

NAVY, TEAL, PURPLE = RGBColor(0x0B, 0x1F, 0x3A), RGBColor(0x0F, 0x9D, 0x8A), RGBColor(0x6B, 0x4F, 0xD8)
LIGHT, GREY, WHITE = RGBColor(0xF3, 0xF6, 0xFA), RGBColor(0x57, 0x60, 0x6A), RGBColor(0xFF, 0xFF, 0xFF)
INK, AMBER = RGBColor(0x1F, 0x23, 0x28), RGBColor(0xE0, 0x8A, 0x00)
FONT = "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def box(s, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid(); sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line; sh.line.width = Pt(1.25)
    sh.shadow.inherit = False
    return sh


def text(s, x, y, w, h, paras, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, shape=None):
    """paras: str or list of str | (str, dict(size,color,bold))."""
    tb = shape or s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.1); tf.margin_top = tf.margin_bottom = Inches(0.05)
    for i, p in enumerate([paras] if isinstance(paras, str) else paras):
        t, o = (p, {}) if isinstance(p, str) else p
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align; para.space_after = Pt(o.get("after", 4))
        r = para.add_run(); r.text = t
        r.font.name = FONT; r.font.size = Pt(o.get("size", size)); r.font.bold = o.get("bold", bold)
        r.font.color.rgb = o.get("color", color)
    return tb


def card(s, x, y, w, h, title, body, accent=TEAL, fill=LIGHT, tsize=16, bsize=13):
    box(s, x, y, w, h, fill)
    box(s, x, y, 0.08, h, accent)
    text(s, x + 0.15, y + 0.08, w - 0.25, h - 0.15,
         [(title, dict(size=tsize, bold=True, color=NAVY, after=3))] + [(b, dict(size=bsize, color=INK)) for b in body])


def header(s, title, kicker, n):
    box(s, 0, 0, 13.333, 1.1, NAVY)
    box(s, 0, 1.1, 13.333, 0.06, TEAL)
    text(s, 0.5, 0.12, 11.5, 0.35, kicker.upper(), size=12, color=RGBColor(0x7F, 0xE0, 0xD2), bold=True)
    text(s, 0.5, 0.4, 12.3, 0.65, title, size=28, color=WHITE, bold=True)
    text(s, 12.2, 7.05, 0.9, 0.35, str(n), size=11, color=GREY, align=PP_ALIGN.RIGHT)
    text(s, 0.5, 7.05, 8, 0.35, "Quantum Irrigation Scheduler  |  Climate, Energy & Agriculture", size=11, color=GREY)


def notes(s, t):
    s.notes_slide.notes_text_frame.text = t


# ---------------------------------------------------------------- 1 Title
s = prs.slides.add_slide(BLANK)
box(s, 0, 0, 13.333, 7.5, NAVY)
box(s, 0.7, 2.2, 0.1, 2.2, TEAL)
text(s, 0.95, 1.2, 11, 0.5, "QUANTUM IBM 2026 HACKATHON  |  CLIMATE, ENERGY & AGRICULTURE", size=14, color=RGBColor(0x7F, 0xE0, 0xD2), bold=True)
text(s, 0.95, 2.1, 11.5, 1.6, "Quantum Irrigation Scheduler", size=54, color=WHITE, bold=True)
text(s, 0.95, 3.4, 11.5, 1.2, "Using QAOA (Qiskit) to decide which farm zone is watered, and when,\nto save energy and water", size=24, color=RGBColor(0xD0, 0xD9, 0xE6))
text(s, 0.95, 5.6, 11, 0.5, "Python  |  Qiskit  |  12 qubits  |  github.com/dnpganesh/qff_2026_Climate", size=16, color=RGBColor(0x9A, 0xA8, 0xBC))
notes(s, "[0:00-0:10] Hi judges. We built a quantum irrigation scheduler: it uses QAOA in Qiskit to decide which farm zone is watered in which time slot, so we save energy and water.")

# ---------------------------------------------------------------- 2 Problem
s = prs.slides.add_slide(BLANK)
header(s, "Irrigation is a three-way trade-off", "1  The problem", 2)
text(s, 0.5, 1.4, 12.3, 0.8, "Agriculture uses ~70% of global freshwater, and pumping is a major energy load. Fixed timers ignore both tariffs and weather.", size=18, color=INK)
cw = 3.95
card(s, 0.5, 2.5, cw, 1.9, "Energy cost", ["Peak tariff at 13:00 is 3x the 05:00 rate.", "Pumps should run when power is cheap."], AMBER)
card(s, 0.5 + cw + 0.22, 2.5, cw, 1.9, "Water loss", ["35% evaporates if watered at 13:00 vs 5% at dawn.", "Wasted water is wasted money."], TEAL)
card(s, 0.5 + 2 * (cw + 0.22), 2.5, cw, 1.9, "Crop stress", ["Heat-sensitive crops (tomato) cannot wait.", "Delay has a real yield cost."], PURPLE)
box(s, 0.5, 4.75, 12.3, 1.9, NAVY)
text(s, 0.7, 4.85, 11.9, 1.7, [
    ("Our task: schedule 4 zones x 3 time slots", dict(size=20, bold=True, color=WHITE, after=6)),
    ("Every zone gets the irrigation events it needs, zones on the same pipeline never run together,", dict(size=16, color=RGBColor(0xD0, 0xD9, 0xE6), after=2)),
    ("and total cost of energy + evaporated water + crop stress is minimised.", dict(size=16, color=RGBColor(0xD0, 0xD9, 0xE6))),
])
notes(s, "[0:10-0:30] Water, energy and crop stress pull against each other. Midday has the highest tariff and the most evaporation, but sensitive crops can't wait. We schedule 4 zones across 3 slots, respecting pipeline conflicts, and minimise total cost.")

# ---------------------------------------------------------------- 3 Why quantum
s = prs.slides.add_slide(BLANK)
header(s, "Why quantum? A natural fit, honestly stated", "2  Quantum applicability", 3)
text(s, 0.5, 1.4, 6.0, 0.5, "Why it fits", size=22, color=NAVY, bold=True)
text(s, 0.5, 1.95, 6.0, 4.5, [
    ("Binary choice per (zone, slot): water or not", dict(size=17, after=10)),
    ("Quadratic penalties for constraints: exactly a QUBO, the native input of QAOA", dict(size=17, after=10)),
    ("Search space is 2^(zones x slots). It explodes with 100s of zones and 15-minute slots", dict(size=17, after=10)),
    ("Sampling many good schedules helps with uncertain weather scenarios", dict(size=17)),
])
box(s, 6.9, 1.4, 5.95, 5.3, LIGHT)
box(s, 6.9, 1.4, 5.95, 0.08, AMBER)
text(s, 7.1, 1.6, 5.6, 0.5, "Honest status", size=22, color=NAVY, bold=True)
text(s, 7.1, 2.15, 5.6, 4.4, [
    ("12 qubits is solvable exactly on a laptop.", dict(size=17, after=8)),
    ("We do NOT claim quantum advantage today.", dict(size=17, bold=True, color=AMBER, after=8)),
    ("What we prove: the full hybrid pipeline works and is ready for IBM hardware.", dict(size=17, after=8)),
    ("Real value is at district scale: 10,000+ variables coupled to energy markets, a regime where hybrid quantum-classical heuristics are being benchmarked.", dict(size=17)),
])
notes(s, "[0:30-0:50] The problem is a natural QUBO, which QAOA takes directly. Honest framing: at 12 qubits a classical solver is exact, so we claim a validated pipeline, not advantage. The value is at district scale where the search space explodes.")

# ---------------------------------------------------------------- 4 Architecture
s = prs.slides.add_slide(BLANK)
header(s, "Hybrid quantum-classical architecture", "3  Solution architecture", 4)
steps = [
    ("1  Farm data", "Soil moisture, weather, tariff, pipeline map", NAVY),
    ("2  QUBO + Ising", "Cost + penalty constraints become h, J coefficients", NAVY),
    ("3  QAOA circuit", "Qiskit, p = 3 layers, 12 qubits, 54 two-qubit gates", PURPLE),
    ("4  Filter + decode", "Sample shots, drop infeasible, pick cheapest", NAVY),
    ("5  Schedule", "Zone x slot table for the farmer or pump controller", TEAL),
]
bw, gap, x0, y0 = 2.18, 0.35, 0.5, 1.7
for i, (t, d, c) in enumerate(steps):
    x = x0 + i * (bw + gap)
    b = box(s, x, y0, bw, 2.1, c)
    text(s, x, y0, bw, 2.1, [(t, dict(size=17, bold=True, color=WHITE, after=8)), (d, dict(size=13, color=RGBColor(0xE6, 0xEC, 0xF5)))], shape=b, anchor=MSO_ANCHOR.MIDDLE)
    if i < 4:
        text(s, x + bw - 0.02, y0 + 0.75, gap + 0.04, 0.6, ">", size=28, color=GREY, bold=True, align=PP_ALIGN.CENTER)
# optimiser loop under box 3
lx = x0 + 2 * (bw + gap)
box(s, lx, 4.25, bw, 0.9, RGBColor(0xE9, 0xE4, 0xFB), PURPLE)
text(s, lx, 4.25, bw, 0.9, [("COBYLA optimiser", dict(size=14, bold=True, color=PURPLE, after=1)), ("updates gamma, beta", dict(size=12, color=INK))], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
text(s, lx - 0.05, 3.85, bw + 0.1, 0.4, "^  loop  v", size=14, color=PURPLE, bold=True, align=PP_ALIGN.CENTER)
text(s, 0.5, 4.2, 4.9, 0.9, "Classical computer prepares data and tunes angles; the quantum circuit evaluates the cost.", size=14, color=GREY)
# legend
box(s, 0.5, 5.55, 0.3, 0.3, NAVY); text(s, 0.85, 5.5, 2.3, 0.4, "Classical", size=14)
box(s, 2.6, 5.55, 0.3, 0.3, PURPLE); text(s, 2.95, 5.5, 2.3, 0.4, "Quantum", size=14)
box(s, 4.5, 5.55, 0.3, 0.3, TEAL); text(s, 4.85, 5.5, 2.3, 0.4, "Output", size=14)
box(s, 0.5, 6.1, 12.3, 0.7, LIGHT)
text(s, 0.65, 6.1, 12.0, 0.7, "Validated against baselines: fixed timer, greedy heuristic and exact brute force.", size=15, color=NAVY, bold=True, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "[0:50-1:15] Five steps. Farm data becomes a QUBO, then an Ising Hamiltonian. A QAOA circuit in Qiskit evaluates it while a classical COBYLA optimiser tunes the angles in a loop. We sample the result, filter out invalid plans, and output the schedule. Everything is validated against three classical baselines.")

# ---------------------------------------------------------------- 5 Encoding
s = prs.slides.add_slide(BLANK)
header(s, "How the problem becomes a quantum circuit", "4  Design", 5)
text(s, 0.5, 1.4, 6.0, 0.5, "Encoding", size=22, color=NAVY, bold=True)
card(s, 0.5, 1.95, 6.0, 1.15, "1 qubit = 1 decision", ["q(z, t) = 1 means: water zone z in slot t.  4 zones x 3 slots = 12 qubits."], TEAL)
card(s, 0.5, 3.25, 6.0, 1.45, "Cost term", ["energy x tariff(t)  +  volume x evaporation(t) x water price  +  stress weight x delay"], AMBER)
card(s, 0.5, 4.85, 6.0, 1.85, "Two penalty constraints", ["1. Each zone gets exactly the events it needs", "2. Zones on the same pipeline never share a slot", "Lowest-energy state = best valid schedule"], PURPLE)
text(s, 6.9, 1.4, 6.0, 0.5, "End-to-end run", size=22, color=NAVY, bold=True)
seq = [
    "Build QUBO matrix Q from farm data",
    "Convert to Ising (h, J); energies checked by assert",
    "Start QAOA with random angles gamma, beta",
    "Loop: run circuit, get expected cost, COBYLA updates angles",
    "Sample 2,048 shots from final distribution",
    "Keep feasible bitstrings, pick cheapest, decode to schedule",
]
for i, t in enumerate(seq):
    y = 1.95 + i * 0.8
    c = box(s, 6.9, y + 0.05, 0.55, 0.55, NAVY, shape=MSO_SHAPE.OVAL)
    text(s, 6.9, y + 0.05, 0.55, 0.55, str(i + 1), size=16, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=c)
    text(s, 7.55, y, 5.3, 0.7, t, size=15, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "[1:15-1:40] One qubit per zone-slot decision. The cost combines energy, evaporation and crop stress. Two penalty terms enforce demand and pipeline conflicts, so the lowest-energy state is the best valid schedule. On the right is the run: build, convert, optimise in a loop, sample, filter, decode.")

# ---------------------------------------------------------------- 6 Results
s = prs.slides.add_slide(BLANK)
header(s, "Result: 32% cheaper than a fixed timer, matches the exact optimum", "5  Demo results", 6)
kpis = [("27.92", "Fixed timer (EUR/day)", GREY), ("20.80", "Greedy heuristic", GREY), ("18.96", "QAOA = exact optimum", TEAL), ("32.1%", "Saving vs fixed timer", PURPLE), ("x35", "P(optimal) vs random", AMBER)]
kw = 2.3
for i, (v, l, c) in enumerate(kpis):
    x = 0.5 + i * (kw + 0.2)
    box(s, x, 1.4, kw, 1.35, LIGHT); box(s, x, 1.4, kw, 0.07, c)
    text(s, x, 1.5, kw, 0.7, v, size=34, color=c if c != GREY else NAVY, bold=True, align=PP_ALIGN.CENTER)
    text(s, x, 2.2, kw, 0.5, l, size=13, color=GREY, align=PP_ALIGN.CENTER)
pic = s.shapes.add_picture("results/demo.png", Inches(0.5), Inches(2.95), width=Inches(12.3))
text(s, 0.5, 2.95 + pic.height / 914400 + 0.05, 12.3, 0.8,
     "Left: schedules, fixed timer vs QAOA.  Centre: QAOA training.  Right: probability mass on the optimum (green) vs uniform random (red).  "
     "Feasible plans: 12% vs 0.4% random. P(optimal) rises with depth p=1,2,3: 0.0042, 0.0059, 0.0085.", size=12, color=GREY)
notes(s, "[1:40-2:10] Results from our run: fixed timer 27.92, greedy 20.80, QAOA 18.96 which equals the exact optimum, a 32 percent saving. The optimal schedule is 35 times likelier than random and improves with circuit depth. QAOA finds it by sampling and keeping the cheapest valid plan. Again, no advantage claim at this size.")

# ---------------------------------------------------------------- 7 Roadmap
s = prs.slides.add_slide(BLANK)
header(s, "From 12 qubits to district-scale farming", "6  Roadmap and impact", 7)
road = [("Today", "Aer simulator, 12 qubits, QAOA p=3", TEAL), ("Next", "Run on IBM QPU with error mitigation", PURPLE), ("Then", "CVaR objective, warm start from greedy", PURPLE),
        ("Scale", "Split by pipeline branch, hybrid solver", NAVY), ("Vision", "District scheduling + QML demand prediction", NAVY)]
rw = 2.3
for i, (t, d, c) in enumerate(road):
    x = 0.5 + i * (rw + 0.2)
    b = box(s, x, 1.6, rw, 1.9, c, shape=MSO_SHAPE.PENTAGON)
    text(s, x, 1.6, rw - 0.3, 1.9, [(t, dict(size=20, bold=True, color=WHITE, after=4)), (d, dict(size=13, color=RGBColor(0xE6, 0xEC, 0xF5)))], shape=b, anchor=MSO_ANCHOR.MIDDLE)
card(s, 0.5, 3.9, 6.05, 1.7, "Impact", ["Lower electricity use by shifting load to cheap or solar hours", "Less water lost to evaporation", "Healthier crops through timely irrigation"], TEAL)
card(s, 6.8, 3.9, 6.05, 1.7, "Limits we manage", ["NISQ noise and depth: shallow p, error mitigation", "Parameter tuning: multi-restart, CVaR", "Penalty tuning: decompose into sub-problems"], AMBER)
box(s, 0.5, 5.95, 12.35, 0.85, NAVY)
text(s, 0.5, 5.95, 12.35, 0.85, "A validated quantum pipeline for sustainable farming, ready for real hardware.  Thank you!", size=20, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "[2:10-2:40] Roadmap: run on IBM hardware with error mitigation, add CVaR and warm starts, decompose by pipeline branch for scale, and add QML demand prediction. Impact is lower energy, less water lost and healthier crops. We are honest about NISQ limits and have mitigations. Thank you, happy to take questions.")

prs.save("Quantum_Irrigation_Hackathon.pptx")
print("saved")
