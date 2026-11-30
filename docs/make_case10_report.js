// Case 10 combined report: resolved megasonic oscillation (ANSYS Fluent), cross-check with the hand analysis,
// ASSUMED / HAND-CALCULATED / SOLVED BY ANSYS, interpretation, PPT change list, references.
// Run:  NODE_PATH=E:/claude_tools/node_modules node docs/make_case10_report.js [out.docx]
// Figures: crosscheck_case10.py + analyze_resolved.py (results/case10), docs/make_case10_figs.py (E:/claude_tools/docfigs_out).
// Markup: **bold**, ~~italic~~.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, HeadingLevel, AlignmentType, WidthType,
  ShadingType, LevelFormat, BorderStyle, Footer, PageNumber, ImageRun,
} = require("docx");

const ROOT = path.join(__dirname, "..");
const R10 = path.join(ROOT, "results", "case10");
const FIG = "E:/claude_tools/docfigs_out";
const OUT = process.argv[2] || "C:/Users/paisr/Downloads/Project 1 - Case 10 report (resolved megasonics, ANSYS).docx";
const CW = 9360;
const FONT = "Calibri";

// corrected 15 deg bubble numbers (run_case10_bubbles.py, results_1d/case10_bubbles_*.csv)
const BUB = JSON.parse(fs.readFileSync(path.join(ROOT, "results_1d", "case10_bubbles_summary.json"), "utf8"));

// ---------- helpers ----------
function runs(text, extra = {}) {
  const out = [];
  String(text).split(/(\*\*[^*]+\*\*|~~[^~]+~~)/).forEach((s) => {
    if (!s) return;
    if (s.startsWith("**")) out.push(new TextRun({ text: s.slice(2, -2), bold: true, ...extra }));
    else if (s.startsWith("~~") && s.endsWith("~~") && s.length > 4) out.push(new TextRun({ text: s.slice(2, -2), italics: true, ...extra }));
    else out.push(new TextRun({ text: s, ...extra }));
  });
  return out;
}
const P = (t, o = {}) => new Paragraph({ children: runs(t), spacing: { after: 120, line: 276 }, ...o });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)], pageBreakBefore: true });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const Q = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: "Your question: " + t, color: "7A4B00" })] });
const B = (t, lvl = 0) => new Paragraph({ numbering: { reference: "bul", level: lvl }, children: runs(t), spacing: { after: 60 } });
const numCfg = [{ reference: "bul", levels: [
  { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 260 } } } },
  { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 260 } } } },
] }];
let numRef = 0;
function steps(items) {
  const ref = "num" + numRef++;
  numCfg.push({ reference: ref, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: 360, hanging: 360 } } } }] });
  return items.map((t) => new Paragraph({ numbering: { reference: ref, level: 0 }, children: runs(t), spacing: { after: 60 } }));
}
const EQ = (t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 120 },
  children: [new TextRun({ text: t, font: "Cambria Math", size: 23 })] });
const border = { style: BorderStyle.SINGLE, size: 4, color: "BBBBBB" };
const borders = { top: border, bottom: border, left: border, right: border };
function table(rows, widths, head = true, size = 18) {
  const tot = widths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: tot, type: WidthType.DXA }, columnWidths: widths,
    rows: rows.map((r, i) => new TableRow({
      tableHeader: head && i === 0, cantSplit: true,
      children: r.map((c, j) => new TableCell({
        borders, width: { size: widths[j], type: WidthType.DXA },
        shading: head && i === 0 ? { fill: "DCE6F1", type: ShadingType.CLEAR, color: "auto" } : undefined,
        margins: { top: 40, bottom: 40, left: 80, right: 80 },
        children: String(c).split("\n").map((line) => new Paragraph({ children: runs(line, { size, bold: head && i === 0 ? true : undefined }) })),
      })),
    })),
  });
}
function box(title, lines, fill = "FFF6E0", edge = "E0A030") {
  const kids = [new Paragraph({ children: [new TextRun({ text: title, bold: true, color: "7A4B00" })], spacing: { after: 80 } })];
  lines.forEach((l) => kids.push(typeof l === "string"
    ? new Paragraph({ numbering: { reference: "bul", level: 0 }, children: runs(l, { size: 20 }), spacing: { after: 50 } })
    : l));
  return new Table({
    width: { size: CW, type: WidthType.DXA }, columnWidths: [CW],
    rows: [new TableRow({ children: [new TableCell({
      borders: { top: { style: BorderStyle.SINGLE, size: 8, color: edge }, bottom: border, left: border, right: border },
      width: { size: CW, type: WidthType.DXA }, shading: { fill, type: ShadingType.CLEAR, color: "auto" },
      margins: { top: 100, bottom: 100, left: 160, right: 160 }, children: kids,
    })] })],
  });
}
const gap = () => new Paragraph({ children: [], spacing: { after: 60 } });
// one calculation, the user's format: formula + source -> inputs + origin -> substitution -> result -> meaning
function calc(title, formula, source, inputs, subst, result, meaning) {
  const kids = [
    new Paragraph({ children: [new TextRun({ text: title, bold: true, color: "1F3864", size: 21 })], spacing: { after: 60 } }),
    new Paragraph({ children: [new TextRun({ text: "Formula:  ", bold: true, size: 20 }), new TextRun({ text: formula, font: "Cambria Math", size: 21 }),
      new TextRun({ text: "   (" + source + ")", size: 18, color: "555555" })], spacing: { after: 50 } }),
    new Paragraph({ children: [new TextRun({ text: "Inputs:", bold: true, size: 20 })], spacing: { after: 30 } }),
    ...inputs.map((i) => new Paragraph({ numbering: { reference: "bul", level: 0 }, children: runs(i, { size: 19 }), spacing: { after: 20 } })),
    new Paragraph({ children: [new TextRun({ text: "Substitution:  ", bold: true, size: 20 }), ...runs(subst, { size: 20 })], spacing: { after: 40 } }),
    new Paragraph({ children: [new TextRun({ text: "Result:  ", bold: true, size: 20 }), ...runs(result, { size: 20, bold: true })], spacing: { after: 40 } }),
    new Paragraph({ children: [new TextRun({ text: "In plain words:  ", bold: true, size: 20 }), ...runs(meaning, { size: 20 })] }),
  ];
  return [new Table({
    width: { size: CW, type: WidthType.DXA }, columnWidths: [CW],
    rows: [new TableRow({ cantSplit: true, children: [new TableCell({
      borders: { top: border, bottom: border, right: border, left: { style: BorderStyle.SINGLE, size: 18, color: "2E5597" } },
      width: { size: CW, type: WidthType.DXA }, shading: { fill: "F4F7FB", type: ShadingType.CLEAR, color: "auto" },
      margins: { top: 90, bottom: 90, left: 160, right: 140 }, children: kids,
    })] })],
  }), gap()];
}
function pngSize(f) { const b = fs.readFileSync(f); return [b.readUInt32BE(16), b.readUInt32BE(20)]; }
let figNo = 0;
function fig(file, widthIn, caption) {
  if (!fs.existsSync(file)) throw new Error("missing figure " + file);
  const [w, h] = pngSize(file);
  const px = Math.round(widthIn * 96);
  figNo += 1;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 },
      children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width: px, height: Math.round(px * h / w) },
        altText: { title: "Figure " + figNo, description: caption.slice(0, 120), name: "fig" + figNo } })] }),
    new Paragraph({ spacing: { after: 200 }, children: [new TextRun({ text: `Figure ${figNo}. `, bold: true, size: 19 }), ...runs(caption, { size: 19 })] }),
  ];
}
const RES = "Resolved oscillating flow (ANSYS Fluent, Navier–Stokes), no D_osc closure, bubble-free.";

// ======================================================================================================
const C = [];
C.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 360, after: 120 },
  children: [new TextRun({ text: "Case 10: what megasonic sound really does to the H₂ above the slit", bold: true, size: 36 })] }));
C.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 },
  children: [new TextRun({ text: "ANSYS Fluent with the 1 MHz oscillation resolved (no mixing formula), checked against the hand analysis; what it changes in the presentation", size: 24, color: "444444" })] }));
C.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 300 },
  children: [new TextRun({ text: "Project 1: megasonic-assisted TMAH etching of poly-Si in a 100 nm × 10 µm slit  |  University of Arizona  |  30 November 2026", size: 20, color: "666666" })] }));

C.push(box("The answer in six sentences", [
  "**Case 10 asked one question:** when the 1 MHz sound is solved directly in ANSYS Fluent (no mixing formula), does it lower the H₂ at the slit mouth?",
  "**No, at any angle.** H₂ in the first row above the wafer: no sound 63.3724×, 90° MegPie 63.3716×, 15° 63.3718× saturation. The changes are −0.001 %.",
  "**The sound does move the liquid exactly as theory says.** At 15° the liquid slides ±49 nm sideways; a 0.39 µm Stokes layer forms at the wafer, matching the exact solution within 1 % (0.3 % on the fine mesh). At 90° nothing slides; the liquid is only squeezed up and down.",
  "**But moving is not mixing.** The vertical H₂ transport measured row by row is 1.0000× the no-sound value at every height (largest change +0.03 %), inside and above the Stokes layer, on all meshes and cell heights.",
  "**So the earlier 15° numbers are withdrawn.** Mouth 43×, plug growth −19 to −26 %, few seeds 54.5 nm/min and comb 253 nm all came from a mixing formula applied over the whole 54 µm film. Redone with the solved mouth, 15° behaves like no sound: " + BUB.headline + ".",
  "**The project's conclusion gets stronger, not weaker:** the sound does not change the H₂ at the mouth or inside the slit at any angle. Only the process levers (spin, temperature, concentration) and seed control (wetting, degassing) move the bottom etch.",
], "EAF3FB", "2E5597"));
C.push(gap());
C.push(P("**How this report is built.** Your cross-check file asked for two steps in order. **Part A** is the independent read of the ANSYS results, written from the raw Fluent outputs before the comparison (rows_B/S, field_B/S, summary.json, mouth logs; script crosscheck_case10.py). **Part B** scores the twelve predictions of the hand analysis against it. **Part C** says what ANSYS solved and what it corrects in the presentation, and owns the earlier error. **Part D** tells the physics as one story, from the transducer to the slit mouth, with your questions as headings and every calculation step by step. **Part E** lists what was ASSUMED, what was HAND-CALCULATED and fed in, and what ANSYS SOLVED. **Part F** redoes the bubble numbers. **Part G** is my reading of the results. **Part H** lists every slide change. References close the report."));
C.push(P("**A note on bias (honest).** The first read of these results was made before your cross-check file arrived. But the hand analysis was written in our earlier sessions, so I was not blind to it. To limit that, every Part A number comes from the raw Fluent files, not from the hand pages, and Part A was finished before Part B was written."));
C.push(P("**Standing caveats.** " + RES + " c_sat = 0.70 mM is ASSUMED. The Fluent cell is 10 µm tall; from 10 to 54 µm the liquid is the ordinary no-sound Levich film (hand-fed boundary value, Part E)."));

C.push(H2("Words used in this report"));
C.push(table([
  ["Term", "Meaning"],
  ["Mouth", "The top opening of the slit, where H₂ leaves the slit into the liquid above the wafer"],
  ["×sat", "H₂ concentration divided by its saturation value (0.70 mM, ASSUMED). 63× means 63 times more H₂ than the liquid can hold at rest"],
  ["Diffusion layer, δ_N = 54 µm", "The liquid skin on the wafer that the spin cannot stir; H₂ crosses it only by diffusion (Levich)"],
  ["Stokes layer, δ = 0.39 µm", "The thin skin at the wafer that is dragged back and forth by sideways sound motion; above it the liquid slides as one block"],
  ["Slip, u_t", "Sideways speed of the sound motion just above the Stokes layer (0 at 90°, 0.31 m/s at 15°)"],
  ["Shear", "How fast the sideways speed changes with height (1/s). Only shear can mix; a block sliding as one does not"],
  ["D_osc (closure)", "The old mixing formula u_t²/(2ω) = 7.7×10⁻⁹ m²/s, added to D. Case 10 does NOT use it"],
  ["D_eff", "The vertical H₂ transport the run actually gives: measured H₂ flux ÷ measured H₂ gradient, row by row"],
  ["Phase B / phase S", "Each Fluent run first settles with no sound (B), then turns the sound on (S). Same mesh, same cell, so S vs B is the cleanest comparison"],
  ["R0 / R90 / R15", "Runs with no sound / 90° (real MegPie) / 15° (what-if). _flat or _comb walls; _H5/_H20 = 5 or 20 µm cell; _fine = 2× finer mesh"],
], [2700, 6660]));

C.push(H2("Notation (symbols in the formulas)"));
C.push(table([
  ["Symbol", "Meaning", "Value used", "From"],
  ["f, ω", "frequency, angular frequency 2πf", "1 MHz, 6.283×10⁶ rad/s", "tool"],
  ["c, ρ", "sound speed, density of the liquid (water at 60 °C)", "1551 m/s, 983.2 kg/m³", "Del Grosso & Mader; IAPWS"],
  ["ν", "kinematic viscosity μ/ρ", "4.74×10⁻⁷ m²/s", "IAPWS (TMAH ≈ water, ASSUMED)"],
  ["D", "H₂ diffusivity at 60 °C", "9.59×10⁻⁹ m²/s", "Cussler + Stokes–Einstein"],
  ["Ω", "wafer spin 2π·rpm/60", "31.4 rad/s (300 rpm)", "ASSUMED"],
  ["I, p₀, U₀", "intensity, wave pressure √(2ρcI), wave speed p₀/(ρc)", "2 W/cm², 0.247 MPa, 0.1614 m/s", "I ASSUMED; Kinsler"],
  ["θ", "angle of the beam from the wafer SURFACE (90° = straight down)", "90° (MegPie), 15° (what-if)", "—"],
  ["R", "reflection coefficient at the wafer", "0.856 (90°); e^(i·0.200), |R| = 1 (15°)", "Brekhovskikh"],
  ["k, k_x, k_z", "wavenumber ω/c; along the wafer k cos θ; into the wafer k sin θ", "4051; 0 / 3913; 4051 / 1049 m⁻¹", "calc"],
  ["u_t, u_n, p_wall", "sideways speed, up-down speed, pressure at the wafer", "see section D2", "Brekhovskikh"],
  ["δ, δ_N, δ_v", "Stokes layer, H₂ diffusion layer, spin velocity layer", "0.39, 54, 123 µm", "Stokes, Levich, von Kármán"],
  ["k_m", "mass-transfer coefficient of the film D/δ_N", "1.78×10⁻⁴ m/s", "Levich"],
  ["s, a", "s = z/δ (height in Stokes layers); a = k_z z (phase of the wave with height)", "—", "—"],
], [1350, 3800, 2400, 1810]));

// ======================================================================================================
C.push(H1("Part A. Independent read of the ANSYS results (Step 1)"));
C.push(P("Everything in Part A comes from the Fluent output files of the eight production runs (Puma, 28–30 November 2026; copied to E:/claude_tools/case10_set2). Script: crosscheck_case10.py, which reads the per-cell time averages written by the UDF during the 200 measured cycles and the phase-matched snapshots. No hand value is used as an input."));

C.push(H2("A1. What was run"));
C.push(table([
  ["Run", "Sound", "Walls", "Cell height", "Cycles (settle + measure)", "Iterations per step", "Wall time"],
  ["R0_flat", "none", "flat", "10 µm", "phase B only", "20", "0.42 h"],
  ["R0_comb", "none", "comb (300 nm recess)", "10 µm", "phase B only", "20", "1.58 h"],
  ["R90_flat", "90° (squeeze only)", "flat", "10 µm", "50 + 50", "40", "1.75 h"],
  ["R15_flat", "15° (slide + squeeze)", "flat", "10 µm", "300 + 200", "40", "20.4 h"],
  ["R15_comb", "15°", "comb", "10 µm", "300 + 200", "40", "45.8 h"],
  ["R15_flat_H5", "15°", "flat", "5 µm", "300 + 200", "40", "20.0 h"],
  ["R15_flat_H20", "15°", "flat", "20 µm", "300 + 200", "40", "36.9 h"],
  ["R15_flat_fine", "15°", "flat", "10 µm, cells 2× finer, 80 steps/cycle", "60 + 40", "100", "47.4 h"],
], [1500, 1500, 1350, 1300, 1400, 1100, 1210]));
C.push(P("Each run: one 1 µm slit pitch, periodic left and right, the 10 µm deep slit below and 5–20 µm of liquid above. Phase B: no sound, run until the H₂ is steady. Phase S: the sound is switched on and the 1 MHz motion is solved every 25 ns (40 steps per cycle; 12.5 ns on the fine mesh)."));
C.push(P("**Check that the old mixing formula is not active.** The UDF still computes the closure value D_osc as a diagnostic. I checked the code order: it is computed only ~~after~~ the 200 measured cycles (finish_avg), written to the output (dump_rows), and wiped before anything else runs (clear_dosc). During the measurement the species equations saw only the molecular D and the solved flow."));

C.push(H2("A2. Is each run valid and converged?"));
C.push(table([
  ["Run", "valid flag", "H₂ out ÷ made (phase B)", "Stokes check: bulk / wall shear / 1 % height (vs exact)", "Profile error", "First-row H₂ drift over last 4 logs"],
  ["R0_flat", "true", "1.00000", "— (no sound)", "—", "—"],
  ["R0_comb", "true", "1.00000", "—", "—", "—"],
  ["R90_flat", "true", "1.00000", "— (no sideways motion to check)", "—", "0.00001 %"],
  ["R15_flat", "true", "1.00000", "0.991 / 0.998 / 0.981", "1.01 %", "0.0002 %"],
  ["R15_comb", "true", "1.00000", "0.991 / 0.998 / 0.981", "1.01 %", "0.002 %"],
  ["R15_flat_H5", "true", "1.00000", "0.991 / 0.998 / 0.981", "1.01 %", "0.0001 %"],
  ["R15_flat_H20", "true", "1.00000", "0.991 / 0.998 / 0.981", "1.01 %", "0.00001 %"],
  ["R15_flat_fine", "true", "1.00000", "0.997 / 1.001 / 0.993", "0.34 %", "0.000005 %"],
], [1450, 900, 1500, 2700, 1100, 1710]));
C.push(B("**Mass balance:** H₂ leaving through the top equals H₂ made by the etch to 5 decimals in every run. In phase S, the H₂ flux through each interior row equals the no-sound flux within 0.03 % (flat) and 0.3 % (comb, near the pockets)."));
C.push(B("**Time step:** the bulk sliding amplitude is 0.991 of the exact value at 40 steps per cycle, which is what the time-stepping scheme (BDF2) gives at 40 steps (0.9919), and 0.997 at 80 steps (scheme: 0.9980). The 0.9 % shortfall is the time-stepping, not an unconverged solve."));
C.push(B("**Mesh:** the 2× finer mesh changes the mouth result by less than 0.001 % and the wall shear from 0.998 to 1.001 of exact."));
C.push(B("**Cell height:** 5, 10 and 20 µm cells give the same sound effect (−0.001 % in every case) and the same D_eff profile near the wafer (max +0.026 % in all three)."));
C.push(P("**Verdict:** all eight runs are valid and converged for what they measure."));

C.push(H2("A3. How the liquid actually moves"));
C.push(...fig(path.join(R10, "crosscheck_case10.png"), 6.5, "Independent read from the raw Fluent outputs. (1) Sideways oscillation amplitude vs height; dotted = exact Stokes solution. (2) Oscillating shear amplitude. (3) Vertical H₂ transport with sound ÷ without, row by row. (4) Timing check: the velocity left in the snapshot taken when the bulk is at the zero of its swing; dotted = exact u_t e^(−s) sin s. Grey lines: 0.39 and 1.79 µm. " + RES));
C.push(H3("At 15° (R15 runs)"));
C.push(B("**Sideways sliding:** the liquid above ~2 µm slides with amplitude 0.307–0.309 m/s (0.310 on the fine mesh), the same at every height to within 0.6 %. Travel = u/ω = 0.31/6.283×10⁶ = ±49 nm."));
C.push(B("**The Stokes layer:** below ~2 µm the amplitude falls to zero at the wafer. Fluent vs exact: 0.2616 vs 0.2628 m/s at 0.38 µm, 0.3278 vs 0.3305 at 0.78 µm (overshoot), 0.3085 vs 0.3112 at 1.76 µm. Fine mesh at 0.39 µm: 0.2677 vs 0.2677."));
C.push(B("**Timing:** at 0.38 µm the snapshot gives 0.0964 m/s against the exact 0.0971 m/s. Divided by the amplitude this is a lead of 21.6° over the bulk (exact 21.7°). Fluent reproduces both the size and the timing of the Stokes layer."));
C.push(B("**Shear:** 1.11×10⁶ s⁻¹ at the wafer (1.12×10⁶ fine; exact √2·u_t/δ = 1.13×10⁶), 4.9×10⁵ at 0.30 µm, 8.0×10³ at 1.86 µm, 44 s⁻¹ at 3.9 µm and below 4 s⁻¹ from 5 to 7 µm. The shear is in the bottom ~2 µm only."));
C.push(B("**Up-down motion:** zero at the wafer (the wafer is a rigid wall in the model) and rising steadily with height to 0.014 m/s at 10 µm. That is the slight squeeze of the liquid by the sound pressure (about 1300 s⁻¹ times the height), reversing every cycle; travel 2.3 nm at the top."));
C.push(H3("At 90° (R90_flat)"));
C.push(B("**No sideways sliding:** amplitude below 4.2×10⁻⁵ m/s at every height (0.01 % of the 15° slide); shear 8–33 s⁻¹ from that tiny residue."));
C.push(B("**Only the squeeze:** up-down amplitude 0 at the wafer, rising to 0.0133 m/s at 10 µm (compression rate 1217 s⁻¹ × the 11 µm of liquid below, slit included)."));

C.push(H2("A4. Where does the vertical H₂ transport (D_eff/D) rise above 1, and by how much?"));
C.push(P("D_eff is measured, not assumed: for every horizontal row of faces, the total H₂ flux (convective + diffusive) is divided by the total H₂ gradient, both averaged over the 200 measured cycles. The same row in phase B (no sound) gives the reference."));
C.push(table([
  ["Run", "Largest rise anywhere", "Lowest value", "Highest row with rise > 1 % / > 0.5 % / > 0.1 %", "Inside the slit (max change)"],
  ["R90_flat", "+0.020 % (first row, 2.5 nm)", "−0.04 % (top row)", "none / none / none", "0.025 %"],
  ["R15_flat", "+0.027 % (first row)", "−0.05 % (top row)", "none / none / none", "0.029 %"],
  ["R15_comb", "+0.53 % (first row, beside the pockets)", "−0.06 %", "none / 2.5 nm / 43 nm", "0.68 % (pockets)"],
  ["R15_flat_H5", "+0.027 %", "−0.03 %", "none / none / none", "0.029 %"],
  ["R15_flat_H20", "+0.027 %", "−0.04 %", "none / none / none", "0.029 %"],
  ["R15_flat_fine", "+0.027 %", "−0.11 % (top row)", "none / none / none", "0.030 %"],
], [1500, 2300, 1500, 2400, 1660]));
C.push(B("**Flat walls, both angles:** D_eff/D is 1.000 at every height, inside the Stokes layer as well as above it. The +0.02–0.03 % in the first 50 nm appears at 90° too, where nothing slides. So it is not the sliding; it is at the level of the numerical noise."));
C.push(B("**Comb walls, 15°:** a real but tiny local effect: +0.5 % in the lowest 3 nm, falling below 0.1 % by 43 nm, right beside the recessed pockets where the H₂ does vary sideways. Above 0.05 µm nothing."));
C.push(B("**Top rows:** a −0.04 to −0.11 % dip in the last 0.3 µm under the held top boundary, in both angles (a boundary effect, A7)."));

C.push(H2("A5. Flux gain and mouth H₂ for every run"));
C.push(table([
  ["Run", "First-row H₂, no sound (×sat)", "First-row H₂, sound (×sat)", "Change", "Whole-cell transport gain (Σ dy/D_eff)", "Slit-top H₂ no sound → sound", "Floor H₂ (×sat)", "Bottom etch (nm/min)"],
  ["R90_flat", "63.3724", "63.3716", "−0.0012 %", "0.99999", "64.154 → 64.153", "122.258 → 122.256", "278.918 → 278.916"],
  ["R15_flat", "63.3724", "63.3718", "−0.0009 %", "0.99999", "64.154 → 64.151", "122.258 → 122.256", "278.918 → 278.916"],
  ["R15_comb", "63.3948", "63.4020", "+0.011 %", "1.00000", "64.177 → 64.183", "118.579 → 118.577", "279.729 → 279.728"],
  ["R15_flat_H5", "63.4366", "63.4359", "−0.0010 %", "0.99999", "64.221 → 64.218", "122.536 → 122.534", "279.954 → 279.953"],
  ["R15_flat_H20", "63.1080", "63.1074", "−0.0009 %", "0.99999", "63.883 → 63.880", "121.535 → 121.534", "276.703 → 276.702"],
  ["R15_flat_fine", "63.3730", "63.3728", "−0.0003 %", "0.99999", "64.149 → 64.146", "122.252 → 122.251", "278.914 → 278.913"],
], [1300, 1100, 1100, 900, 1250, 1350, 1250, 1110]));
C.push(P("The absolute level (63.1–63.4×) differs slightly between cell heights only because the top of each cell is held at the no-sound Levich value for its own height; that is the same in both phases and cancels in the change. **The change with sound is −0.001 % on flat walls and +0.01 % on comb walls: zero for any practical purpose.** The resistance of the 100 nm mouth spreading into the 1 µm pitch (the one place where a sideways flow could act) goes from 0.670 to 0.668 µm of plain-diffusion equivalent at 15° (−0.3 %) and is unchanged at 90°."));

C.push(H2("A6. What the results say, in my own words (written before Part B)"));
C.push(box("My reading of the ANSYS results on their own", [
  "The sound moves the liquid strongly at 15°: the whole layer slides ±49 nm a million times per second, and a 0.39 µm skin at the wafer is sheared hard (10⁶ s⁻¹). At 90° nothing slides; the liquid is just squeezed a few nm.",
  "None of that motion carries H₂ upward. Over a flat wafer the H₂ level changes only with height, not along the wafer. A sideways motion moves each height sideways, past liquid that holds exactly the same H₂, so nothing is exchanged. Fluent confirms this: vertical transport 1.000× at every height, even inside the sheared skin.",
  "The only place the H₂ varies along the wafer is within ~0.8 µm above each mouth (and beside comb pockets). There the sliding helps a little: −0.3 % in the mouth spreading resistance, +0.5 % in the lowest 3 nm beside pockets. Both are far too small to matter.",
  "So, on their own, the results say that megasonics at 1 MHz do not mix the 54 µm diffusion layer at all. The resolved part (0–10 µm, and 0–20 µm in the tall cell) shows no mixing. The part above 10 µm is not solved, but there the liquid slides as one block with even less shear (and the cell-height runs show the answer does not depend on where the top is). The mouth H₂ stays at the no-sound value at both angles.",
], "EEF6EE", "2E8B57"));

C.push(H2("A7. Odd things found in the outputs, and what they are"));
C.push(table([
  ["What I saw", "Cause (checked)", "Effect on the answer"],
  ["H₂ flux through the topmost row 2–4 % lower with sound", "Only the last face under the held top row (penalty pin + the flux measured with a central face value while Fluent uses second-order upwind). Every interior row agrees to 0.03 %.", "None: the mouth and D_eff use interior rows"],
  ["Shear up to 7.5×10³ s⁻¹ in the top ~0.5 µm", "A thin layer where the imposed top velocity (exact 0.3102 m/s) meets Fluent's bulk (0.3079 m/s, 0.74 % low from the time step). A boundary artefact, in every 15° run.", "D_eff there is 0.9995, not above 1. No mixing"],
  ["A steady sideways flow, −46 to −700 µm/s depending on the run", "Mostly the steady spin shear (top moving at 7.85 mm/s) not converged in phase B (large time steps, 20 iterations): at 3.86 µm, phase B has 2.09 mm/s against the straight-line 3.03 mm/s. It differs with run length and mesh, so it is not a physical streaming value. Some real second-order streaming may be mixed in; this setup cannot separate it.", "None measured: uniform along the wafer, ~10⁻⁵ m/s at the mouth (Péclet ~10⁻³); D_eff = 1.000 with it present. Must be converged properly before the streaming study (set B)"],
  ["Comb: +0.5 % D_eff in the lowest 3 nm", "Real: beside the pockets the H₂ varies sideways, so sliding exchanges a little", "Mouth H₂ +0.011 % (slightly up, not down)"],
], [2600, 4200, 2560]));

// ======================================================================================================
C.push(H1("Part B. Comparison with the hand analysis (Step 2)"));
C.push(P("Each row is one prediction of your cross-check file (section 7), the ANSYS number with the run and quantity, and the score. Where they differ I name the cause and which result decides."));
C.push(table([
  ["#", "Hand prediction", "ANSYS (run, quantity)", "Score"],
  ["1", "Stokes profile u_t|1 − e^(−(1+i)z/δ)|: 0.266 m/s at 0.39 µm, 0.330 at 0.78, ≈0.310 by 1.8; timing 21° ahead at δ", "R15_flat u_amp: 0.2616 at 0.38 µm (exact there 0.2628), 0.3278 at 0.78 (0.3305), 0.3085 at 1.76 (0.3112); fine mesh 0.2677 at 0.39 (0.2677). Timing 21.6° (exact 21.7°). Profile error 1.01 % / 0.34 % fine", "**Agrees** (within 1 %)"],
  ["2", "Deck above ~2 µm slides uniformly; shear ≪ 10³ s⁻¹", "R15_flat u_amp 0.3070–0.3089 from 2 to 9 µm; shear 594 at 2.9 µm (Stokes tail), 44 at 3.9, < 4 from 5–7 µm. Up to 7.5×10³ in the top 0.5 µm = boundary artefact (A7)", "**Agrees** (top artefact noted)"],
  ["3", "90°: u_x ≈ 0 at all heights; only small u_z", "R90_flat u_amp < 4.2×10⁻⁵ m/s; v amplitude 0 → 0.0133 m/s at 10 µm", "**Agrees**"],
  ["4", "R90 D_eff/D ≈ 1.00 everywhere (flag > 1.005)", "R90_flat: +0.020 % max, −0.04 % min", "**Agrees**"],
  ["5", "R15 D_eff/D > 1 only below ~1.8 µm; ≈ 1.00 from 2 to 10 µm (flag > 1.01 above 2 µm)", "Above 2 µm: 1.0000 (agrees). Below 1.8 µm: also 1.0000 (+0.027 % max, the same as at 90°)", "**Agrees above 2 µm; ANSYS shows LESS below**: no rise even in the skin"],
  ["6", "Highest row with mixing > 1 %: ≈ 1–2 µm (flag ≥ 3 µm)", "None: no row rises above 1 % (flat); comb: none above 1 %, > 0.5 % only to 2.5 nm", "**Differs, in the direction of less mixing**"],
  ["7", "Gain R90 ≈ 1.000; R15 ≈ 1.000–1.015, mouth 62–63× (flag gain > 1.02 or mouth < 61.5×)", "Whole-cell gain 0.99999 (R90, R15_flat), 1.00000 (comb); first-row 63.37× all", "**Agrees**, at the very bottom of the predicted range"],
  ["8", "H5/H10/H20 give the same D_eff near the wafer and the same gain", "Max D_eff rise +0.026/0.027/0.027 %; change in first-row H₂ −0.0010/−0.0009/−0.0009 %", "**Agrees**"],
  ["9", "Fine mesh/time step within ~1 %", "Change in first-row H₂ −0.0003 % (fine) vs −0.0009 %; Stokes error 0.34 % vs 1.01 %", "**Agrees**"],
  ["10", "H₂ out/made = 1.000 ± 0.001; valid = true", "1.00000 in all 8; valid true in all 8", "**Agrees**"],
  ["11", "Comb: small changes near mouth/pockets only; far field ≈ 1", "+0.5 % in the lowest 3 nm, < 0.1 % above 43 nm; in-slit 0.68 %; far field 1.0000", "**Agrees**"],
  ["12", "No steady drift in a flat periodic cell", "A steady sideways flow −46 to −700 µm/s appears, inconsistent between runs", "**Flag raised.** Investigated (A7): mostly the unconverged steady spin shear, a numerical issue; no effect on D_eff"],
], [400, 2900, 4300, 1760]));

C.push(H2("B1. The one real disagreement: no mixing even inside the Stokes layer (items 5–6)"));
C.push(P("The hand analysis allowed D_osc = 7.7×10⁻⁹ m²/s (D_eff/D up to 1.80) inside the 0.39–1.79 µm skin and called the result (×1.003–1.015) the ~~least~~ the sound could do. ANSYS finds ×1.0000: less than that least value."));
C.push(P("**Which result decides, and why.** ANSYS decides, because the hand page itself carried the reason as a caveat. Taylor–Aris (oscillatory) dispersion spreads a solute ~~along~~ the direction of the motion, using a concentration difference along that direction (Watson 1983, J. Fluid Mech. 133, 233). Here the motion is sideways (x) and the H₂ difference that matters is vertical (z). Over a flat wafer the H₂ does not change along x, so the sideways shear has nothing to work on. In the transport equation, the term u_x ∂c/∂x is zero when ∂c/∂x = 0, whatever u_x is."));
C.push(P("**Causes checked before accepting it** (the four listed on your page):"));
C.push(B("**Numerical diffusion:** the change is the same on the 2× finer mesh (−0.0003 % vs −0.0009 %), and any numerical diffusion would add mixing, not remove it."));
C.push(B("**Held top row affecting the wafer rows:** H5, H10 and H20 give the same near-wafer D_eff (+0.026–0.027 %)."));
C.push(B("**Oscillation not converged:** the bulk amplitude is 0.991 (40 steps) and 0.997 (80 steps) of exact, wall shear 0.998 / 1.001. The skin was sheared at full strength."));
C.push(B("**Sideways H₂ variation near the mouths:** this is exactly where ANSYS does show something: −0.3 % in the mouth spreading resistance and +0.5 % beside the comb pockets. So the mechanism works where the hand theory says it should, and nowhere else."));
C.push(P("**Conclusion changed by this:** none. The hand verdict was \"at most 1–2 %\". ANSYS says 0.00 %. The only number that moves is the \"least\" estimate (62.1–62.8×), which should read 63.37× (no change)."));

C.push(H2("B2. What ANSYS shows that the hand analysis did not predict"));
C.push(B("**No mixing even in the skin** (B1)."));
C.push(B("**The squeeze rate is 1217 s⁻¹, not ≈850 s⁻¹.** The hand page took (0.069 − 0.023)/54 µm, a difference of amplitudes. The local rate is ω·p_wall/(ρc²) = k·U₀·|1+R| = 1213–1217 s⁻¹, which is what Fluent was given and shows (0.0133 m/s at 11 µm of liquid). It is still a squeeze, not a shear, so the conclusion is unchanged."));
C.push(B("**Three numerical artefacts** (A7): the top boundary layer, the last-row flux and the unconverged steady spin shear. None changes the answer; the third must be fixed before any streaming study."));
C.push(B("**The comb pockets' local effect** is smaller than the hand allowed for (\"bottom ~1 µm\"): it is confined to the lowest ~43 nm."));
C.push(B("**Nothing changes inside the slit:** floor H₂ 122.258 → 122.256× and bottom etch 278.918 → 278.916 nm/min (R15_flat)."));

// ======================================================================================================
C.push(H1("Part C. What ANSYS solved, and what it corrects in the presentation"));
C.push(P("This part goes first among the explanations because it is what you will present. Each claim in the deck is listed with the old value and the Case 10 value. Every ANSYS number is introduced as \"From the simulation\", with the run and the quantity; hand or theory numbers are labelled as such."));
C.push(table([
  ["Claim in the deck", "Old value", "Case 10 value", "Source of the new value"],
  ["Mouth H₂ at 15°", "43× (Fluent 42–43×)", "63.37× (no change from no sound)", "From the simulation: first-row H₂, R15_flat phase S vs B"],
  ["Mouth H₂ at 90°", "63×", "63.37× (no change)", "From the simulation: R90_flat"],
  ["Film mixing at 15°", "D_osc = 7.7×10⁻⁹ m²/s over the film, k_m ×1.48", "D_eff/D = 1.000 at every height; gain 0.99999", "From the simulation: D_eff per row, R15_flat"],
  ["Stokes layer", "δ = 0.39 µm, 1 % at 1.79 µm (theory)", "Same: 1 % height 0.981 (normal) / 0.993 (fine) × 1.79 µm; profile within 1.01 % / 0.34 %", "From the simulation: u amplitude per row"],
  ["\"Fluent solves its mixing\" (slide 4)", "Fluent 42–43× presented as a check", "The old Fluent runs had the closure built in; Case 10 is the first run without it", "Code check (Part C2)"],
  ["Plug growth at 15°", "−19 to −26 % (111–137 µm/s)", "≈ no sound (143–183 µm/s)", "Inferred: the old 15° Fluent plug runs used the 43× mouth and the closure"],
  ["Few seeds, 15°", "54.5 nm/min", BUB.few15 + " nm/min (no sound 28.7–28.8)", "1D cycle redone with the solved mouth (Part F)"],
  ["Comb, seeds, 2-min bottom at 15°", "253 nm (−19 %)", BUB.comb15 + " nm (no sound 311.7)", "1D cycle redone (Part F)"],
  ["Cycle at 15°", "68.1 ms", BUB.cyc15 + " ms (no sound 48.6)", "1D cycle redone (Part F)"],
  ["Floor H₂ at 15°", "102×", "122× (unchanged)", "From the simulation: floor H₂, R15_flat"],
  ["Steady streaming", "≈ 60 µm/s (slide 4)", "≈ 46 µm/s (3u_t²/4c, theory); not resolved by Case 10", "Hand estimate (D4.7)"],
], [2100, 2000, 2700, 2560]));

C.push(H2("C1. Why 63× → 43× cannot happen"));
C.push(H3("(1) What ANSYS shows"));
C.push(...fig(path.join(FIG, "case10_deff.png"), 6.5, "(a) Vertical H₂ transport D_eff/D measured row by row: no sound, 90°, 15° flat and comb all lie on 1.00. The red dotted line is what the old model assumed over the whole film (1.80). (b) Zoom of the change with sound: within ±0.03 % (flat) and up to +0.5 % in the lowest 3 nm beside the comb pockets. " + RES));
C.push(...fig(path.join(FIG, "case10_mouth.png"), 5.6, "Mouth H₂: ANSYS gives 63.37× with no sound, at 90° and at 15°. The hand 'least' estimates (62.8×, 62.1×) were still generous. The old 42.6× came from the closure and is withdrawn."));
C.push(H3("(2) What theory says"));
C.push(B("**Mixing needs shear, not speed.** Taylor–Aris dispersion comes from neighbouring layers moving at different speeds. A block that slides as one carries its H₂ with it and exchanges nothing."));
C.push(B("**The shear lives only in the Stokes layer**, δ = √(2ν/ω) = 0.39 µm (1 % of the slip left at 1.79 µm). That is 0.7–3.3 % of the 54 µm film."));
C.push(B("**Above it, the film slides as one deck:** its timing is the same 5.73° at every height (D2.3), and its speed changes by only 0.7 % over 54 µm (shear 43 s⁻¹, ~19 000× weaker than in the skin)."));
C.push(B("**Even in the skin, sideways shear cannot lift H₂** when the H₂ changes only with height (B1). The layered-film estimate (×1.003–1.015) was an upper bound; ANSYS gives ×1.0000."));
C.push(B("**The old model instead used the speed** (D_osc = u_t²/2ω counts the rigid ±49 nm slide as mixing) **and spread it over the whole 54 µm** (Levich with D + D_osc: 1.80^(2/3) = 1.48, so 63/1.48 = 43×)."));

C.push(H2("C2. The old reasoning, step by step: what held and what failed"));
C.push(P("The earlier chain was: \"15° is not in phase along the wafer → the liquid slides → sliding mixes the film → the mouth drops to 43×\"."));
C.push(table([
  ["Step", "Holds?", "Why"],
  ["1. At 15° the phase changes along the wafer", "Yes", "k_x = 3913 m⁻¹: the timing shifts 180° every 0.80 mm. At 90° k_x = 0: the whole wafer is pushed at once"],
  ["2. So the liquid slides sideways (slip u_t)", "Yes", "u_t = U₀ cos θ |1+R| = 0.31 m/s at 15°, 0 at 90°. ANSYS shows 0.307–0.310 m/s"],
  ["3. Sliding mixes the film", "**No**", "Sliding mixes only where layers slide at different speeds (0.39–1.79 µm), and even there only if the H₂ varies along the slide. ANSYS: 1.000"],
  ["4. Mouth drops to 43×", "**No**", "Followed from step 3 applied over all 54 µm. ANSYS: 63.37× unchanged"],
], [3300, 900, 5160]));
C.push(P("**Owning the error.** The closure D_osc = u_t²/(2ω) was mine, and so was applying it over the whole Levich film. The old Fluent result (42–43×) was not an independent check. Fluent was given the same closure (D_osc/D imposed high across the whole box), and its top boundary was held at a Levich mouth value that already included D_osc. You spotted the whole-film problem on 26 November; Case 10 was built to settle it without any closure."));
C.push(P("**One small correction to how this was recalled:** it was said that \"90° is position-dependent and 15° is not\". It is the reverse. At 90° the push is the same everywhere along the wafer (k_x = 0, in phase). At 15° the timing changes along the wafer (k_x ≠ 0), and that is what makes the sideways slip."));

// ======================================================================================================
C.push(H1("Part D. The physics as one story, step by step"));
C.push(P("From the transducer to the slit mouth: the sound leaves the MegPie, reaches the wafer, meets the 54 µm diffusion layer and the 0.39 µm Stokes layer, and then either changes the H₂ at the mouth or not. Your questions appear where they belong."));

C.push(H2("D1. The sound leaves the MegPie"));
C.push(...calc("Wave pressure and wave speed", "p₀ = √(2ρcI),   U₀ = p₀/(ρc)", "Kinsler, Fundamentals of Acoustics",
  ["I = 2 W/cm² = 2×10⁴ W/m² (ASSUMED tool setting)", "ρ = 983.2 kg/m³ (water 60 °C, IAPWS); c = 1551 m/s (Del Grosso & Mader)"],
  "ρc = 983.2 × 1551 = 1.525×10⁶ Pa·s/m;  p₀ = √(2 × 1.525×10⁶ × 2×10⁴) = √(6.10×10¹⁰) = 2.47×10⁵ Pa;  U₀ = 2.47×10⁵ / 1.525×10⁶",
  "p₀ = 0.247 MPa,  U₀ = 0.1614 m/s",
  "The sound arriving from the transducer pushes with 0.25 MPa and moves the liquid at 0.16 m/s, back and forth a million times per second."));
C.push(...calc("Wavelength and wavenumber", "λ = c/f,   k = ω/c", "Kinsler",
  ["c = 1551 m/s; f = 10⁶ Hz; ω = 2π × 10⁶ = 6.283×10⁶ rad/s"],
  "λ = 1551/10⁶ = 1.551×10⁻³ m;  k = 6.283×10⁶/1551",
  "λ = 1.55 mm,  k = 4051 m⁻¹",
  "One sound wave is 1.55 mm long: 155 times the slit depth and 29 times the 54 µm film. Over anything this small the wave looks almost the same everywhere."));

C.push(H2("D2. The sound reaches the wafer"));
C.push(...calc("Splitting the wave along and into the wafer", "k_x = k cos θ,   k_z = k sin θ   (θ from the wafer surface)", "Kinsler",
  ["k = 4051 m⁻¹; θ = 90° (MegPie) or 15° (what-if)"],
  "90°: k_x = 4051 × cos 90° = 0, k_z = 4051;   15°: k_x = 4051 × 0.9659 = 3913, k_z = 4051 × 0.2588 = 1049",
  "90°: k_x = 0, k_z = 4051 m⁻¹;  15°: k_x = 3913, k_z = 1049 m⁻¹",
  "At 90° nothing in the wave changes along the wafer. At 15° the wave runs along the wafer with a trace wavelength 2π/k_x = 1.61 mm (the tool and Case 10 used 1.60 mm)."));
C.push(...calc("What the liquid does right at the wafer", "u_t = U₀ cos θ |1+R|,   u_n = U₀ sin θ |1−R|,   p_wall = p₀ |1+R|", "Brekhovskikh, Waves in Layered Media",
  ["U₀ = 0.1614 m/s, p₀ = 0.247 MPa (D1)", "90°: R = (Z_Si − Z_w)/(Z_Si + Z_w) = (19.65 − 1.53)/(19.65 + 1.53) = 0.856 (Z_Si = 2330 × 8433 = 19.65 MRayl)",
    "15°: beyond the critical angle (74.6° from the normal), all the sound reflects: R = e^(i·0.200), |1+R| = 1.990, |1−R| = 0.200"],
  "90°: u_t = 0.1614 × 0 = 0; u_n = 0.1614 × 1 × 0.144 = 0.023; p_wall = 0.247 × 1.856 = 0.458.   15°: u_t = 0.1614 × 0.966 × 1.990 = 0.310; u_n = 0.1614 × 0.259 × 0.200 = 0.008; p_wall = 0.247 × 1.990 = 0.49",
  "90°: u_t = 0, u_n = 0.023 m/s, p_wall = 0.458 MPa.   15°: u_t = 0.310 m/s, u_n = 0.008 m/s, p_wall ≈ 0.49 MPa",
  "At 90° the wafer is a pressure antinode: strong pressure, almost no motion, and no sideways slip at all. At 15° the liquid slides along the wafer at 0.31 m/s (±49 nm)."));
C.push(Q("Why is 90° \"in phase\" and 15° not? (three meanings of \"in phase\")"));
C.push(P("The phase of the wave is Φ = k_x x − ωt. \"In phase\" can mean three different things, and only the first explains the slip."));
C.push(H3("Meaning 1: along the wafer (x)"));
C.push(...calc("Timing difference across one slit pitch", "ΔΦ = k_x Δx", "plane-wave phase, Kinsler",
  ["k_x = 3913 m⁻¹ (15°) or 0 (90°); Δx = 1 µm (pitch, ASSUMED)"],
  "15°: ΔΦ = 3913 × 10⁻⁶ = 0.0039 rad = 0.22°; half a cycle (180°) needs π/3913 = 0.80 mm.  90°: ΔΦ = 0",
  "0.22° per pitch at 15° (0.06 % of a cycle, 0.6 ns); 0° at 90°",
  "At 90° every point of the wafer is pushed at the same moment (in phase), so nothing slides. At 15° the push arrives a little later further along; over millimetres that makes the slip. Across one 1 µm pitch neighbouring slits still move almost together (speed difference ≤ u_t ΔΦ = 0.0012 m/s, 0.39 %)."));
C.push(H3("Meaning 2: with height above the Stokes layer (z)"));
C.push(P("The incident and reflected waves add. With |R| = 1 at 15°, R = e^(iφ), φ = 0.200 rad and a = k_z z, the sideways speed is U₀ cos θ times the factor below. The timing φ/2 = 5.73° is the same at every height: above the skin the liquid moves as one deck."));
C.push(EQ("e^(−ia) + e^(iφ) e^(ia) = 2 cos(a + φ/2) · e^(iφ/2)"));
C.push(table([
  ["Height z", "a = 1049 z (rad)", "Size 2cos(a + 0.1)", "u_x amplitude (m/s)", "Timing"],
  ["0⁺ (top of skin)", "0", "1.9900", "0.3103", "5.73°"],
  ["2 µm", "0.0021", "1.9896", "0.3102", "5.73°"],
  ["10 µm", "0.0105", "1.9878", "0.3099", "5.73°"],
  ["54 µm", "0.0566", "1.9755", "0.3080", "5.73°"],
], [1900, 1800, 1800, 1900, 1960]));
C.push(P("Shear in the deck: (0.3103 − 0.3080)/54 µm ≈ 43 s⁻¹. From the simulation (R15_flat): the deck amplitude is 0.307–0.309 m/s from 2 to 9 µm, the same to 0.6 %."));
C.push(H3("Meaning 3: inside the Stokes layer"));
C.push(P("The wafer holds the liquid still, so close to it the motion leads the deck and is smaller. With s = z/δ, the sideways speed is u_t times the bracket below (Stokes 1851; Schlichting & Gersten)."));
C.push(EQ("u_x(z,t) = u_t [cos ωt − e^(−s) cos(ωt − s)],   size = u_t |1 − e^(−s) e^(−is)|"));
C.push(table([
  ["s = z/δ", "z (µm)", "Bracket size", "u_x amplitude (m/s)", "Lead over the deck", "From the simulation (R15_flat)"],
  ["0.1", "0.039", "0.135", "0.042", "42.2°", "0.0373 at 0.035 µm"],
  ["0.5", "0.195", "0.551", "0.171", "31.9°", "0.1535 at 0.169 µm"],
  ["1", "0.389", "0.859", "0.267", "21.1°", "0.2616 at 0.377 µm; lead 21.6°"],
  ["2", "0.777", "1.063", "0.330", "6.6° (overshoot)", "0.3278 at 0.783 µm"],
  ["4.605", "1.79", "1.001", "0.311", "−0.6° (in step)", "0.3085 at 1.756 µm"],
], [900, 1000, 1300, 1700, 1700, 2760]));
C.push(P("At the wafer itself the lead tends to 45°. This is the only place where layers move differently, and so the only place shear exists. At 90° none of this happens: the up-down timing shifts by up to ~70° over 54 µm (squeeze amplitude 3.7 → 11 nm), but that is a reversible squeeze, not a slide."));

C.push(H2("D3. The 54 µm diffusion layer (made by the spin)"));
C.push(Q("Where does the 54 µm come from?"));
C.push(...calc("Mass-transfer coefficient of the spinning wafer", "k_m = 0.620 D^(2/3) ν^(−1/6) Ω^(1/2)", "Levich 1962; Bard & Faulkner §9.3",
  ["D_H₂ = 4.5×10⁻⁹ m²/s at 25 °C (Cussler, table 5.2-2), scaled to 60 °C by Stokes–Einstein D ∝ T/μ: × (333.15/298.15) × (0.890/0.4665) = 9.59×10⁻⁹ m²/s",
    "ν = μ/ρ = 0.4665×10⁻³ / 983.2 = 4.74×10⁻⁷ m²/s (IAPWS; TMAH ≈ water, ASSUMED)", "Ω = 2π × 300/60 = 31.4 rad/s (300 rpm, ASSUMED)"],
  "D^(2/3) = 4.51×10⁻⁶;  ν^(−1/6) = 11.32;  Ω^(1/2) = 5.605;  k_m = 0.620 × 4.51×10⁻⁶ × 11.32 × 5.605",
  "k_m = 1.78×10⁻⁴ m/s",
  "The spinning wafer clears H₂ from its surface as if it were a liquid skin of the thickness below."));
C.push(...calc("Diffusion-layer thickness", "δ_N = D / k_m  ( = 1.61 D^(1/3) ν^(1/6) Ω^(−1/2) )", "Levich 1962",
  ["D = 9.59×10⁻⁹ m²/s; k_m = 1.78×10⁻⁴ m/s (above)"],
  "δ_N = 9.59×10⁻⁹ / 1.78×10⁻⁴ = 5.40×10⁻⁵ m",
  "δ_N = 54.0 µm",
  "The bottom 54 µm of liquid is the skin the spin cannot stir. H₂ from the slits must diffuse across it, which is why the mouth sits at about 63× saturation."));
C.push(...calc("Same thing from the spin flow (von Kármán check)", "v_down = 0.886 √(νΩ);  δ_v = √(ν/Ω);  δ_N/δ_v = 1.61 Sc^(−1/3), Sc = ν/D", "von Kármán 1921; Cochran 1934; Levich 1962",
  ["ν = 4.74×10⁻⁷ m²/s; Ω = 31.4 rad/s; D = 9.59×10⁻⁹ m²/s"],
  "√(νΩ) = √(1.49×10⁻⁵) = 3.86×10⁻³ → v_down = 3.4 mm/s;  δ_v = √(1.51×10⁻⁸) = 123 µm;  Sc = 49.4, Sc^(1/3) = 3.67 → 1.61/3.67 = 0.439 → δ_N = 0.439 × 123",
  "fresh liquid arrives at 3.4 mm/s; velocity layer 123 µm; δ_N = 54 µm ✓",
  "The spin flings liquid outward and pulls fresh liquid down; near the wafer that supply slows to nothing. H₂ spreads ~50× slower than momentum, so its stagnant layer is the bottom 54 µm of the 123 µm slow-flow layer."));
C.push(...calc("Faster spin thins the layer", "δ_N ∝ Ω^(−1/2) ∝ 1/√rpm", "Levich 1962",
  ["δ_N = 54.0 µm at 300 rpm; 1000 rpm (lever)"],
  "54.0 × √(300/1000) = 54.0 × 0.548;  check: k_m(1000 rpm) = 1.78×10⁻⁴ × √(1000/300) = 3.24×10⁻⁴ m/s → 9.59×10⁻⁹/3.24×10⁻⁴",
  "δ_N = 29.6 µm at 1000 rpm",
  "This is the real lever: the spin, not the sound, sets the film."));
C.push(Q("Is the 54 µm layer made by Schlichting (streaming)?"));
C.push(P("No. It is made by the spin alone (Levich/von Kármán), with or without sound. Schlichting's name belongs to two other things, both inside the 0.39 µm Stokes layer: the oscillating boundary layer itself (the \"Schlichting layer\" = Stokes layer = acoustic boundary layer), and the slow steady drift the sound drives inside it (Schlichting streaming, D4.7)."));

C.push(H2("D4. The 0.39 µm Stokes layer (made by the sound)"));
C.push(...calc("Stokes-layer thickness", "δ = √(2ν/ω);  slip left at height z: e^(−z/δ);  1 % height = δ ln 100", "Stokes 1851; Schlichting & Gersten",
  ["ν = 4.74×10⁻⁷ m²/s (IAPWS); ω = 6.283×10⁶ rad/s (1 MHz)"],
  "2ν/ω = 9.49×10⁻⁷ / 6.283×10⁶ = 1.51×10⁻¹³ m²;  δ = √(1.51×10⁻¹³);  1 %: 0.389 × 4.605",
  "δ = 0.389 µm;  1 % height = 1.79 µm.  From the simulation: 0.981 × 1.79 (normal mesh), 0.993 × 1.79 (fine)",
  "The sideways sound drags a skin only 0.39 µm thick at the wafer. Above ~1.8 µm the liquid slides as one block."));
C.push(...calc("How much of the diffusion layer the sound can shear", "reach = δ/δ_N  and  (δ ln 100)/δ_N", "ratio of D4 and D3",
  ["δ = 0.389 µm; 1 % height 1.79 µm; δ_N = 54.0 µm"],
  "0.389/54.0 = 0.0072;  1.79/54.0 = 0.033",
  "0.72 % (to δ) or 3.3 % (to the 1 % height) of the film",
  "Even at 15° the sound can shear at most the bottom 3 % of the skin the spin leaves unstirred."));
C.push(Q("Is it luck which layer gets stirred?"));
C.push(...calc("Frequency needed for the Stokes layer to fill the diffusion layer", "δ = √(2ν/ω) = √(ν/(πf))  →  f = ν/(π δ²)", "Stokes 1851",
  ["ν = 4.74×10⁻⁷ m²/s; δ wanted = δ_N = 54 µm"],
  "f = 4.74×10⁻⁷ / (π × (54×10⁻⁶)²) = 4.74×10⁻⁷ / 9.16×10⁻⁹",
  "f ≈ 52 Hz",
  "Not luck: δ is fixed by f and ν alone, and it shrinks as 1/√f (0.23 µm at 3 MHz). Only a 52 Hz shaking would reach through 54 µm; megasonics are 20 000 times too fast."));
C.push(Q("How does the frequency go ineffective in the 54 µm and in the 0.39 µm?"));
C.push(B("**In the 54 µm film:** above the Stokes layer the liquid slides as one deck (same timing everywhere, D2 meaning 2). A deck has no shear, so higher or lower MHz changes nothing there."));
C.push(B("**In the 0.39 µm skin:** higher frequency makes the skin thinner (1/√f) and its sideways shear cannot lift H₂ that varies only with height (B1). So within the MHz range no frequency helps."));
C.push(Q("Didn't Deymier use only the Stokes layer?"));
C.push(P("Yes, and for his problem that is right. Deymier et al. (J. Appl. Phys. 88, 6821, 2000) compute the force that removes particles sitting ~~on~~ the wafer. That force acts in the acoustic boundary layer, ~√(μ/(ωρ)), which they say \"extends only over a very few micrometers\" and \"does not exceed 3 µm\" at 700 kHz. Our check at 700 kHz and 25 °C: δ = √(2 × 8.93×10⁻⁷/(2π × 7×10⁵)) = 0.64 µm, 1 % at 2.9 µm, consistent. They did not need mass transfer, so the diffusion layer does not appear. Their streaming force reaches hundreds of µm only near the Rayleigh angle, which is a separate mechanism (streaming, not mixing)."));
C.push(Q("What is u_x?"));
C.push(P("u_x is the sideways (along-the-wafer) speed of the liquid at height z and time t. Its profile is the Stokes formula of D2 meaning 3: 0 at the wafer, 0.27 m/s at δ (0.859 × u_t), 0.33 m/s at 0.78 µm (a small overshoot), and 0.31 m/s from ~1.8 µm up through the whole film. From the simulation: the same, within 1 %."));
C.push(Q("If the slosh is sideways, does 15° lower the H₂?"));
C.push(P("Only if the sideways slosh can carry H₂ upward, and it cannot:"));
C.push(...steps([
  "**The transport equation** (Bird, Stewart & Lightfoot): ∂c/∂t + u_x ∂c/∂x + u_z ∂c/∂z = D∇²c.",
  "**Away from the mouths the H₂ changes with height, not along the wafer:** ∂c/∂x ≈ 0, so u_x ∂c/∂x ≈ 0 whatever u_x is. Moving with the block, nothing changes (the moving-frame argument).",
  "**Lifting H₂ needs u_z.** At 90° the only u_z is the squeeze (reversible, 2–11 nm). At 15° there is also the continuity twitch |∂u_z/∂z| = k_x u_t = 3913 × 0.31 = 1213 s⁻¹, giving ~1.2 mm/s at 1 µm and a travel of 0.19 nm, reversing every cycle. Not mixing.",
  "**Cross-check with the slosh size:** ξ/pitch = 49 nm / 1 µm = 4.9 %; any exchange with the sideways H₂ variation near a mouth scales with its square, ~0.2 %, and only within ~0.8 µm of the mouth. From the simulation: −0.3 % in the mouth spreading resistance.",
  "**So:** 15° does not lower the H₂ at the mouth. From the simulation: 63.3724× → 63.3718×.",
]));
C.push(H3("D4.6 The layered-film estimate (hand, now superseded)"));
C.push(...calc("Resistances in series, D_osc only in the skin (ASSUMED film model)", "R_f = ℓ/(D + D_osc) + (δ_N − ℓ)/D,  gain = R_f0/R_f", "steady 1D Fick; Taylor 1953, Aris 1956 for D_osc",
  ["D_osc = u_t²/(2ω) = 0.3103²/(2 × 6.283×10⁶) = 7.7×10⁻⁹ m²/s (closure, applied only in the skin)", "D = 9.59×10⁻⁹ m²/s; δ_N = 54.1 µm; ℓ = 0.39 or 1.79 µm"],
  "No sound R_f0 = 54.1×10⁻⁶/9.59×10⁻⁹ = 5641 s/m.  ℓ = 0.39: 22.6 + 5601 = 5624 → ×1.003.  ℓ = 1.79: 103.8 + 5455 = 5559 → ×1.015.  Ceiling (D_osc → ∞ in 0.39 µm): 5641/5601 = ×1.007",
  "Hand: mouth 62.8× (0.39 µm), 62.1× (1.79 µm), ≥ 62.5× (ceiling).  ANSYS: ×1.0000, 63.37×",
  "Even this generous estimate gave only 1–2 %. ANSYS shows the true gain is zero, because D_osc does not act across the skin at all (B1)."));
C.push(Q("Is Schlichting streaming the same as D_osc?"));
C.push(P("No. D_osc (Taylor–Aris) is a mixing rate from the back-and-forth motion. Schlichting streaming is a slow ~~steady~~ drift that the oscillation drives inside the Stokes layer (a second-order effect), which then pulls a weak outer (Rayleigh) streaming."));
C.push(...calc("Size of the steady streaming at 15°", "u_s ≈ 3u_t²/(4c)", "Rayleigh 1884; Schlichting 1932; Lighthill 1978",
  ["u_t = 0.31 m/s; c = 1551 m/s"],
  "3 × 0.31² / (4 × 1551) = 0.288/6204",
  "u_s ≈ 46 µm/s (the deck said ≈ 60)",
  "About 6700 times slower than the shaking. It needs the wave's variation along the wafer over millimetres, which a 1 µm periodic cell cannot contain, so Case 10 does not resolve it (A7). It belongs to the planned streaming study (set B)."));

C.push(H2("D5. Each layer, 90° against 15°"));
C.push(table([
  ["Layer", "90° (real MegPie)", "15° (what-if)"],
  ["At the wafer", "u_t = 0; u_n = 0.023 m/s (3.7 nm); p_wall = 0.458 MPa", "u_t = 0.31 m/s (±49 nm); u_n = 0.008 m/s (1.3 nm); p_wall ≈ 0.49 MPa"],
  ["Stokes layer 0–1.79 µm", "Not formed (no slip). From the simulation: u < 4.2×10⁻⁵ m/s", "Formed: u_x 0 → 0.27 m/s at 0.39 µm → 0.31; shear 1.1×10⁶ s⁻¹ at the wafer. From the simulation: within 1 %"],
  ["Deck 1.79–54 µm", "Only the squeeze: u_z 0.023 → 0.069 m/s (11 nm) at 54 µm (k_z z = 0.219); no shear", "Slides as one: u_x 0.310 → 0.308 m/s (0.7 %), timing 5.73° everywhere, shear 43 s⁻¹; u_z 0.013 m/s (2.1 nm)"],
  ["Mixing (hand, closure)", "0 (even counting u_n: u_n²/2ω = 4.3×10⁻¹¹ m²/s = 0.4 % of D, an upper bound)", "7.7×10⁻⁹ m²/s if the closure were valid in the skin"],
  ["Mixing (ANSYS, measured)", "D_eff/D = 1.000 (max +0.02 %)", "D_eff/D = 1.000 (max +0.03 %); comb +0.5 % in the lowest 3 nm"],
  ["Mouth H₂", "63.37× (hand 63×)", "63.37× (hand 62–63×; old 43× withdrawn)"],
], [1900, 3500, 3960]));

C.push(H2("D6. What ANSYS solved in Case 10"));
C.push(B("**The cell:** one 1 µm pitch with the 100 nm × 10 µm slit (flat or comb walls), periodic left and right, 10 µm of liquid above (5 and 20 µm for the height check). 44 400 cells: 5 nm across, 10 nm vertically (half of that on the fine mesh)."));
C.push(B("**The equations:** full unsteady Navier–Stokes (Coupled solver, second-order schemes for pressure, momentum and all species), three species (OH⁻, silicate, H₂) with electromigration, and the etch reaction on the poly-Si walls."));
C.push(B("**The sound:** a sideways body force ρ u_t ω cos ωt (15° only) plus the top moving with the deck (u_t sin ωt), and a uniform squeeze (mass source) with the matching up-down outflow at the top (both angles). Fluent then finds the Stokes layer, the shear and the H₂ transport itself."));
C.push(B("**What it measured:** per-row H₂ fluxes and gradients over 200 cycles, the oscillation amplitude and shear per cell, phase-matched snapshots, the mouth spreading, and conservation checks."));
C.push(B("**What it cannot contain:** variation along the wafer over millimetres (so no steady streaming and no 43 s⁻¹ deck shear), the 10–54 µm part of the film (plain Levich, no sound), bubbles, and the MegPie duty cycle."));

// ======================================================================================================
C.push(H1("Part E. ASSUMED / HAND-CALCULATED (fed in) / SOLVED BY ANSYS"));
C.push(H2("E1. ASSUMED (inputs and modelling choices not measured for our process)"));
C.push(table([
  ["Item", "Value", "Why it matters here"],
  ["Chemistry", "5 wt % TMAH, 60 °C; Seidel rate law for TMAH; ER_ref = 300 nm/min; order 0.25 in OH⁻", "Sets how much H₂ is made (the level, not the sound effect)"],
  ["H₂ saturation c_sat", "0.70 mM", "Only rescales ×sat; cancels in the change"],
  ["Liquid properties", "water at 60 °C (ρ, μ, c); TMAH ≈ water", "δ, δ_N and the wave"],
  ["Sound", "1 MHz, 2 W/cm², plane wave; 15° is a what-if (the flat MegPie cannot tilt)", "u_t, p_wall"],
  ["Spin", "300 rpm; Couette gap 2 mm (top shear G = 785 s⁻¹)", "Levich film; the steady spin shear in the cell"],
  ["Geometry", "1 µm pitch, infinite periodic array, flat rigid wafer (its own sideways/up-down motion neglected)", "No along-wafer variation inside the cell"],
  ["Cell height", "10 µm (5 and 20 µm checked); above it the no-sound Levich film", "Where the solved region ends"],
  ["Bubbles", "none (bubble-free by design, user decision)", "Bubbles handled by the 1D cycle (Part F)"],
], [2000, 4100, 3260]));
C.push(H2("E2. HAND-CALCULATED and fed into Fluent"));
C.push(table([
  ["Fed in", "Value", "From"],
  ["Sideways slip amplitude u_t", "0.3106 m/s (15°), 0 (90°)", "Brekhovskikh reflection (D2)"],
  ["Body force driving the deck", "ρ u_t ω cos ωt", "same"],
  ["Wall pressure p_wall", "0.490 MPa (15°), 0.458 MPa (90°)", "same"],
  ["Squeeze outflow at the top", "ω p_wall/(ρc²) × liquid area/pitch = 0.0143 m/s (15°), 0.0134 m/s (90°)", "compressibility of water"],
  ["Top species values (held)", "OH⁻ 510.08, silicate 43.98, H₂ 36.235 mM at 9.95 µm (51.8× sat)", "1D Levich no-sound film at that height"],
  ["Spin shear at the top", "G·H = 785 × 10 µm = 7.85 mm/s, steady", "Couette, gap ASSUMED"],
  ["Diffusivities", "D_H₂ = 9.59×10⁻⁹ m²/s etc.", "Cussler + Stokes–Einstein"],
  ["Post-processing", "D_eff = −J/∇c per row; spreading resistance; Σ dy/D_eff", "analyze_resolved.py, crosscheck_case10.py"],
], [2500, 4000, 2860]));
C.push(H2("E3. SOLVED BY ANSYS"));
C.push(table([
  ["Solved", "Result"],
  ["The 1 MHz flow in the cell (Navier–Stokes, every 25 ns)", "Deck 0.307–0.310 m/s; Stokes layer within 1 % (0.34 % fine) of exact; timing 21.6° at δ"],
  ["Shear and where it stops", "1.11×10⁶ s⁻¹ at the wafer; 1 % of the slip at 0.981 (0.993 fine) × 1.79 µm; < 4 s⁻¹ at 5–7 µm"],
  ["H₂, OH⁻, silicate transport with the solved flow", "D_eff/D = 1.000 at every height (max +0.03 % flat, +0.5 % in the lowest 3 nm beside comb pockets)"],
  ["Mouth H₂", "63.3724 → 63.3718× (15°), 63.3716× (90°)"],
  ["Mouth spreading", "0.670 → 0.668 µm equivalent (15°), unchanged (90°)"],
  ["Inside the slit", "Floor H₂ 122.258 → 122.256×; bottom etch 278.918 → 278.916 nm/min; bottom/top 0.9567"],
  ["Conservation", "H₂ out/made 1.00000; interior rows agree within 0.03 %"],
], [3600, 5760]));

// ======================================================================================================
C.push(H1("Part F. Consequence for the bubble results"));
C.push(P("The earlier 15° bubble numbers rested on the closure mouth (43×). With the mouth that Case 10 solved (unchanged from no sound), the 1D bubble cycle was rerun on the laptop (run_case10_bubbles.py). Everything else was kept as before, including the in-slit plug pulsation at 15° (a separate in-slit mechanism driven by p_wall, not the film closure). The cycle model is the case 4/8 model: modelled pumping, not a full acoustic-streaming solution."));
C.push(table(BUB.table, [3300, 2000, 2000, 2060]));
C.push(...fig(path.join(FIG, "case10_bubbles.png"), 6.5, "Bubble cycle redone with the solved mouth. (a) Comb walls, seeds present: the corrected 15° curve (orange) lies on the no-sound and 90° curves; the old 15° curve (red dotted) was the closure artefact. (b) Flat walls, few seeds: the corrected 15° bottom etch equals no sound. 1D model; in-slit pulsation kept; ASSUMED values as in cases 4 and 8."));
C.push(P("**Reading:** " + BUB.reading));

// ======================================================================================================
C.push(H1("Part G. My interpretation of the results"));
C.push(H2("G1. What is now solid"));
C.push(B("**90°: no mixing, solved.** R90 shows no sideways motion, no shear beyond numerical residue and D_eff/D = 1.000 at every height. The real MegPie does not change the H₂ above or inside the slit, by direct simulation."));
C.push(B("**15°: no mixing in the solved region (0–10 µm, and 0–20 µm in the tall cell).** The skin is sheared at full strength and still adds no vertical transport over a flat wafer."));
C.push(B("**The Stokes layer is real and exactly as theory says** (0.39 µm, 1 % at 1.79 µm; Fluent 0.981–0.993 of it)."));
C.push(H2("G2. What is inferred, not solved"));
C.push(B("**10–54 µm.** Not in the cell. The evidence that nothing happens there: (1) the 5, 10 and 20 µm cells give the same answer, so moving the top does not matter; (2) theory gives a one-deck slide with 43 s⁻¹ shear there, 25 000 times less than in the skin, which itself mixes nothing; (3) the H₂ there varies only with height. If you want this solved rather than inferred, a 54 µm-tall cell is possible: about 5× the cells, roughly 5–10 days per 15° run at 40 iterations per step. I would not recommend it for this question, but I can build it."));
C.push(B("**The real tool's duty cycle and bubbles** are outside Case 10; they are in the 1D cycle (Part F) and cases 7–8."));
C.push(H2("G3. Precision caveats"));
C.push(B("The sound effects found (≤ 0.03 % flat) are far below the ±0.5 % settle tolerance; they are best read as \"zero\", not as a measured small number."));
C.push(B("The per-row convective flux uses a central face value while Fluent transports with second-order upwind; this explains the last-row artefact and is negligible elsewhere."));
C.push(B("The steady spin shear in phase B was not converged (A7). It does not affect this result, but it must be converged before the streaming study."));
C.push(B("**Older Fluent runs (cases 1–9) used Fluent's default first-order upwind for the species** (found in smoke test 2, 26 November). Case 10 is second order. The older H₂ levels agree with the 1D model, so the effect looks small, but it should be stated wherever those runs are quoted."));
C.push(H2("G4. What this means for the project"));
C.push(B("The two transport questions are now both closed by simulation: sound cannot get inside the slit (cases 2–8), and it does not mix the film above the mouth either (Case 10). That holds at any angle and any MHz frequency."));
C.push(B("With bubbles, every sound setting now gives the no-sound result. The levers (spin ≥ 1000 rpm, cooler first step, concentration) and seed control (pre-wet, degassing) remain the only ways to move the bottom etch."));
C.push(B("The one open place for megasonics is outside transport: seeds and wetting (a megasonic pre-wet), and the steady streaming / bubble microstreaming of the planned set B. Those need either wafer tests or a different model, not a mixing coefficient."));

// ======================================================================================================
C.push(H1("Part H. Changes to the presentation, slide by slide"));
C.push(P("Deck: Downloads/\"Project1_revised ppt - two layers slide.pptx\" (15 slides; slide numbers below are positions in this file). Only claims that rest on the whole-film mixing or on the old 15° numbers change; every other word, number and layout stays as you made it. The edited deck will be saved as a new file."));
C.push(table(BUB.ppt, [700, 3000, 3400, 2260], true, 17));
C.push(P("**Figures that carry old 15° values** (slide 4 Fluent D_osc/D panel, slide 7 Fig. 5, slide 11 Fig. 9): as agreed on 28 November (option b), they will be re-plotted in the same style with the corrected values: slide 11 from Figure " + (figNo) + " of this report, slide 4 with the Case 10 D_eff panel, and slide 7 with the 15° column replaced by the corrected run (or the no-sound map labelled \"15° = no sound, Case 10\")."));
C.push(P("**Not about D_osc, but worth fixing at the same time:** slide 7 \"~20 nm radius\" → 13 nm (the 100× seed from Laplace); slide 7 \"1234.567/min to 882.35/min\" → about 1235 and the corrected value per minute (no false precision); slides 9 and 10 use c = 1555 m/s, elsewhere 1551 (ξ unchanged at the shown precision); slides 5 and 6 show the slide number 4 (placeholder)."));

// ======================================================================================================
C.push(H1("References"));
C.push(P("Status: **read** = PDF in hand and the quoted point checked; **std** = standard reference, volume/page to be checked against the original before sharing; **verify** = details less certain. Full list with \"used for\": megasonic_etch/docs/references_case10.md."));
const refs = [
  ["A. Diffusion layer", "Levich, Acta Physicochim. URSS 17, 257 (1942) [std]; Levich, Physicochemical Hydrodynamics, Prentice-Hall (1962) [std]; Bard & Faulkner, Electrochemical Methods, 2nd ed. (2001) §9.3 [std]; Newman, J. Phys. Chem. 70, 1327 (1966) [std]; Newman & Thomas-Alyea, Electrochemical Systems (2004) [std]"],
  ["B. Spin flow", "von Kármán, Z. Angew. Math. Mech. 1, 233 (1921) [std]; Cochran, Proc. Camb. Phil. Soc. 30, 365 (1934) [std]; Schlichting & Gersten, Boundary-Layer Theory, 9th ed. (2017) [std]"],
  ["C. Stokes layer", "Stokes, Trans. Camb. Phil. Soc. 9, 8 (1851) [std]; Deymier et al., J. Appl. Phys. 88, 6821 (2000) [read]; Deymier et al., J. Appl. Phys. 88, 2423 (2000) [read]; Landau & Lifshitz, Fluid Mechanics §24 [std]"],
  ["D. Oscillatory mixing", "Taylor, Proc. R. Soc. A 219, 186 (1953) [std]; Aris, Proc. R. Soc. A 235, 67 (1956) [std]; Chatwin, J. Fluid Mech. 71, 513 (1975) [std]; Watson, J. Fluid Mech. 133, 233 (1983) [std]; Kurzweg, J. Fluid Mech. 156, 291 (1985) [verify]"],
  ["E. Streaming", "Rayleigh, Phil. Trans. R. Soc. 175, 1 (1884) [std]; Schlichting, Phys. Z. 33, 327 (1932) [std]; Eckart, Phys. Rev. 73, 68 (1948) [std]; Nyborg in Physical Acoustics IIB (1965) [std]; Lighthill, J. Sound Vib. 61, 391 (1978) [std]; Riley, Annu. Rev. Fluid Mech. 33, 43 (2001) [std]"],
  ["F. Sound at the wafer", "Brekhovskikh, Waves in Layered Media, 2nd ed. (1980) [std]; Kinsler et al., Fundamentals of Acoustics, 4th ed. (2000) [std]; Viktorov, Rayleigh and Lamb Waves (1967) [std]; Hopcroft, Nix & Kenny, J. Microelectromech. Syst. 19, 229 (2010) [std]"],
  ["H. Properties", "Wagner & Pruss, J. Phys. Chem. Ref. Data 31, 387 (2002) [std]; Huber et al., J. Phys. Chem. Ref. Data 38, 101 (2009) [std]; Del Grosso & Mader, J. Acoust. Soc. Am. 52, 1442 (1972) [std]; Cussler, Diffusion, 3rd ed. (2009) [std]; Bird, Stewart & Lightfoot, Transport Phenomena, 2nd ed. (2002) [std]"],
  ["I. Chemistry and slit", "Seidel et al., J. Electrochem. Soc. 137, 3612 (1990) [std]; Womersley, J. Physiol. 127, 553 (1955) [std]; Moffatt, J. Fluid Mech. 18, 1 (1964) [std]"],
];
C.push(table([["Group", "References"], ...refs], [1900, 7460], true, 17));
C.push(P("**Gap in the literature:** no paper found combines the Levich diffusion layer of a spin tool with the megasonic Stokes layer to ask how much of the film the sound mixes. The comparison here (0.72 % / 3.3 % reach; ANSYS gain 1.0000) is this project's own result; a measured k_m vs rpm and power on a single-wafer megasonic tool would be the ideal check.", { spacing: { before: 120 } }));
C.push(P("**Where everything is:** Fluent outputs E:/claude_tools/case10_set2 (from Puma ~/project1/results/R*); analysis results/case10/ (summary_case10.csv, crosscheck_case10.csv, crosscheck_rows_<run>.csv, figures); bubble rerun results_1d/case10_bubbles_*.csv; code run_resolved.py, fluent2d/udf/resolved_extra.c, analyze_resolved.py, crosscheck_case10.py, run_case10_bubbles.py; this document docs/make_case10_report.js + docs/make_case10_figs.py."));

// ---------- build ----------
const doc = new Document({
  creator: "Project 1", title: "Case 10 report: resolved megasonics",
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 32, bold: true, font: FONT, color: "1F3864" }, paragraph: { spacing: { before: 240, after: 160 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 26, bold: true, font: FONT, color: "2E5597" }, paragraph: { spacing: { before: 220, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 23, bold: true, font: FONT, color: "404040" }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: numCfg },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "Project 1: Case 10 report   |   page ", size: 16, color: "888888" }),
        new TextRun({ children: [PageNumber.CURRENT], size: 16, color: "888888" })] })] }) },
    children: C,
  }],
});
Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(OUT, buf);
  console.log("wrote", OUT, buf.length, "bytes,", figNo, "figures");
});
