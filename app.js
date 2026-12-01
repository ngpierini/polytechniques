/* The pure recipe math (feed-ratio/Mn engine, stock-solution planner, and its
   ladders) lives in polymer-calc-core.js, loaded before this file, so the same
   code can run in Node, a test, or a future API. app.js only wires it to the
   DOM. */
const { computeCore, planStockSolution, STOCK_MASS_LADDER_MG, STOCK_VOL_LADDER_ML } = window.PolymerCalcCore;

/* ---------------------------------------------------------------------
   Reference reagent data. MW values (g/mol) are literature reference
   values for convenience only — verify against your reagent's COA.
   Densities (g/mL) are for the liquid near 20 °C; styrene's 0.906 is the
   PubChem (USCG) 20 °C value.
--------------------------------------------------------------------- */

const VINYL_MONOMERS = [
  { name: "Styrene", mw: 104.15, density: 0.906 },
  { name: "Methyl methacrylate (MMA)", mw: 100.12, density: 0.940 },
  { name: "Methyl acrylate (MA)", mw: 86.09, density: 0.953 },
  { name: "Ethyl acrylate (EA)", mw: 100.12, density: 0.917 },
  { name: "n-Butyl acrylate (BA)", mw: 128.17, density: 0.898 },
  { name: "n-Butyl methacrylate (BMA)", mw: 142.20, density: 0.894 },
  { name: "2-Hydroxyethyl methacrylate (HEMA)", mw: 130.14, density: 1.073 },
  { name: "2-Hydroxyethyl acrylate (HEA)", mw: 116.12, density: 1.011 },
  { name: "Glycidyl methacrylate (GMA)", mw: 142.15, density: 1.042 },
  { name: "N-Isopropylacrylamide (NIPAM)", mw: 113.16, density: null },
  { name: "Acrylamide", mw: 71.08, density: null },
  { name: "N,N-Dimethylacrylamide (DMA)", mw: 99.13, density: 0.963 },
  { name: "Acrylic acid (AA)", mw: 72.06, density: 1.051 },
  { name: "Methacrylic acid (MAA)", mw: 86.09, density: 1.015 },
  { name: "tert-Butyl acrylate (tBA)", mw: 128.17, density: 0.879 },
  { name: "tert-Butyl methacrylate (tBMA)", mw: 142.20, density: 0.875 },
  { name: "Vinyl acetate (VAc)", mw: 86.09, density: 0.934 },
  { name: "4-Vinylpyridine (4VP)", mw: 105.14, density: 0.975 },
  { name: "Acrylonitrile (AN)", mw: 53.06, density: 0.806 },
  { name: "2-(Dimethylamino)ethyl methacrylate (DMAEMA)", mw: 157.21, density: 0.933 },
  { name: "Oligo(ethylene glycol) methyl ether methacrylate (OEGMA, ~300 avg)", mw: 300, density: 1.05 },
];

const CYCLIC_MONOMERS = [
  { name: "Norbornene (NB)", mw: 94.15, density: null },
  { name: "Dicyclopentadiene (DCPD)", mw: 132.20, density: 0.979 },
  { name: "1,5-Cyclooctadiene (COD)", mw: 108.18, density: 0.880 },
  { name: "Cyclopentene", mw: 68.12, density: 0.772 },
  { name: "Cyclooctene", mw: 110.20, density: 0.848 },
];

const ATRP_INITIATORS = [
  { name: "Ethyl 2-bromoisobutyrate (EBiB)", mw: 195.05 },
  { name: "Methyl 2-bromopropionate (MBrP)", mw: 167.00 },
  { name: "Ethyl 2-bromopropionate (EBrP)", mw: 181.03 },
  { name: "Methyl 2-bromoisobutyrate (MBriB)", mw: 181.03 },
  { name: "1-Phenylethyl bromide", mw: 185.06 },
  { name: "Benzyl bromide", mw: 171.04 },
  { name: "Methyl 2-chloropropionate", mw: 122.55 },
];

const ATRP_CU_SOURCES = [
  { name: "CuBr", mw: 143.45 },
  { name: "CuCl", mw: 99.00 },
  { name: "CuBr2", mw: 223.35 },
  { name: "CuCl2", mw: 134.45 },
];

const ATRP_LIGANDS = [
  { name: "PMDETA", mw: 173.30 },
  { name: "2,2'-Bipyridine (bpy)", mw: 156.19, perCu: 2 },
  { name: "Me6TREN", mw: 230.39 },
  { name: "4,4'-Dinonyl-2,2'-bipyridine (dNbpy)", mw: 408.66, perCu: 2 },
  { name: "Tris(2-pyridylmethyl)amine (TPMA)", mw: 290.36 },
];

// z: the thiocarbonylthio class; carboxyR marks DDMAT's carboxy-tertiary R group.
// Picking a ligand sets its amount: bidentate bpy and dNbpy need 2 per Cu,
// the tri- and tetradentate amines 1. cuEq is the Cu amount the ligand is
// scaled against (per initiator on the ATRP tabs; 1.1 gives the emulsion tab's
// small ligand excess). The field stays editable.
function setLigandEq(ligSelect, ligEqEl, cuEq) {
  const L = ATRP_LIGANDS[Number(ligSelect.value)];
  if (!L || !ligEqEl) return;
  ligEqEl.value = String(Number(((L.perCu || 1) * cuEq).toPrecision(6)));
}

// The ligand is dosed per Cu, so when the user edits the Cu equivalents the
// ligand follows (bpy picked at 2 per Cu stays 2 per Cu at half the copper).
// The starting Cu is re-read on focus, because the ratio box, presets and the
// procedure reader set the field without input events.
function keepLigandRatio(cuEl, ligEl) {
  if (!cuEl || !ligEl) return;
  let prev = parseFloat(cuEl.value);
  cuEl.addEventListener("focus", () => { prev = parseFloat(cuEl.value); });
  cuEl.addEventListener("input", () => {
    const cu = parseFloat(cuEl.value), lig = parseFloat(ligEl.value);
    if (cu > 0 && prev > 0 && isFinite(lig)) ligEl.value = String(Number((lig * cu / prev).toPrecision(6)));
    if (cu > 0) prev = cu;
  });
}

const RAFT_CTAS = [
  { name: "CPADB (4-cyano-4-(phenylcarbonothioylthio)pentanoic acid)", mw: 279.37, z: "dithiobenzoate" },
  { name: "CDTPA", mw: 403.66, z: "trithiocarbonate" },
  { name: "DDMAT", mw: 364.63, z: "trithiocarbonate", carboxyR: true },
  { name: "Cumyl dithiobenzoate (CDB)", mw: 272.42, z: "dithiobenzoate" },
  { name: "CPDB (2-cyano-2-propyl benzodithioate)", mw: 221.34, z: "dithiobenzoate" },
  // The industrial MADIX xanthate (Syensqo); for vinyl esters and other less-activated monomers.
  { name: "Rhodixan A1 (O-ethyl S-(1-methoxycarbonyl)ethyl xanthate)", mw: 208.29, z: "xanthate" },
];

// Catalyst choices that undercut the recipe: a Cu(II) halide alone is the ATRP
// deactivator, and Grubbs 2nd generation and the chelated Hoveyda-Grubbs
// catalysts initiate slowly against propagation (Grubbs 1st on norbornenes and
// the 3rd-generation bispyridine catalyst behave far better).
function catalystNotes(tech, cuName, rompCatName) {
  let html = "";
  if (tech === "atrp" && /^Cu(Br|Cl)2$/.test(cuName || "")) {
    html += `<p class="guide-note calc-advice"><strong>Catalyst note:</strong> ${cuName.replace("2", "₂")} is the deactivator, so on its own it will not start a normal ATRP. Add a reducing agent (ARGET: ascorbic acid or tin(II) 2-ethylhexanoate) or a small amount of conventional radical initiator (ICAR or reverse ATRP), or use the Cu(I) halide instead.</p>`;
  }
  if (tech === "romp" && /2nd Generation|Hoveyda/.test(rompCatName || "")) {
    html += `<p class="guide-note calc-advice"><strong>Catalyst note:</strong> ${rompCatName} initiates more slowly than it propagates, so chains start at different times and Đ runs well above the ideal floor shown. The 3rd-generation bispyridine catalyst initiates fast enough to approach it.</p>`;
  }
  return html;
}

// Listed monomers a method handles badly, with the standard way round it.
// ATRP initiation has to be at least as fast as propagation: the initiator's
// C-X bond must be as active as the dormant chain end it makes. A methacrylate
// end is tertiary, so it needs a tertiary initiator; a primary benzyl bromide
// is slow for every listed monomer.
function atrpInitiatorNote(monomerName, agentName) {
  const fam = monomerFamily(monomerName);
  const a = String(agentName);
  let t = "";
  if (fam && fam.rank === 3 && !/isobutyrate/i.test(a)) t = `${a} is a ${/^benzyl/i.test(a) ? "primary" : "secondary"} halide, less active than the tertiary methacrylate chain end it makes, so initiation is slow and incomplete: M<sub>n</sub> overshoots and &#272; broadens. Use a tertiary &alpha;-bromoester such as EBiB.`;
  else if (/^benzyl bromide/i.test(a)) t = "benzyl bromide is a primary halide and initiates slowly compared with propagation, so M<sub>n</sub> overshoots and &#272; broadens. 1-Phenylethyl bromide matches styrene, and a 2-bromopropionate matches acrylates.";
  return t ? `<p class="guide-note calc-advice"><strong>Initiator note:</strong> ${t.charAt(0).toUpperCase() + t.slice(1)}</p>` : "";
}

function techniqueMonomerNote(id, monomerName) {
  const n = String(monomerName).toLowerCase();
  let t = "";
  if (id === "atrp") {
    if (/vinyl acetate/.test(n)) t = "vinyl acetate is not polymerized in a controlled way by ATRP: its dormant carbon-halogen bond is too strong to reactivate. Use RAFT with a xanthate instead.";
    else if (/^(meth)?acrylic acid/.test(n)) t = "a free carboxylic acid protonates the amine ligand and binds the copper, so a standard ATRP recipe gives poor control. The usual route is to polymerize the tert-butyl ester (tBA or tBMA) and hydrolyze it afterwards, or to use RAFT; direct ATRP of the acid has been done in water with acid-stable catalysts and electrochemical or light activation, but needs those specialist conditions.";
    else if (/acrylamide/.test(n)) t = "(meth)acrylamides are hard to control by ATRP: the amide binds the copper, and the halide chain end is lost by cyclization, so conversion stalls and the deactivator runs short. Use Me6TREN with a chloride system and some added Cu(II), or RAFT with a trithiocarbonate.";
    else if (/vinylpyridine/.test(n)) t = "4-vinylpyridine competes with the ligand for copper. Use a strongly binding ligand (TPMA or Me6TREN) and a chloride initiating system.";
  } else if (id === "romp") {
    if (/^cyclopentene/.test(n)) t = "cyclopentene has little ring strain, so its ROMP is an equilibrium: conversion levels off at the equilibrium monomer concentration instead of reaching 100%. Run concentrated and cold.";
    else if (/dicyclopentadiene/.test(n)) t = "both rings can open: the norbornene ring polymerizes first and the cyclopentene ring then crosslinks, so ROMP of DCPD normally gives a crosslinked thermoset (poly-DCPD). The target Mₙ only describes the early, linear stage.";
    else if (/cyclooctadiene|^cyclooctene/.test(n)) t = "with ring strain far below norbornene's, secondary metathesis (backbiting and chain exchange) can scramble chain lengths, so Đ drifts toward 2 as conversion rises. Stop early for narrow chains; an acyclic olefin added on purpose turns this into a chain-transfer route to telechelics.";
  }
  return t ? `<p class="guide-note calc-advice"><strong>Monomer note:</strong> ${t}</p>` : "";
}

// The agent chooser's advice, applied to the monomer and agent actually picked.
// Only the clear-cut mismatches; anything else stays with the chooser.
function raftAgentNote(monomerName, cta) {
  const fam = monomerFamily(monomerName);
  if (!fam || !cta || !cta.z) return "";
  let t = "";
  if (fam.rank === 1) {
    if (cta.z !== "xanthate") t = `a ${cta.z} inhibits vinyl ester polymerization outright: the poorly stabilized radical adds and never fragments back out. Use a xanthate (Rhodixan A1 in the list) or a dithiocarbamate.`;
  } else if (cta.z === "xanthate" && fam.fam !== "acrylamide") {
    // Chain-transfer constants of Rhodixan A1 to styrenics and acrylates are only ~1-4 (Molecules 2024, 29, 6004).
    t = `a xanthate barely controls ${/^[aeiou]/.test(fam.fam) ? "an" : "a"} ${fam.fam}: its chain-transfer constant is too low to keep chains growing together, so dispersity stays broad. Use a trithiocarbonate (DDMAT or CDTPA) or a dithiobenzoate.`;
  } else if (fam.fam === "methacrylate" && cta.carboxyR) {
    t = "DDMAT's carboxy-tertiary R group gives only partial control over methacrylates; CPDB or CDTPA, with a cyanoalkyl R group, is the better match.";
  } else if (fam.fam === "acrylate" && cta.z === "dithiobenzoate") {
    t = "dithiobenzoates retard acrylates at low temperature or high agent concentration; a trithiocarbonate (DDMAT or CDTPA) gives cleaner kinetics.";
  }
  return t ? `<p class="guide-note calc-advice"><strong>Agent match:</strong> ${t}</p>` : "";
}

/* ---------------------------------------------------------------------
   RAFT agent chooser data, distilled from Moad & Rizzardo (eds.), RAFT
   Polymerization: Methods, Synthesis and Applications (Wiley-VCH, 2022),
   ch. 3 (Postma & Skidmore), Table 3.1 and Figure 3.2, and the
   monomer-class discussions in sections 3.4-3.7.
--------------------------------------------------------------------- */
const RAFT_MONOMER_CLASSES = {
  methacrylate: {
    label: "Methacrylates (MMA, HEMA, GMA, PEGMA…)", short: "methacrylate",
    family: "Tertiary more-activated monomer (MAM)", rank: 3,
    best: "A tertiary-cyanoalkyl R group is required: 2-cyano-2-propyl benzodithioate (CPDB) or the trithiocarbonate CDTPA (4-cyano-4-[(dodecylsulfanylthiocarbonyl)sulfanyl]pentanoic acid).",
    avoid: "Any agent with a primary or secondary R group (benzyl, CH(CH₃)-based), xanthates, and N,N-dialkyl dithiocarbamates give little or no control.",
    caveats: "Carboxy-tertiary R groups (DDMAT type) give only partial control over methacrylates; prefer the cyanoalkyl-R agents. Dithiobenzoates are the most hydrolysis-prone class in aqueous or protic media.",
    conditions: "Solution polymerization at 60–90 °C with an azo initiator is typical.",
  },
  methacrylamide: {
    label: "Methacrylamides (HPMA…)", short: "methacrylamide",
    family: "Tertiary more-activated monomer (MAM)", rank: 3,
    best: "Same requirement as methacrylates: tertiary-cyanoalkyl R agents such as CPDB or CDTPA; fewer agents rate as excellent here than for methacrylates.",
    avoid: "Secondary-R agents, xanthates, and dialkyl dithiocarbamates.",
    caveats: "Aqueous work favors the acid-functional agents (the trithiocarbonate CDTPA or the dithiobenzoate CPADB) with a water-soluble azo initiator (ACVA).",
    conditions: "Water or water/alcohol at 60–70 °C with ACVA is common.",
  },
  acrylate: {
    label: "Acrylates (MA, BA, tBA, PEGA…)", short: "acrylate",
    family: "Secondary more-activated monomer (MAM)", rank: 2,
    best: "Trithiocarbonates give the best control: DDMAT, DoPAT (2-(dodecylthiocarbonothioylthio)propanoic acid), or CDTPA. Dithiobenzoates also work.",
    avoid: "Xanthates and N,N-dialkyl dithiocarbamates.",
    caveats: "Dithiobenzoates cause retardation or inhibition with acrylates at low temperature or high agent concentration; keep temperatures up or switch to a trithiocarbonate.",
    conditions: "Solution at 60–70 °C with AIBN is typical.",
  },
  acrylamide: {
    label: "Acrylamides (DMA, NIPAM, acrylamide…)", short: "acrylamide",
    family: "Secondary more-activated monomer (MAM)", rank: 2,
    best: "Trithiocarbonates (CDTPA, DDMAT, DoPAT) or CPDB; acid-functional agents dissolve well in the aqueous media these monomers favor.",
    avoid: "Xanthates and dialkyl dithiocarbamates.",
    caveats: "In water, thiocarbonylthio groups hydrolyze slowly (dithiobenzoates fastest); avoid prolonged heating after conversion plateaus, and avoid primary-amine-containing media entirely (aminolysis kills the chain end).",
    conditions: "Water or dioxane at 60–70 °C with ACVA or AIBN.",
  },
  styrenic: {
    label: "Styrenics (styrene, 4-methylstyrene…)", short: "styrenic",
    family: "Secondary more-activated monomer (MAM)", rank: 2,
    best: "The widest tolerance of any family: dithiobenzoates (CDB, CPDB) and trithiocarbonates (DDMAT, DoPAT, dibenzyl trithiocarbonate for telechelics) all rate excellent.",
    avoid: "Xanthates and N,N-dialkyl dithiocarbamates.",
    caveats: "Styrene self-initiates above ~100 °C, so bulk thermal polymerization at 100–110 °C needs no added initiator. RAFT emulsion polymerization of styrene fails with simple ab-initio recipes; use an amphiphilic macro-CTA or feed strategy.",
    conditions: "Bulk at 100–110 °C (thermal), or 60–80 °C with AIBN.",
  },
  vinylester: {
    label: "Vinyl esters (vinyl acetate, vinyl benzoate…)", short: "vinyl ester",
    family: "Less-activated monomer (LAM)", rank: 1,
    best: "Xanthates (O-ethyl xanthates such as Rhodixan A1) or N,N-dialkyl dithiocarbamates (e.g. cyanomethyl methyl(phenyl) dithiocarbamate).",
    avoid: "Dithiobenzoates and trithiocarbonates inhibit vinyl ester polymerization outright; the poorly stabilized propagating radical adds to them and never fragments back out.",
    caveats: "The reactive chain end also makes vinyl esters prone to head-to-head additions, which leave a poorly stabilized primary-radical chain end; expect somewhat broader dispersities than MAM systems.",
    conditions: "Bulk or ethyl acetate solution at 60 °C with AIBN.",
  },
  vinylamide: {
    label: "Vinyl amides (NVP, NVC, N-vinylcaprolactam…)", short: "vinyl amide",
    family: "Less-activated monomer (LAM)", rank: 1,
    best: "Xanthates or dithiocarbamates, the same classes as vinyl esters.",
    avoid: "Dithiobenzoates and trithiocarbonates (inhibition).",
    caveats: "An NVP-terminal chain end hydrolyzes readily in water; aqueous NVP polymerizations work best at ambient temperature with redox initiation instead of hot azo initiators.",
    conditions: "Solution (dioxane, ethyl acetate) at 60 °C with AIBN, or ambient/redox in water.",
  },
};

function raftChooserAdvice(monoKey, blockKey) {
  const mono = RAFT_MONOMER_CLASSES[monoKey];
  if (!mono) return "";
  let html = `
    <div class="stat" style="margin-top:10px;"><div class="label">Monomer family</div>
      <div style="font-size:var(--fs-sm);">${mono.family}</div></div>
    <p class="guide-note"><strong>Use:</strong> ${mono.best}</p>
    <p class="guide-note"><strong>Avoid:</strong> ${mono.avoid}</p>
    <p class="guide-note"><strong>Watch out:</strong> ${mono.caveats}</p>
    <p class="guide-note"><strong>Typical conditions:</strong> ${mono.conditions}</p>`;
  const block = RAFT_MONOMER_CLASSES[blockKey];
  if (block) {
    if (mono.rank >= 2 && block.rank === 1) {
      html += `<p class="guide-note"><strong>Block order (${mono.label.split(" (")[0]} → ${block.label.split(" (")[0]}):</strong> crossing from a MAM to a LAM defeats every conventional agent: a LAM-capable agent loses control of the MAM and vice versa. Use a switchable N-(4-pyridinyl)-N-methyl dithiocarbamate: polymerize the MAM block first with the agent protonated (add a strong acid such as TsOH), then neutralize and grow the LAM block. The MAM block must come first regardless.</p>`;
    } else if (mono.rank === 1 && block.rank >= 2) {
      html += `<p class="guide-note"><strong>Block order warning:</strong> a LAM-first sequence into a MAM does not work: the LAM macro-CTA has a very low transfer constant in MAM polymerization. Make the MAM block first (with a switchable dithiocarbamate if you need control over both).</p>`;
    } else if (mono.rank < block.rank) {
      html += `<p class="guide-note"><strong>Block order warning:</strong> grow the ${block.short} block <em>first</em>. ${/^[aeiou]/i.test(mono.short) ? "An" : "A"} ${mono.short}-terminal chain is a poor homolytic leaving group against a ${block.short} propagating radical, so chain extension in your stated order gives slow, incomplete reinitiation and a dead-chain shoulder. The general rule: the block whose propagating radical is the better leaving group (methacrylates > acrylates/styrenics > vinyl esters/amides) goes first.</p>`;
    } else {
      html += `<p class="guide-note"><strong>Block order:</strong> this pairing works in the order stated${mono.rank > block.rank ? " (your first block's propagating radical is the better leaving group, which is exactly what a macro-CTA needs)" : ", and either order is workable since the two families have comparable leaving-group ability. Pick an agent rated excellent for both"}.</p>`;
    }
  }
  html += `<p class="guide-note" style="font-size:var(--fs-xs);">Guidance distilled from Moad &amp; Rizzardo (eds.), <em>RAFT Polymerization</em> (Wiley-VCH, 2022), ch. 3, Table 3.1/Fig. 3.2. Classic agents (dithiobenzoates, the common trithiocarbonates, simple xanthates) are off-patent; some newer switchable agents remain under CSIRO licence for commercial use.</p>`;
  return html;
}

// t10: 10-hour half-life temperature, deg C (FUJIFILM Wako catalog: AIBN and
// V-70 in toluene, V-501 and V-50 in water; BPO: Nouryon Perkadox L-W75 data
// sheet, chlorobenzene, Ea 122.35 kJ/mol). temp: a typical working range
// where no supplier t10 was checked. end: what one initiator leaves on the
// chain (FRP and macroinitiator-free block Mn); an azo compound loses N2
// (28.01) on decomposing, so its two fragments weigh MW - 28.01.
const RADICAL_INITIATORS = [
  { name: "AIBN", mw: 164.21, t10: 65, ea: 132.4, end: 136.20 },
  { name: "ACVA (V-501, 4,4'-azobis(4-cyanovaleric acid))", mw: 280.28, t10: 69, ea: 134.0, end: 252.27 },
  { name: "Benzoyl peroxide (BPO)", mw: 242.23, t10: 71, ea: 122.35 },
  { name: "V-70", mw: 308.42, t10: 30, ea: 109.2, end: 280.41 },
  { name: "Potassium persulfate (KPS)", mw: 270.32, temp: "60&ndash;80&nbsp;&deg;C in water" },
  { name: "Ammonium persulfate (APS)", mw: 228.20, temp: "60&ndash;80&nbsp;&deg;C in water" },
  { name: "V-50", mw: 271.19, t10: 56, ea: 123.4, end: 243.18 },
];

// Fraction of RAFT chains still carrying the CTA end group (Moad; Perrier,
// Macromolecules 2017, 50, 7433): L = [CTA]0 / ([CTA]0 + 2f[I]0(1 - e^-kd t)(1 - fc/2)),
// taken at f = 0.5 and fc = 0 (all disproportionation), so it is the cautious
// end. kd comes from the 10-hour half-life temperature and the activation
// energy (Arrhenius through that one anchored point).
function raftLivingFraction(ini, tC, hours, ctaPerInit) {
  if (!ini || ini.ea == null || ini.t10 == null || !isFinite(tC) || !(hours >= 0) || !(ctaPerInit > 0)) return null;
  const kd = Math.LN2 / 36000 * Math.exp(ini.ea * 1000 / 8.314 * (1 / (ini.t10 + 273.15) - 1 / (tC + 273.15)));
  const spent = 1 - Math.exp(-kd * hours * 3600);
  return { living: 1 / (1 + 2 * 0.5 * spent / ctaPerInit), spent };
}

// An initiator badly matched to the temperature, by the same t10/Ea model:
// spent within the first tenth of the run (conversion stalls), or under 10%
// decomposed over it (the run crawls). Empty when matched or unknown.
function initiatorRateNote(ini, name, tC, hours, spent) {
  if (!ini || ini.t10 == null || ini.ea == null || !isFinite(tC) || !(hours > 0) || !isFinite(spent)) return "";
  const halfH = 10 * Math.exp(ini.ea * 1000 / 8.314 * (1 / (tC + 273.15) - 1 / (ini.t10 + 273.15)));
  const t = halfH < 1 ? `${fmtNum(+(halfH * 60).toPrecision(2))} min` : `${fmtNum(+halfH.toPrecision(2))} h`;
  const at = `${fmtNum(tC)}&nbsp;&deg;C`, t10 = `${ini.t10}&nbsp;&deg;C`;
  const p = (x) => `<p class="guide-note calc-advice" style="grid-column:1/-1;"><strong>Initiator note:</strong> ${x}</p>`;
  if (halfH < hours / 10) return p(`${name} has a half-life of about ${t} at ${at}, so it is spent early in the run: radical generation stops and conversion stalls with monomer left. Run nearer its 10-hour half-life temperature (${t10}).`);
  if (spent < 0.1) return p(`${name} barely decomposes at ${at} (${(spent * 100).toFixed(1)}% in ${fmtNum(hours)} h; half-life about ${t}), so the polymerization will be very slow. Heat toward its 10-hour half-life temperature (${t10}).`);
  return "";
}

// The heating instruction for the initiator actually chosen. V-70 at AIBN's
// 60-70 deg C would be spent in minutes; a custom initiator gets the general rule.
function initiatorTempPhrase(ini) {
  if (ini && ini.t10 != null) return `about ${ini.t10}&ndash;${ini.t10 + 10}&nbsp;&deg;C (its 10-hour half-life temperature is ${ini.t10}&nbsp;&deg;C)`;
  if (ini && ini.temp) return `${ini.temp}, a typical range`;
  return "a temperature where your initiator's half-life is several hours";
}

/* PET-RAFT photocatalysts. Loadings are in ppm (molar) versus monomer;
   organic dyes typically run 10 to 100 ppm, Ir/Ru complexes 1 to 5 ppm
   (Xu, Shanmugam, Duong, Boyer, Polym. Chem. 2015, 6, 5615). Each entry
   carries the light source it responds to for the generated procedure. */
const PET_PHOTOCATALYSTS = [
  { name: "Eosin Y, free acid", mw: 647.89, ppm: 50, light: "green (~530 nm) or blue LED" },
  { name: "Fluorescein", mw: 332.31, ppm: 50, light: "blue (~460 nm) LED" },
  { name: "Ru(bpy)₃Cl₂·6H₂O", mw: 748.62, ppm: 5, light: "blue (~460 nm) LED" },
  { name: "fac-Ir(ppy)₃", mw: 654.78, ppm: 2, light: "blue (~435 nm) LED" },
  { name: "Zinc tetraphenylporphyrin (ZnTPP)", mw: 678.12, ppm: 100, light: "red (~635 nm) LED" },
  // Appended, not placed beside the free acid: saved recipes store the list index.
  { name: "Eosin Y, disodium salt", mw: 691.85, ppm: 50, light: "green (~530 nm) or blue LED" },
];

// `end` is the mass the catalyst leaves on the chain, not the catalyst: its
// alkylidene starts the chain and an ethyl vinyl ether quench caps the other end
// with =CH2, while the Ru centre and its ligands leave. Benzylidene catalysts:
// PhCH= (C7H6, 90.125) + =CH2 (14.027) = 104.15. Hoveyda-Grubbs:
// 2-iPrO-C6H4-CH= (C10H12O, 148.205) + =CH2 = 162.23. Counting the whole
// catalyst instead added ~720 g/mol to every Grubbs-1 Mn and cost ~4% of DP.
const ROMP_CATALYSTS = [
  { name: "Grubbs 1st Generation", mw: 822.96, end: 104.15 },
  { name: "Grubbs 2nd Generation", mw: 848.97, end: 104.15 },
  { name: "Grubbs 3rd Generation (bispyridine)", mw: 726.76, end: 104.15 },
  { name: "Hoveyda-Grubbs 1st Generation", mw: 600.61, end: 162.23 },
  { name: "Hoveyda-Grubbs 2nd Generation", mw: 626.61, end: 162.23 },
];

// End-group mass for the Mn relation: the listed agent's `end` where it has one
// (ROMP catalysts), else the agent's own MW. A custom agent or a macroinitiator
// keeps its MW, as before.
function endGroupMass(cfg, selectEl, mwX, macroMode) {
  if (macroMode || !selectEl) return mwX;
  const item = cfg.agents[Number(selectEl.value)];
  return item && item.end > 0 ? item.end : mwX;
}

/* ---------------------------------------------------------------------
   Tab configuration
--------------------------------------------------------------------- */

const TYPES = [
  {
    id: "atrp",
    label: "ATRP",
    full: "Atom transfer radical polymerization",
    monomers: VINYL_MONOMERS,
    monomerLabel: "Monomer",
    agentLabel: "Initiator (R–X)",
    agents: ATRP_INITIATORS,
    secondary: "atrp",
    macroTerm: "macroinitiator",
    typicalDj: "1.05 to 1.30",
    dispersityNote: "Well controlled ATRP with fast, reversible deactivation. Runs broader with low catalyst loading, high conversion, or termination.",
    assumptions: [
      "Theoretical Mₙ = ([M]₀/[I]₀) × conversion × MW(monomer) + MW(initiator), assuming one growing chain per initiator molecule and 100% initiator efficiency.",
      "Actual Mₙ will run higher than theoretical if initiator efficiency is below 1, or if termination/transfer occurs.",
      "Catalyst (Cu source) and ligand amounts are calculated as user set molar equivalents relative to the initiator/chain. Adjust these for ARGET/ICAR/SARA ATRP, which typically use substoichiometric Cu, often at ppm levels versus monomer.",
      "Oxygen consumes the Cu(I) activator before it consumes your chains, so the regeneration variants tolerate some air in a sealed vessel at the cost of an inhibition period. That is not the same as an open flask; see the oxygen tolerance section of the air-free guide.",
      "For block copolymers, chain extending from a macroinitiator uses its Mₙ in place of the small molecule initiator's MW, assuming quantitative retention of the halide chain end. Use the Block copolymer tab to design multiblock sequences.",
    ],
  },
  {
    id: "raft",
    label: "RAFT",
    full: "Reversible addition–fragmentation chain-transfer polymerization",
    monomers: VINYL_MONOMERS,
    monomerLabel: "Monomer",
    agentLabel: "Chain transfer agent (CTA)",
    agents: RAFT_CTAS,
    secondary: "raft",
    macroTerm: "macro CTA",
    typicalDj: "1.05 to 1.30",
    dispersityNote: "Depends heavily on the CTA's transfer constant for your monomer. A poorly matched CTA/monomer pair can give Đ well above 1.5.",
    assumptions: [
      "Theoretical Mₙ = ([M]₀/[CTA]₀) × conversion × MW(monomer) + MW(CTA), assuming every chain is initiated by a CTA molecule (high CTA efficiency, minimal initiator-derived chains).",
      "The radical initiator should be present at a low fraction of the CTA (commonly [CTA]/[initiator] ≈ 5 to 10) to keep the fraction of dead, initiator-derived chains small.",
      "Higher [initiator]/[CTA] ratios or long reaction times increase the proportion of chains not bearing a CTA end group.",
      "For block copolymers, chain extending from a macro CTA uses its Mₙ in place of the small molecule CTA's MW, assuming quantitative retention of the thiocarbonylthio chain end. Use the Block copolymer tab to design multiblock sequences.",
      "In PET-RAFT mode the photocatalyst is dosed in molar ppm versus monomer and is not consumed; chain count still equals CTA moles, and the Mₙ math is unchanged. With no azo initiator there are essentially no initiator-derived chains.",
    ],
  },
  {
    id: "romp",
    label: "ROMP",
    full: "Ring-opening metathesis polymerization",
    monomers: CYCLIC_MONOMERS,
    monomerLabel: "Cyclic olefin monomer",
    agentLabel: "Catalyst",
    agents: ROMP_CATALYSTS,
    secondary: "romp",
    macroTerm: "macroinitiator",
    typicalDj: "1.05 to 1.20",
    dispersityNote: "Narrowest with fast initiating catalysts (Grubbs 3rd gen) where initiation outpaces propagation. Slow initiating catalysts broaden this.",
    assumptions: [
      "Theoretical Mₙ = ([M]₀/[cat]₀) × conversion × MW(monomer) + MW(end groups). The catalyst is not in the chain: its alkylidene starts it and an ethyl vinyl ether quench caps the other end with =CH₂, so the end groups weigh 104.15 g/mol for the benzylidene Grubbs catalysts and 162.23 g/mol for Hoveyda-Grubbs. A custom catalyst falls back to its own MW; correct it if you know the alkylidene.",
      "Assumes fast, quantitative initiation relative to propagation (living ROMP behavior), one chain per catalyst molecule, and negligible chain transfer.",
      "Catalyst loading is commonly reported in mol% relative to monomer, equal to 100 / target DP.",
      "Chain extending from a preformed macroinitiator (an isolated living chain end) is uncommon for ROMP. Most ROMP block copolymers are made by sequential monomer addition to the same living catalyst without isolating an intermediate. The Block copolymer tab models that sequential addition case directly.",
      "Catalyst death, not radical termination, is the practical limit in ROMP, and it is worst under the monomer-starved conditions at the end of a block. Expect clean diblocks but increasing difficulty at triblock and beyond; adding the next monomer before the previous block is fully starved helps.",
    ],
  },
  {
    id: "frp",
    label: "FRP",
    full: "Free-radical polymerization",
    monomers: VINYL_MONOMERS,
    monomerLabel: "Monomer",
    agentLabel: "Initiator",
    agents: RADICAL_INITIATORS,
    secondary: "frp",
    macroTerm: "macroinitiator",
    typicalDj: "1.5 to 2.5+",
    dispersityNote: "No dormant/active equilibrium limits chain growth, so Đ approaches 1.5 (combination termination) to 2.0+ (disproportionation/transfer dominated), sometimes much higher.",
    assumptions: [
      "Free-radical polymerization is not a living/controlled process: the true number average degree of polymerization depends on kinetics (k<sub>p</sub>, k<sub>t</sub>, initiator decomposition rate, temperature, chain transfer), not simply on the monomer/initiator feed ratio.",
      "This calculator gives a simplified theoretical estimate only, treating the feed ratio the same way as a controlled polymerization (one chain per initiator molecule at the stated conversion). Real Mₙ in FRP is usually set by the kinetic chain length and can differ substantially from this estimate.",
      "Use this as a rough starting point recipe, not a predictive model. Verify Mₙ experimentally (e.g. by GPC/SEC).",
      "True macroinitiator based block synthesis (e.g. polymeric azo or peroxide initiators) is possible in FRP but inefficient and nonquantitative; treat any macroinitiator based estimate here as a rough approximation only.",
    ],
  },
];

/* ---------------------------------------------------------------------
   Predicted dispersity (ideal floor)
--------------------------------------------------------------------- */

// Ideal-model dispersity for the controlled mechanisms, matching the Đ
// predictor page: Đ = 1 + 1/DPn + C·(2/p − 1), with DPn = ratio × conversion.
// C is a representative well-matched exchange coefficient per mechanism
// (RAFT Cex ≈ 30; ATRP with ample deactivator; ROMP fast-initiating ≈ living).
// This is a lower bound: real Đ runs higher (termination, slow initiation,
// transfer), which is why the tile is labelled an ideal floor and links to the
// full predictor. FRP is not a living process, so it has no entry and keeps its
// literature range instead. DISP_MECH maps each tab to the predictor's own
// mechanism keys (ROMP has no controlled-radical analog, so it maps to ideal).
const DISP_C = { atrp: 1e-4, raft: 1 / 30, romp: 0 };
const DISP_MECH = { atrp: "atrp", raft: "raft", romp: "ideal" };

function predictDispersityFloor(id, R, conv) {
  if (!(R > 0) || !(conv > 0) || !(id in DISP_C)) return null;
  const dpn = R * conv;
  if (!(dpn > 0)) return null;
  return 1 + 1 / dpn + DISP_C[id] * (2 / conv - 1);
}

/* ---------------------------------------------------------------------
   Formatting helpers
--------------------------------------------------------------------- */

// Every advice note showing in a panel, read at copy time so a note added
// anywhere in the results (the stock-solution card's Cu(I) note) is not missed.
const panelAdvice = (panelId) => [...document.querySelectorAll(`#panel-${panelId} .calc-advice`)]
  .filter((n) => n.getClientRects().length > 0).map((n) => n.outerHTML).join("");

// Copy a recipe and say whether it worked. The Clipboard API is missing on
// older browsers and can refuse the write; a hidden textarea and execCommand
// still copy there (as nav.js does for "Copy results").
// Show a short result on a button ("Copied!", "Saved ✓"), then its label again. Live only while the
// result shows, so a screen reader says the result but not the label coming back.
function flashButton(btn, msg, ms = 1400) {
  const label = btn.dataset.label || (btn.dataset.label = btn.textContent);
  clearTimeout(btn._flashTimer);
  btn.setAttribute("aria-live", "polite"); btn.textContent = msg;
  btn._flashTimer = setTimeout(() => { btn.removeAttribute("aria-live"); btn.textContent = label; }, ms);
}

// Scripted scrolls honour reduced motion. "instant", not "auto": auto defers to the site-wide
// html { scroll-behavior: smooth }.
const scrollMotion = () => (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth");

function copyWithFeedback(btn, text) {
  const flash = (msg) => flashButton(btn, msg);
  const legacy = () => {
    const ta = document.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { /* unsupported */ }
    ta.remove();
    flash(ok ? "Copied!" : "Copy failed");
  };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(() => flash("Copied!"), legacy);
  else legacy();
}

// The warning notes as plain lines for a copied recipe, so a pasted recipe for a
// combination that will not work still says so.
function adviceText(notesHTML) {
  if (!notesHTML) return "";
  const box = document.createElement("div");
  box.innerHTML = notesHTML;
  const lines = [...box.querySelectorAll("p")].map((p) => p.textContent.trim()).filter(Boolean);
  return lines.length ? "\n\n" + lines.join("\n") : "";
}

// Break points for long reagent names in the narrow recipe columns. A name
// breaks only where its punctuation allows, and there is none after ")", so
// "...(phenylcarbonothioylthio)pentanoic acid" split as "...pe / ntanoic"; <wbr>
// adds that break without entering copied text. Plus a soft hyphen at common
// name-part joins, so
// "2-bromoisobutyrate" wraps as "bromo-isobutyrate" rather than at an
// arbitrary letter (the browser may have no hyphenation dictionary).
const NAME_PARTS = /(?<=[a-z]{3})(?=bromo|chloro|iso|butyr|propion|carbon|thio|sulfanyl|phenyl|dodecyl|pyridyl|cyano|amino)/g;
// A typed reagent name can arrive from a share link (#r=) and is written into recipe tables, steps
// and notes as HTML. Reagent names never need these characters, so drop them at the one source.
const safeName = (s) => String(s).replace(/[<>"'`]/g, "").trim();
const nameBreaks = (s) => String(s).replace(/\)(?=[A-Za-z])/g, ")<wbr>").replace(NAME_PARTS, "\u00ad");

function fmtNum(num, sig = 4) {
  if (num === null || num === undefined || !isFinite(num)) return "n/a";
  if (num === 0) return "0";
  const abs = Math.abs(num);
  // Plain digits up to 10⁹, so an ultra-high Mn reads 2000000 rather than 2.000e+6
  // (and the kg/mol toggle, which parses the tile text, still reads it).
  // Outside that range, 1.000 × 10⁻⁶ as emFmt writes it, not "1.000e-6": Unicode
  // superscripts, so Copy results still reads it right as plain text.
  if (abs < 1e-4 || abs >= 1e9) {
    const [m, e] = num.toExponential(3).split("e");
    const sup = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };
    return m + " × 10" + String(Number(e)).replace(/[-0-9]/g, (c) => sup[c]);
  }
  const magnitude = Math.floor(Math.log10(abs));
  const decimals = Math.max(sig - magnitude - 1, 0);
  let rounded = Number(num.toFixed(Math.min(decimals, 10)));
  return rounded.toString();
}

// Thresholds compare a 9-digit rounding, so 1 g that comes back from
// moles x MW as 0.9999999999 g still reads "1 g", not "1000 mg".
const unitAbs = (x) => +Math.abs(x).toPrecision(9);
function chooseMolUnit(mol) {
  const abs = unitAbs(mol);
  if (abs >= 1) return { v: mol, u: "mol" };
  if (abs >= 1e-3) return { v: mol * 1e3, u: "mmol" };
  // Below a micromole the next unit down, not "2.000e-5 µmol".
  if (abs >= 1e-6 || abs === 0) return { v: mol * 1e6, u: "µmol" };
  if (abs >= 1e-9) return { v: mol * 1e9, u: "nmol" };
  return { v: mol * 1e12, u: "pmol" };
}
function chooseMassUnit(g) {
  const abs = unitAbs(g);
  if (abs >= 1) return { v: g, u: "g" };
  if (abs >= 1e-3) return { v: g * 1e3, u: "mg" };
  if (abs >= 1e-6 || abs === 0) return { v: g * 1e6, u: "µg" };
  return { v: g * 1e9, u: "ng" };
}
function chooseVolUnit(mL) {
  const abs = unitAbs(mL);
  if (abs >= 1000) return { v: mL / 1000, u: "L" };
  // Under 0.1 mL is a microsyringe volume, read in microlitres.
  if (abs < 0.1 && abs > 0) return { v: mL * 1000, u: "µL" };
  return { v: mL, u: "mL" };
}
// A no-break space keeps "143.4 mg" on one line in a narrow stat; it is a
// character, not &nbsp;, because these also feed the plain-text recipe copy.
function fmtMol(mol) { const u = chooseMolUnit(mol); return `${fmtNum(u.v)}\u00a0${u.u}`; }
function fmtMass(g) { const u = chooseMassUnit(g); return `${fmtNum(u.v)}\u00a0${u.u}`; }
function fmtVol(mL) { const u = chooseVolUnit(mL); return `${fmtNum(u.v)}\u00a0${u.u}`; }

/* Molecular weight display units: g/mol (as computed) or kg/mol.
   Display-layer only - every calculation stays in g/mol. Stats keep their
   original g/mol text in data attributes so the toggle can flip both ways,
   and a MutationObserver reapplies the preference after every recalc
   re-render. Writes are guarded by value comparison so identical rewrites
   don't retrigger the observer. */
const MW_UNIT_KEY = "polytechniques_mw_unit";
function mwUnitPref() {
  try { return localStorage.getItem(MW_UNIT_KEY) === "kg" ? "kg" : "g"; } catch (e) { return "g"; }
}
// A figure and its unit stay on one line ("25.03 g", "80–100 °C"): split by a
// wrap they read as two values. Applied to every node the calculator renders.
const glueUnitText = (s) => s.replace(/([\d⁰¹²³⁴⁵⁶⁷⁸⁹]) (?=(?:s⁻¹|[µμm]?g|kg|[µμm]?L|[µμm]?mol|meq|eq|h|min|K|nm|[µμ]m|mm|cm|k?Da|kJ|ppm|rpm|wt|°C|%)(?![\w]))/g, "$1\u00a0").replace(/(^|\S) = (?=[\d−-])/g, "$1\u00a0=\u00a0").replace(/(\d) × (?=10)/g, "$1\u00a0×\u00a0");
function glueUnits(node) {
  if (node.nodeType === 3) {
    const glued = glueUnitText(node.data);
    if (glued !== node.data) node.data = glued;
  } else if (node.nodeType === 1 && !node.closest("textarea, script, style")) {
    const walk = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    for (let n; (n = walk.nextNode());) glueUnits(n);
  }
}
function applyMwUnitDisplay() {
  const pref = mwUnitPref();
  document.querySelectorAll("#app .stat").forEach((stat) => {
    const sub = stat.querySelector(".sub");
    const val = stat.querySelector(".value");
    if (!sub || !val) return;
    const origSub = sub.dataset.origSub || sub.textContent;
    if (!/^g\/mol/.test(origSub)) return;
    if (!sub.dataset.origSub) {
      sub.dataset.origSub = origSub;
      val.dataset.origVal = val.textContent;
    }
    let targetVal;
    if (pref === "kg") {
      const n = parseFloat(val.dataset.origVal);
      // parseFloat reads "2.11 × 10⁴" as 2.11; leave scientific notation alone.
      if (!isFinite(n) || /×/.test(val.dataset.origVal)) return;
      targetVal = fmtNum(n / 1000);
    } else {
      targetVal = val.dataset.origVal;
    }
    if (val.textContent !== targetVal) val.textContent = targetVal;
    // Swap only the leading unit, in the first text node, so a link later in
    // the sub line survives the toggle.
    const unitNode = sub.firstChild;
    if (unitNode && unitNode.nodeType === 3) {
      const swapped = unitNode.data.replace(/^k?g\/mol/, pref === "kg" ? "kg/mol" : "g/mol");
      if (swapped !== unitNode.data) unitNode.data = swapped;
    }
  });
  // Mₙ table cells (block copolymer stages, step-growth ladder) and inline
  // "Mₙ ≈" figures carry their g/mol value in data-mn. A cell's column
  // heading names the unit; an inline figure (data-mn-unit) carries its own.
  document.querySelectorAll("#app [data-mn]").forEach((td) => {
    if (!td.dataset.origVal) td.dataset.origVal = td.textContent;
    const v = pref === "kg" && isFinite(+td.dataset.mn) ? fmtNum(+td.dataset.mn / 1000) +("mnUnit" in td.dataset ? "\u00a0kg/mol" : "") : td.dataset.origVal;
    if (td.textContent !== v) td.textContent = v;
    // nav.js copies the heading into data-label for the stacked phone layout.
    const label = td.dataset.label && td.dataset.label.replace(/\(k?g\/mol\)/, pref === "kg" ? "(kg/mol)" : "(g/mol)");
    if (label && label !== td.dataset.label) td.dataset.label = label;
  });
  document.querySelectorAll("#app th").forEach((th) => {
    if (!/Mₙ[^()]*\(k?g\/mol\)/.test(th.textContent)) return;
    const v = th.textContent.replace(/\(k?g\/mol\)/, pref === "kg" ? "(kg/mol)" : "(g/mol)");
    if (th.textContent !== v) th.textContent = v;
  });
  // The phone summary bar copied the numbers before this pass ran.
  summaryBar.refresh();
}
function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s || "";
  return d.innerHTML;
}

/* ---------------------------------------------------------------------
   DOM building
--------------------------------------------------------------------- */

function optionsHTML(list, selectedIdx = 0) {
  return list
    .map((item, i) => `<option value="${i}" ${i === selectedIdx ? "selected" : ""}>${item.name}</option>`)
    .join("") + `<option value="custom">Custom…</option>`;
}

function panelTemplate(cfg) {
  const id = cfg.id;

  let secondaryHTML = "";
  if (cfg.secondary === "atrp") {
    secondaryHTML = `
      <div class="card">
        <h3>Catalyst system (relative to initiator)</h3>
        <label class="checkbox-row">
          <input type="checkbox" id="${id}-cat-enable" checked>
          Include catalyst &amp; ligand in recipe
        </label>
        <div id="${id}-cat-fields" class="subsection">
          <div class="grid">
            <div class="field field-wide">
              <label>Cu source</label>
              <select id="${id}-cat-select">${optionsHTML(ATRP_CU_SOURCES)}</select>
            </div>
            <div class="field">
              <label>Cu source MW (g/mol)</label>
              <input type="number" id="${id}-cat-mw" value="${ATRP_CU_SOURCES[0].mw}" step="any">
            </div>
            <div class="field">
              <label>Cu equivalents (per initiator)</label>
              <input type="number" id="${id}-cat-eq" value="1" step="any" min="0">
            </div>
          </div>
          <div class="grid" style="margin-top:12px;">
            <div class="field field-wide">
              <label>Ligand</label>
              <select id="${id}-lig-select">${optionsHTML(ATRP_LIGANDS)}</select>
            </div>
            <div class="field">
              <label>Ligand MW (g/mol)</label>
              <input type="number" id="${id}-lig-mw" value="${ATRP_LIGANDS[0].mw}" step="any">
            </div>
            <div class="field">
              <label>Ligand equivalents (per initiator)</label>
              <input type="number" id="${id}-lig-eq" value="1" step="any" min="0">
              <span class="hint">1 per Cu for PMDETA, Me<sub>6</sub>TREN and TPMA; 2 per Cu for bpy and dNbpy. Set when you pick a ligand.</span>
            </div>
          </div>
        </div>
      </div>`;
  } else if (cfg.secondary === "raft") {
    secondaryHTML = `
      <div class="card">
        <h3>Radical source</h3>
        <label class="checkbox-row">
          <input type="checkbox" id="${id}-pet-toggle">
          PET-RAFT: visible light photocatalyst instead of a thermal initiator
        </label>
        <div id="${id}-thermal-wrap">
          <label class="checkbox-row">
            <input type="checkbox" id="${id}-cat-enable" checked>
            Include a radical initiator in recipe
          </label>
          <div id="${id}-cat-fields" class="subsection">
            <div class="grid">
              <div class="field field-wide">
                <label>Initiator</label>
                <select id="${id}-cat-select">${optionsHTML(RADICAL_INITIATORS)}</select>
              </div>
              <div class="field">
                <label>Initiator MW (g/mol)</label>
                <input type="number" id="${id}-cat-mw" value="${RADICAL_INITIATORS[0].mw}" step="any">
              </div>
              <div class="field">
                <label>[CTA] : [Initiator] ratio</label>
                <input type="number" id="${id}-cat-ratio" value="5" step="any" min="0.01">
                <span class="hint">Typically 5 to 10</span>
              </div>
              <div class="field">
                <label>Reaction temperature (&deg;C)</label>
                <input type="number" id="${id}-cat-temp" value="70" step="any">
              </div>
              <div class="field">
                <label>Reaction time (h)</label>
                <input type="number" id="${id}-cat-time" value="8" step="any" min="0">
              </div>
            </div>
          </div>
        </div>
        <div id="${id}-pet-fields" class="subsection" style="display:none;">
          <div class="grid">
            <div class="field field-wide">
              <label>Photocatalyst</label>
              <select id="${id}-pet-select">${optionsHTML(PET_PHOTOCATALYSTS)}</select>
            </div>
            <div class="field">
              <label>Photocatalyst MW (g/mol)</label>
              <input type="number" id="${id}-pet-mw" value="${PET_PHOTOCATALYSTS[0].mw}" step="any">
            </div>
            <div class="field">
              <label>Loading (ppm vs monomer, molar)</label>
              <input type="number" id="${id}-pet-ppm" value="${PET_PHOTOCATALYSTS[0].ppm}" step="any" min="0.01">
              <span class="hint">Organic dyes 10 to 100 ppm; Ir/Ru complexes 1 to 5 ppm</span>
            </div>
          </div>
        </div>
      </div>`;
  }

  return `
    <div class="panel-head">
      <div>
        <h2>${cfg.label}</h2>
        <p>${cfg.full}</p>
      </div>
      <button type="button" class="copy-btn print-btn" onclick="window.print()">Print recipe</button>
    </div>

    ${presetBarHTML(id)}

    <div class="calc-inputs">
    <!-- Hidden until /api/recipe is fixed. The endpoint 502s at the edge on
         every deploy while /api/ask, /api/health and /api/recognize all respond,
         and the cause is not visible from the client - see the commit history.
         The client half is finished and tested; remove the hidden attribute to
         turn it back on once the Function loads. A button that always fails is
         worse than no button. -->
    <div class="card" id="${id}-paste-card" hidden>
      <h3>Read a procedure</h3>
      <p class="guide-note">Paste the synthesis paragraph from a paper or its SI. The reagents and amounts are read out of the text; every ratio, degree of polymerization and concentration below is then computed here from those amounts, not taken from the paper.</p>
      <textarea id="${id}-paste" class="recipe-paste" rows="3" maxlength="6000" spellcheck="false"
                aria-label="Paste a synthesis procedure to fill these fields"
                placeholder="e.g. MMA (5.0 g, 50 mmol), EBiB (48.8 mg, 0.25 mmol), CuBr (35.9 mg, 0.25 mmol) and PMDETA (43.3 mg, 0.25 mmol) in anisole (5 mL) at 60 &deg;C&hellip;"></textarea>
      <div class="actions" style="justify-content:flex-start; margin-top:8px; gap:8px;">
        <button type="button" class="copy-btn" id="${id}-paste-btn">Fill from this text</button>
        <span id="${id}-paste-status" class="guide-note recipe-paste-status" role="status" aria-live="polite"></span>
      </div>
    </div>
    <div class="card">
      <h3>${cfg.monomerLabel}</h3>
      <div class="grid">
        <div class="field field-wide">
          <label>${cfg.monomerLabel}</label>
          <select id="${id}-monomer-select">${optionsHTML(cfg.monomers)}</select>
        </div>
        <div class="field">
          <label>MW (g/mol)</label>
          <input type="number" id="${id}-monomer-mw" value="${cfg.monomers[0].mw}" step="any" aria-label="${cfg.monomerLabel} MW (g/mol)">
        </div>
        <div class="field">
          <label>Density (g/mL)</label>
          <input type="number" id="${id}-monomer-density" value="${cfg.monomers[0].density != null ? cfg.monomers[0].density : ""}" step="any" placeholder="optional">
          <span class="hint">Used to compute monomer/solvent volumes</span>
        </div>
      </div>
    </div>

    <div class="card">
      <h3>Target</h3>
      <div class="field" style="margin-bottom:12px;">
        <label>Target basis</label>
        <div class="radio-row">
          <label class="radio-opt"><input type="radio" name="${id}-target-mode" value="mn" checked> Target Mₙ (g/mol, at full conversion)</label>
          <label class="radio-opt"><input type="radio" name="${id}-target-mode" value="dp"> Target degree of polymerization (DP)</label>
        </div>
      </div>
      <div class="grid">
        <div class="field">
          <label id="${id}-target-value-label">Target Mₙ (g/mol)</label>
          <input type="number" id="${id}-target-value" value="20000" step="any" min="0">
        </div>
        <div class="field">
          <label>Conversion for predicted Mₙ (%)</label>
          <input type="number" id="${id}-conversion" value="100" step="any" min="0" max="100">
          <span class="hint">Feed ratio targets Mₙ at full conversion; this reports Mₙ at a given conversion</span>
        </div>
      </div>
      <div class="field" style="margin-top:12px;">
        <label for="${id}-ratio">Recipe ratio</label>
        <input type="text" id="${id}-ratio" class="ratio-input" spellcheck="false" autocomplete="off" inputmode="text">
        <span class="hint" id="${id}-ratio-hint"></span>
      </div>
    </div>

    <div class="card">
      <h3>${cfg.agentLabel}</h3>
      <label class="checkbox-row">
        <input type="checkbox" id="${id}-agent-macro-toggle">
        Chain extend from an existing ${cfg.macroTerm} (block copolymer)
      </label>
      <div id="${id}-agent-normal-fields" class="grid grid-pick">
        <div class="field">
          <label>${cfg.agentLabel}</label>
          <select id="${id}-agent-select">${optionsHTML(cfg.agents)}</select>
        </div>
        <div class="field">
          <label>MW (g/mol)</label>
          <input type="number" id="${id}-agent-mw" value="${cfg.agents[0].mw}" step="any" aria-label="${cfg.agentLabel} MW (g/mol)">
        </div>
      </div>
      <div id="${id}-agent-macro-fields" class="grid" style="display:none;">
        <div class="field">
          <label>${cap(cfg.macroTerm)} name (optional)</label>
          <input type="text" id="${id}-agent-macro-name" placeholder="e.g. PEG113-Br">
        </div>
        <div class="field">
          <label>${cap(cfg.macroTerm)} Mₙ (g/mol)</label>
          <input type="number" id="${id}-agent-macro-mn" value="5000" step="any" min="0">
          <span class="hint">Mₙ of the existing chain (GPC/NMR), including its reactive end group</span>
        </div>
      </div>
    </div>

    ${secondaryHTML}

    <div class="card">
      <h3>Scale &amp; concentration</h3>
      <div class="field" style="margin-bottom:12px;">
        <label>Set scale by</label>
        <div class="radio-row">
          <label class="radio-opt"><input type="radio" name="${id}-scale-mode" value="mass" checked> Mass of monomer</label>
          <label class="radio-opt"><input type="radio" name="${id}-scale-mode" value="moles"> Moles of monomer</label>
          <label class="radio-opt"><input type="radio" name="${id}-scale-mode" value="conc"> Target concentration + volume</label>
        </div>
      </div>
      <div class="grid">
        <div class="field" id="${id}-scale-mass-field">
          <label>Monomer mass (g)</label>
          <input type="number" id="${id}-scale-mass" value="1" step="any" min="0">
        </div>
        <div class="field" id="${id}-scale-moles-field" style="display:none;">
          <label>Monomer amount (mmol)</label>
          <input type="number" id="${id}-scale-moles" value="10" step="any" min="0">
        </div>
        <div class="field" id="${id}-scale-conc-vol-field" style="display:none;">
          <label>Total reaction volume (mL)</label>
          <input type="number" id="${id}-scale-volume" value="10" step="any" min="0">
        </div>
        <div class="field" id="${id}-target-conc-field">
          <label id="${id}-target-conc-label">Target [monomer] (mol/L)</label>
          <input type="number" id="${id}-target-conc" value="1" step="any" min="0" placeholder="optional">
          <span class="hint" id="${id}-target-conc-hint">Optional, also computes total volume &amp; solvent needed</span>
        </div>
      </div>
    </div>

    </div><!-- /.calc-inputs -->

    <div class="calc-output">
    <div class="card" id="${id}-results">
      <h3>Results</h3>
      <div id="${id}-results-body"></div>
    </div>

    ${cfg.id === "raft" ? `
    <div class="card" id="raft-chooser-card">
      <h3>RAFT agent chooser</h3>
      <p class="guide-note">Pick your monomer family (and the next block, if you're planning one) for agent-class guidance: what to use, what to avoid, and which block has to come first.</p>
      <div class="grid">
        <div class="field">
          <label for="raft-chooser-monomer">Monomer family</label>
          <select id="raft-chooser-monomer">
            <option value="">Choose a family&hellip;</option>
            ${Object.keys(RAFT_MONOMER_CLASSES).map((k) => `<option value="${k}">${RAFT_MONOMER_CLASSES[k].label}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label for="raft-chooser-block">Next block (optional)</label>
          <select id="raft-chooser-block">
            <option value="">No block planned</option>
            ${Object.keys(RAFT_MONOMER_CLASSES).map((k) => `<option value="${k}">${RAFT_MONOMER_CLASSES[k].label}</option>`).join("")}
          </select>
        </div>
      </div>
      <div id="raft-chooser-out"></div>
    </div>` : ""}

    <details class="assumptions">
      <summary>Formulas &amp; assumptions</summary>
      <div class="body">
        <ul>${cfg.assumptions.map((a) => `<li>${a}</li>`).join("")}</ul>
      </div>
    </details>
    </div><!-- /.calc-output -->
  `;
}

/* ---------------------------------------------------------------------
   Calculation engine
--------------------------------------------------------------------- */

/* computeCore lives in polymer-calc-core.js (aliased at the top of this file). */

/* ---------------------------------------------------------------------
   Panel wiring
--------------------------------------------------------------------- */

function $(id) { return document.getElementById(id); }

/* ---------------------------------------------------------------------
   Saved recipe presets (generic engine, reused by every tab)
--------------------------------------------------------------------- */

/* Folded shut: this sat between the panel title and the first input, so the
   first thing you met was a feature you can only use after you have already
   used the calculator once. The saved count in the summary is what makes it
   worth opening, so it is the only thing on show. */
/* Most field templates write <label>Text</label> beside the control without
   for=, so screen readers announced an unnamed field and a click on the label
   did nothing. Link each one to its field's control here, once for all tabs and
   for cloned block-copolymer rows (which have no ids, so they get aria-label).
   A radio row's label names the group, so the row becomes a named radiogroup. */
function linkFieldLabels(root) {
  root.querySelectorAll(".field > label:not([for])").forEach((lab) => {
    const ctl = lab.parentElement.querySelector("input, select, textarea");
    const row = ctl && ctl.type === "radio" ? ctl.closest(".radio-row") : null;
    if (row && !row.hasAttribute("role")) {
      row.setAttribute("role", "radiogroup");
      row.setAttribute("aria-label", lab.textContent.trim());
    }
    if (!ctl || ctl.type === "radio" || ctl.type === "checkbox" || lab.contains(ctl)) return;
    if (ctl.id) lab.htmlFor = ctl.id;
    else if (!ctl.hasAttribute("aria-label")) ctl.setAttribute("aria-label", lab.textContent.trim());
  });
}

function presetBarHTML(tabId) {
  return `
    <details class="card preset-bar">
      <summary>
        <span class="preset-bar-title">Saved recipes</span>
        <span class="preset-bar-count" id="${tabId}-preset-count"></span>
      </summary>
      <div class="preset-row">
        <select id="${tabId}-preset-select" class="preset-select" aria-label="Load a saved recipe">
          <option value="">Load a saved recipe</option>
        </select>
        <button type="button" class="copy-btn" id="${tabId}-preset-load-btn">Load</button>
        <button type="button" class="copy-btn" id="${tabId}-preset-delete-btn">Delete</button>
      </div>
      <div class="preset-row">
        <input type="text" id="${tabId}-preset-name" class="preset-name-input" placeholder="Name this recipe…" aria-label="Name for this recipe">
        <button type="button" class="copy-btn" id="${tabId}-preset-save-btn">Save</button>
      </div>
      <div class="preset-row">
        <button type="button" class="copy-btn" id="${tabId}-preset-reset-btn">Reset to defaults</button>
      </div>
    </details>
  `;
}

function collectPanelState(panelId) {
  const panel = $(`panel-${panelId}`);
  const state = { fields: {}, radios: {} };
  panel.querySelectorAll("input[id], select[id]").forEach((el) => {
    if (el.closest(".preset-bar")) return;
    if (el.type === "checkbox") state.fields[el.id] = el.checked;
    else if (el.type !== "radio") state.fields[el.id] = el.value;
  });
  const radioNames = new Set();
  panel.querySelectorAll('input[type="radio"]').forEach((el) => {
    if (!el.closest(".preset-bar")) radioNames.add(el.name);
  });
  radioNames.forEach((name) => {
    const checked = panel.querySelector(`input[name="${name}"]:checked`);
    if (checked) state.radios[name] = checked.value;
  });
  return state;
}

function applyPanelState(panelId, state, panelRecalc) {
  const panel = $(`panel-${panelId}`);

  function applyFieldsAndRadios() {
    Object.keys(state.fields || {}).forEach((id) => {
      const el = document.getElementById(id);
      if (!el) return;
      if (el.type === "checkbox") el.checked = state.fields[id];
      else el.value = state.fields[id];
    });
    Object.keys(state.radios || {}).forEach((name) => {
      const el = panel.querySelector(`input[name="${name}"][value="${CSS.escape(state.radios[name])}"]`);
      if (el) el.checked = true;
    });
  }

  applyFieldsAndRadios();
  // Re-fire radio/checkbox change handlers (field visibility, labels) without
  // touching <select> change handlers, which would clobber any MW/density the
  // user customized away from the reagent database default. Some of these
  // handlers reset a value to a hardcoded default as a side effect (e.g. the
  // target-mode radio resetting the target value) — reapply the saved values
  // afterward so the restore always wins.
  panel.querySelectorAll('input[type="radio"]:checked, input[type="checkbox"]').forEach((el) => {
    el.dispatchEvent(new Event("change", { bubbles: true }));
  });
  applyFieldsAndRadios();
  if (panelRecalc) panelRecalc();
}

// tabId -> {collect, apply}, populated by wirePresetBar. Used by both the
// preset save/load bar and the share-link feature.
const STATE_REGISTRY = {};

function wirePresetBar(tabId, collectFn, applyFn) {
  STATE_REGISTRY[tabId] = { collect: collectFn, apply: applyFn };
  // Captured as the tab is built, before a session draft or shared link is applied.
  const defaults = collectFn();
  // Typed values survive a reload now, so there is a way back to the start. Two
  // clicks, since one discards everything entered on the tab.
  const resetBtn = $(`${tabId}-preset-reset-btn`);
  let resetArmed = null;
  if (resetBtn) resetBtn.addEventListener("click", () => {
    if (!resetArmed) {
      // Live while armed, so a screen reader hears that a second press is needed.
      resetBtn.setAttribute("aria-live", "polite");
      resetBtn.textContent = "Confirm reset";
      resetArmed = setTimeout(() => { resetArmed = null; resetBtn.removeAttribute("aria-live"); resetBtn.textContent = "Reset to defaults"; }, 3000);
      return;
    }
    clearTimeout(resetArmed); resetArmed = null;
    applyFn(defaults);
    resetBtn.removeAttribute("aria-live");
    resetBtn.textContent = "Reset to defaults";
    resetBtn.dispatchEvent(new Event("change", { bubbles: true }));   // updates the session draft
  });
  const storageKey = "polytechniques_presets_" + tabId;

  function getStore() {
    try { return JSON.parse(localStorage.getItem(storageKey)) || {}; } catch (e) { return {}; }
  }
  function setStore(store) { try { localStorage.setItem(storageKey, JSON.stringify(store)); } catch (e) { /* storage blocked */ } }

  function refreshSelect() {
    const store = getStore();
    const select = $(`${tabId}-preset-select`);
    const names = Object.keys(store).sort();
    const current = select.value;
    select.innerHTML = '<option value="">Load a saved recipe</option>' +
      names.map((n) => `<option value="${escapeHtml(n)}">${escapeHtml(n)}</option>`).join("");
    if (names.includes(current)) select.value = current;
    const count = $(`${tabId}-preset-count`);
    if (count) count.textContent = names.length ? `${names.length} saved` : "none yet";
    // Nothing to load or delete yet: show only the save row.
    select.closest(".preset-row").hidden = !names.length;
  }
  refreshSelect();

  $(`${tabId}-preset-save-btn`).addEventListener("click", () => {
    const nameInput = $(`${tabId}-preset-name`);
    const name = nameInput.value.trim();
    if (!name) { nameInput.focus(); return; }
    const store = getStore();
    if (store[name] && !confirm(`Replace the saved recipe "${name}" with the current inputs?`)) return;
    store[name] = collectFn();
    setStore(store);
    refreshSelect();
    $(`${tabId}-preset-select`).value = name;
    nameInput.value = "";
    flashButton($(`${tabId}-preset-save-btn`), "Saved ✓");
  });
  // Enter in the name box saves, as it would in any one-field form.
  $(`${tabId}-preset-name`).addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); $(`${tabId}-preset-save-btn`).click(); }
  });

  $(`${tabId}-preset-load-btn`).addEventListener("click", () => {
    const name = $(`${tabId}-preset-select`).value;
    if (!name) return;
    const store = getStore();
    if (store[name]) { applyFn(store[name]); flashButton($(`${tabId}-preset-load-btn`), "Loaded ✓"); }
  });

  $(`${tabId}-preset-delete-btn`).addEventListener("click", () => {
    const name = $(`${tabId}-preset-select`).value;
    if (!name) return;
    if (!confirm(`Delete the saved recipe "${name}"? This cannot be undone.`)) return;
    const store = getStore();
    delete store[name];
    setStore(store);
    refreshSelect();
    // Deleting the last one hides this button; keep keyboard focus in the card.
    if (!Object.keys(store).length) $(`${tabId}-preset-name`).focus();
  });
}

function bindDbSelect(selectEl, mwEl, densityEl, list, onChange) {
  selectEl.addEventListener("change", () => {
    const v = selectEl.value;
    if (v === "custom") return;
    const item = list[Number(v)];
    mwEl.value = item.mw;
    if (densityEl) densityEl.value = item.density != null ? item.density : "";
    if (onChange) onChange();
  });
}

function updateRadioStyles(radios) {
  radios.forEach((r) => {
    const opt = r.closest(".radio-opt");
    if (opt) opt.classList.toggle("checked", r.checked);
  });
}

function applyScaleModeGeneric(prefix) {
  const checkedEl = document.querySelector(`input[name="${prefix}-scale-mode"]:checked`);
  const checkedVal = checkedEl ? checkedEl.value : "mass";
  $(`${prefix}-scale-mass-field`).style.display = checkedVal === "mass" ? "" : "none";
  $(`${prefix}-scale-moles-field`).style.display = checkedVal === "moles" ? "" : "none";
  $(`${prefix}-scale-conc-vol-field`).style.display = checkedVal === "conc" ? "" : "none";
  const concLabel = $(`${prefix}-target-conc-label`);
  const concHint = $(`${prefix}-target-conc-hint`);
  const concInput = $(`${prefix}-target-conc`);
  if (checkedVal === "conc") {
    concLabel.textContent = "Target [monomer] (mol/L)";
    concHint.textContent = "Required for this scale mode";
    concInput.placeholder = "";
  } else {
    concLabel.textContent = "Target [monomer] (mol/L), optional";
    concHint.textContent = "Also computes total volume & solvent needed";
    concInput.placeholder = "optional";
  }
}

function wirePanel(cfg) {
  const id = cfg.id;
  const el = (suffix) => $(`${id}-${suffix}`);

  bindDbSelect(el("monomer-select"), el("monomer-mw"), el("monomer-density"), cfg.monomers, recalc);
  bindDbSelect(el("agent-select"), el("agent-mw"), null, cfg.agents, recalc);

  if (cfg.secondary === "atrp") {
    bindDbSelect(el("cat-select"), el("cat-mw"), null, ATRP_CU_SOURCES, recalc);
    bindDbSelect(el("lig-select"), el("lig-mw"), null, ATRP_LIGANDS, recalc);
    el("lig-select").addEventListener("change", () => {
      setLigandEq(el("lig-select"), el("lig-eq"), parseFloat(el("cat-eq").value) || 1);
      recalc();
    });
    keepLigandRatio(el("cat-eq"), el("lig-eq"));
  } else if (cfg.secondary === "raft") {
    bindDbSelect(el("cat-select"), el("cat-mw"), null, RADICAL_INITIATORS, recalc);
    const petToggle = el("pet-toggle");
    const petSelect = el("pet-select");
    if (petToggle) {
      petToggle.addEventListener("change", () => {
        el("thermal-wrap").style.display = petToggle.checked ? "none" : "";
        el("pet-fields").style.display = petToggle.checked ? "" : "none";
        recalc();
      });
      // picking a photocatalyst loads both its MW and its typical ppm dose
      petSelect.addEventListener("change", () => {
        const item = PET_PHOTOCATALYSTS[Number(petSelect.value)];
        if (item) {
          el("pet-mw").value = item.mw;
          el("pet-ppm").value = item.ppm;
        }
        recalc();
      });
    }
    const chooserMono = $("raft-chooser-monomer");
    const chooserBlock = $("raft-chooser-block");
    const chooserOut = $("raft-chooser-out");
    if (chooserMono && chooserBlock && chooserOut) {
      const updateChooser = () => {
        chooserOut.innerHTML = chooserMono.value ? raftChooserAdvice(chooserMono.value, chooserBlock.value) : "";
      };
      chooserMono.addEventListener("change", updateChooser);
      chooserBlock.addEventListener("change", updateChooser);
      // Start the chooser on the monomer the recipe uses; it can still be changed by hand.
      const famKey = { methacrylate: "methacrylate", acrylate: "acrylate", acrylamide: "acrylamide", styrenic: "styrenic", "vinyl ester": "vinylester" };
      const monoSel = el("monomer-select");
      const syncChooser = () => {
        const fam = monomerFamily(monoSel.options[monoSel.selectedIndex].text);
        chooserMono.value = (fam && famKey[fam.fam]) || ""; // no listed family (acrylonitrile, custom): back to "Choose"
        updateChooser();
      };
      monoSel.addEventListener("change", syncChooser);
      syncChooser();
    }
  }

  // macroinitiator toggle
  const macroToggle = el("agent-macro-toggle");
  macroToggle.addEventListener("change", () => {
    el("agent-normal-fields").style.display = macroToggle.checked ? "none" : "";
    el("agent-macro-fields").style.display = macroToggle.checked ? "" : "none";
    recalc();
  });
  el("agent-macro-name").addEventListener("input", recalc);

  // radio: target mode
  const targetModeRadios = document.querySelectorAll(`input[name="${id}-target-mode"]`);
  targetModeRadios.forEach((r) => {
    r.addEventListener("change", () => {
      const label = el("target-value-label");
      if (r.checked && r.value === "mn") {
        label.textContent = "Target Mₙ (g/mol)";
        el("target-value").value = 20000;
      } else if (r.checked && r.value === "dp") {
        label.textContent = "Target DP (repeat units)";
        el("target-value").value = 200;
      }
      updateRadioStyles(targetModeRadios);
      recalc();
    });
  });

  // radio: scale mode
  const scaleModeRadios = document.querySelectorAll(`input[name="${id}-scale-mode"]`);
  scaleModeRadios.forEach((r) => {
    r.addEventListener("change", () => {
      applyScaleModeGeneric(id);
      updateRadioStyles(scaleModeRadios);
      recalc();
    });
  });

  updateRadioStyles(targetModeRadios);
  updateRadioStyles(scaleModeRadios);
  applyScaleModeGeneric(id);

  // checkbox toggles for secondary panels
  if (cfg.secondary === "atrp" || cfg.secondary === "raft") {
    const enableBox = el("cat-enable");
    const fields = el("cat-fields");
    enableBox.addEventListener("change", () => {
      fields.style.opacity = enableBox.checked ? "1" : "0.4";
      fields.querySelectorAll("input,select").forEach((i) => (i.disabled = !enableBox.checked));
      recalc();
    });
  }

  // any other input change triggers recalc
  const panelRoot = $(`panel-${id}`);
  panelRoot.addEventListener("input", (e) => {
    if (e.target.matches('input[type="number"]')) recalc();
  });
  panelRoot.addEventListener("change", (e) => {
    if (e.target.matches("select")) recalc();
  });

  function getTargetMode() {
    return document.querySelector(`input[name="${id}-target-mode"]:checked`).value;
  }

  /* ---- Recipe ratio -------------------------------------------------------
     A recipe is written [M]:[I]:[Cu]:[L] = 200:1:1:1 in every paper and every
     notebook, but the three numbers behind it lived in three different cards
     here: the DP in Target, the copper and ligand equivalents down in the
     catalyst section. You could set them, but never read the recipe back in
     the form you would actually quote it, and never paste one in.

     This is both directions at once - a readout that follows the fields, and
     an input that drives them. Each component knows how to read itself out of
     the panel and how to write itself back, because the relationship is not
     the same for all of them: ATRP stores equivalents per initiator directly,
     while RAFT stores [CTA]:[Initiator], which is the reciprocal of the
     initiator's position in the ratio. */
  function ratioSpec() {
    // Position 1 is always the monomer (the DP); position 2 is always the
    // species that defines a chain, and is 1 by construction.
    const parts = [
      { label: "[M]", read: () => dpFromPanel(), write: (v) => setDpOnPanel(v) },
      { label: cfg.secondary === "raft" ? "[CTA]" : "[I]", read: () => 1, write: () => {} },
    ];
    if (cfg.secondary === "atrp") {
      parts.push({ label: "[Cu]", read: () => parseFloat(el("cat-eq").value),
        write: (v) => { el("cat-eq").value = trimNum(v); } });
      parts.push({ label: "[L]", read: () => parseFloat(el("lig-eq").value),
        write: (v) => { el("lig-eq").value = trimNum(v); } });
    } else if (cfg.secondary === "raft") {
      // The field is [CTA]:[Initiator], so the initiator's share of the ratio
      // is its reciprocal - 5 in that box means 0.2 initiator per CTA.
      const enabled = () => { const c = el("cat-enable"); return !c || c.checked; };
      const pet = () => { const p = el("pet-toggle"); return p && p.checked; };
      if (!pet()) {
        parts.push({ label: "[Initiator]",
          read: () => (enabled() ? 1 / parseFloat(el("cat-ratio").value) : null),
          write: (v) => { if (v > 0 && enabled()) el("cat-ratio").value = trimNum(1 / v); } });
      }
    }
    return parts;
  }

  function trimNum(v) {
    if (!isFinite(v)) return "";
    return parseFloat(v.toFixed(6)).toString();
  }

  // Display precision, which is not the same as stored precision. A 20,000
  // g/mol target on a 104.15 monomer is a DP of 190.157945, and printing that
  // into a field labelled like a recipe invites someone to copy it into a
  // notebook. Nobody weighs to the seventh significant figure of a DP.
  function fmtRatio(v) {
    if (!isFinite(v)) return "";
    const a = Math.abs(v);
    if (a >= 100) return String(Math.round(v));
    if (a >= 10) return parseFloat(v.toFixed(1)).toString();
    if (a >= 1) return parseFloat(v.toFixed(2)).toString();
    return parseFloat(v.toPrecision(3)).toString();
  }

  // The ratio speaks in DP whichever basis the Target radio is on, so an Mn
  // target has to be converted through the same relation the calculator uses:
  // Mn = DP x MW(monomer) + MW(chain-carrier).
  function dpFromPanel() {
    const v = parseFloat(el("target-value").value);
    if (!isFinite(v)) return null;
    if (getTargetMode() === "dp") return v;
    const mwM = parseFloat(el("monomer-mw").value);
    const macroMode = el("agent-macro-toggle").checked;
    const mwX = macroMode ? parseFloat(el("agent-macro-mn").value) : parseFloat(el("agent-mw").value);
    if (!isFinite(mwM) || mwM <= 0 || !isFinite(mwX)) return null;
    return (v - endGroupMass(cfg, el("agent-select"), mwX, macroMode)) / mwM;
  }

  // Writing a DP back switches the basis to DP rather than solving for the Mn
  // that would produce it. Typing "200:1:1:1" means a DP of 200; quietly
  // rewriting the Mn box to 20,232 would be a surprising thing to watch happen.
  function setDpOnPanel(dp) {
    const dpRadio = document.querySelector(`input[name="${id}-target-mode"][value="dp"]`);
    if (dpRadio && !dpRadio.checked) {
      dpRadio.checked = true;
      dpRadio.dispatchEvent(new Event("change", { bubbles: true }));
    }
    el("target-value").value = trimNum(dp);
  }

  function syncRatioField(force) {
    const input = el("ratio");
    if (!input) return;
    const parts = ratioSpec();
    const vals = parts.map((p) => p.read());
    if (vals.some((v) => v === null || !isFinite(v))) {
      input.value = "";
      el("ratio-hint").textContent = "Enter a ratio like 200:1 to set the target from a recipe.";
      return;
    }
    // Do not fight the user mid-keystroke - but do repaint once they commit,
    // which is what `force` is for. Without it a recipe typed as 800:2:0.1:1
    // stays on screen as typed while the panel underneath holds the normalised
    // 400:1:0.05:0.5, and the two disagree until something else redraws.
    if (force || document.activeElement !== input) {
      input.value = vals.map((v) => fmtRatio(v)).join(" : ");
    }
    el("ratio-hint").innerHTML = "In the order " + parts.map((p) => p.label).join(" : ") +
      ". Edit to set them all at once.";
  }

  function applyRatioField() {
    const input = el("ratio");
    if (!input) return;
    const parts = ratioSpec();
    const nums = input.value.split(/[:\s,]+/).filter(Boolean).map(Number);
    if (nums.length < 2 || nums.some((n) => !isFinite(n) || n < 0) || !(nums[1] > 0)) {
      el("ratio-hint").textContent = "Need at least two positive numbers, e.g. 200:1";
      return;
    }
    // Normalise so the chain-carrier is 1: a recipe quoted as 400:2:2:2 is the
    // same reaction as 200:1:1:1, and someone scaling one up in their head
    // should not get a different answer for typing it that way.
    const base = nums[1];
    for (let i = 0; i < parts.length && i < nums.length; i++) {
      parts[i].write(nums[i] / base);
    }
    recalc();
    syncRatioField(true);
  }
  function getScaleMode() {
    return document.querySelector(`input[name="${id}-scale-mode"]:checked`).value;
  }

  function recalc() {
    const mwM = parseFloat(el("monomer-mw").value);
    const densityM = parseFloat(el("monomer-density").value) || null;
    const macroMode = el("agent-macro-toggle").checked;
    const mwX = macroMode ? parseFloat(el("agent-macro-mn").value) : parseFloat(el("agent-mw").value);
    const targetMode = getTargetMode();
    const targetValue = parseFloat(el("target-value").value);
    const conversionPct = parseFloat(el("conversion").value);
    const scaleMode = getScaleMode();

    let scaleValue = null;
    if (scaleMode === "mass") scaleValue = parseFloat(el("scale-mass").value);
    else if (scaleMode === "moles") scaleValue = parseFloat(el("scale-moles").value);

    const targetConcRaw = el("target-conc") ? parseFloat(el("target-conc").value) : NaN;
    const targetConc = isFinite(targetConcRaw) ? targetConcRaw : null;
    const totalVolumeML = scaleMode === "conc" ? parseFloat(el("scale-volume").value) : null;

    const core = computeCore({
      mwM, densityM, mwX, targetMode, targetValue, conversionPct,
      scaleMode, scaleValue, targetConc, totalVolumeML,
      endMass: endGroupMass(cfg, el("agent-select"), mwX, macroMode),
    });

    // The field an error names is marked invalid, so the eye (and a screen
    // reader) lands on what to fix, not only on the message under Results.
    const fieldIds = { mwM: "monomer-mw", densityM: "monomer-density", mwX: macroMode ? "agent-macro-mn" : "agent-mw", targetValue: "target-value", conversionPct: "conversion",
      scaleValue: scaleMode === "mass" ? "scale-mass" : "scale-moles", targetConc: "target-conc", totalVolumeML: "scale-volume" };
    markInvalid($(`panel-${id}`), (core.fields || []).map((f) => [`${id}-${fieldIds[f]}`, false]));
    renderResults(cfg, core, { mwM, densityM, mwX, macroMode });
    syncRatioField();
  }

  /* ---- Read a procedure ---------------------------------------------------
     The endpoint reports what the paragraph says was weighed out. Everything
     derived from those amounts is computed HERE, by the same code that runs
     when the fields are typed by hand - moles from mass and molar mass, DP
     from the mole ratio, then the full recalc.

     That split is the point. If the reader returned a DP it would land in the
     Target box looking exactly like the calculator's own output, and someone
     would weigh reagents against a number no part of this page had checked.
     Reading "48.8 mg" off a page is the model's job; dividing by it is not. */
  function pasteStatus(msg, busy) {
    const el = document.getElementById(`${id}-paste-status`);
    if (!el) return;
    el.textContent = msg || "";
    el.classList.toggle("is-busy", !!busy);
  }

  // mmol, preferring what the text stated outright over anything reconstructed.
  function mmolOf(moles, grams, molarMass) {
    if (moles != null && isFinite(moles) && moles > 0) return moles;
    if (grams != null && molarMass != null && isFinite(grams) && isFinite(molarMass) && molarMass > 0) {
      return (grams / molarMass) * 1000;
    }
    return null;
  }

  function applyRecipe(r) {
    const notes = [];

    // The technique decides which panel should be showing. Filling the ATRP
    // fields from a RAFT procedure would silently produce a plausible recipe
    // for the wrong chemistry.
    if (r.technique && r.technique !== "unknown" && r.technique !== id) {
      const target = document.querySelector(`.tab-btn[data-target="${r.technique}"]`);
      if (target) {
        switchTab(r.technique);
        const panel = document.getElementById(`panel-${r.technique}`);
        const box = document.getElementById(`${r.technique}-paste`);
        if (box) { box.value = document.getElementById(`${id}-paste`).value; }
        if (panel && panel._applyRecipe) { panel._applyRecipe(r); return; }
      }
      notes.push(`the text reads as ${r.technique.toUpperCase()}, not ${id.toUpperCase()}`);
    }

    if (r.monomerMolarMass != null && isFinite(r.monomerMolarMass)) {
      el("monomer-mw").value = r.monomerMolarMass;
    }
    if (r.carrierMolarMass != null && isFinite(r.carrierMolarMass)) {
      el("agent-mw").value = r.carrierMolarMass;
    }

    // DP is computed here, from the two amounts, never taken from the text.
    const mMon = mmolOf(r.monomerMolesMmol, r.monomerMassGram, parseFloat(el("monomer-mw").value));
    const mCar = mmolOf(r.carrierMolesMmol, r.carrierMassGram, parseFloat(el("agent-mw").value));
    if (mMon && mCar && mCar > 0) {
      setDpOnPanel(mMon / mCar);
    } else {
      notes.push("not enough amounts to set a target, so fill the Target box yourself");
    }

    // ATRP equivalents, again as a ratio computed from the reported amounts.
    if (mCar && mCar > 0) {
      if (r.catalystMolesMmol != null && el("cat-eq")) el("cat-eq").value = trimNum(r.catalystMolesMmol / mCar);
      if (r.ligandMolesMmol != null && el("lig-eq")) el("lig-eq").value = trimNum(r.ligandMolesMmol / mCar);
    }

    // Scale: the monomer mass the procedure actually used.
    if (r.monomerMassGram != null && isFinite(r.monomerMassGram) && el("scale-mass")) {
      const massRadio = document.querySelector(`input[name="${id}-scale-mode"][value="mass"]`);
      if (massRadio && !massRadio.checked) {
        massRadio.checked = true;
        massRadio.dispatchEvent(new Event("change", { bubbles: true }));
      }
      el("scale-mass").value = r.monomerMassGram;
    }

    recalc();

    const said = [];
    if (r.monomerName) said.push(r.monomerName);
    if (r.carrierName) said.push(r.carrierName);
    const lead = said.length ? `Read ${said.join(" and ")}.` : "Read the procedure.";
    const extra = [r.missing, notes.join("; ")].filter(Boolean).join(" ");
    pasteStatus(`${lead}${extra ? " " + extra : ""} Check the fields against your source.`);
  }
  panelRoot._applyRecipe = applyRecipe;

  let pasteInFlight = false;
  function runPaste() {
    const box = document.getElementById(`${id}-paste`);
    const btn = document.getElementById(`${id}-paste-btn`);
    if (!box || pasteInFlight) return;
    const text = box.value.trim();
    if (!text) { pasteStatus("Paste a procedure paragraph into the box first."); box.focus(); return; }

    pasteInFlight = true;
    if (btn) btn.disabled = true;
    pasteStatus("Reading the procedure…", true);

    fetch("/api/recipe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    }).then((r) => r.json()).then((res) => {
      if (!res || !res.ok) {
        pasteStatus((res && res.error) || "That did not work. The fields still work by hand.");
        return;
      }
      const r = res.recipe || {};
      if (r.unusable) {
        pasteStatus(r.missing || "That does not read as a polymerization procedure.");
        return;
      }
      applyRecipe(r);
    }).catch(() => {
      pasteStatus("Could not reach the reader. The fields still work by hand.");
    }).then(() => {
      pasteInFlight = false;
      if (btn) btn.disabled = false;
      const el2 = document.getElementById(`${id}-paste-status`);
      if (el2) el2.classList.remove("is-busy");
    });
  }

  const pasteBtn = document.getElementById(`${id}-paste-btn`);
  if (pasteBtn) pasteBtn.addEventListener("click", runPaste);

  // The ratio box is the one input that must NOT recalc on every keystroke:
  // "200:1:1:1" passes through "2", "20", "200:", each of which is a valid but
  // wrong ratio, and applying them would rewrite the DP three times and fight
  // the typist. It commits on Enter or on blur instead.
  const ratioInput = el("ratio");
  if (ratioInput) {
    ratioInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); applyRatioField(); ratioInput.blur(); }
    });
    ratioInput.addEventListener("blur", applyRatioField);
  }

  // expose for initial call
  panelRoot._recalc = recalc;
  recalc();

  // applyPanelState leaves <select> change handlers alone; the agent chooser only redraws its advice, so refire it.
  wirePresetBar(id, () => collectPanelState(id), (state) => {
    applyPanelState(id, state, panelRoot._recalc);
    const chooser = $(`${id}-chooser-monomer`);
    if (chooser) chooser.dispatchEvent(new Event("change"));
  });
}

/* ---------------------------------------------------------------------
   Stock solutions
   Low-loading components (ppm photocatalysts, ARGET-scale copper, the CTA
   in a high-Mn target) routinely come out at masses no balance can weigh.
   The fix every bench chemist reaches for is a stock solution, so the
   calculator does that arithmetic instead of leaving it as an exercise:
   weigh an amount you actually can, dissolve it in a round volume, and
   deliver a pipettable aliquot.
--------------------------------------------------------------------- */

const STOCK_PREFS_KEY = "polytechniques_stock_prefs";
// Round numbers a person would actually weigh out and actually measure into.
/* STOCK_MASS_LADDER_MG / STOCK_VOL_LADDER_ML come from polymer-calc-core.js. */

function getStockPrefs() {
  try {
    const p = JSON.parse(localStorage.getItem(STOCK_PREFS_KEY));
    if (p && p.minWeighMg > 0 && p.aliquotUL > 0) {
      return { minWeighMg: p.minWeighMg, aliquotUL: p.aliquotUL, mode: p.mode === "all" ? "all" : "auto" };
    }
  } catch (e) {}
  return { minWeighMg: 10, aliquotUL: 100, mode: "auto" };
}
function setStockPrefs(p) {
  try { localStorage.setItem(STOCK_PREFS_KEY, JSON.stringify(p)); } catch (e) {}
}

/* planStockSolution lives in polymer-calc-core.js (aliased at the top). */

function fmtUL(uL) {
  return unitAbs(uL) >= 1000 ? `${fmtNum(uL / 1000)}\u00a0mL` : `${fmtNum(uL)}\u00a0µL`;
}

/* panelId scopes the DOM ids: every technique panel is in the document at
   once, so a fixed id here would collide and the preference inputs would
   bind to whichever tab happened to render first. */
function stockSolutionsHTML(panelId, components, prefs, volTotalL) {
  const allMode = prefs.mode === "all";
  const plans = [];
  const neat = [];
  components.forEach((c) => {
    // A neat liquid (density known) is delivered by syringe in all-stocks
    // mode rather than dissolved, since making a "stock" of it is pointless.
    if (allMode && c.neatVolML != null) { neat.push(c); return; }
    const plan = planStockSolution(c.massG, prefs, allMode);
    if (plan) plans.push({ name: c.name, massG: c.massG, plan });
  });

  const settings = `
    <div class="grid" style="margin-top:10px;">
      <div class="field">
        <label for="${panelId}-stock-mode">What to prepare as stocks</label>
        <select id="${panelId}-stock-mode">
          <option value="auto"${allMode ? "" : " selected"}>Only what's too small to weigh</option>
          <option value="all"${allMode ? " selected" : ""}>Every reagent (work entirely from stocks)</option>
        </select>
        <span class="hint">${allMode ? "Whole reaction assembled by pipette" : "Default: weigh what you can"}</span>
      </div>
      <div class="field">
        <label for="${panelId}-stock-min-weigh">Smallest mass you'll weigh (mg)</label>
        <input type="number" id="${panelId}-stock-min-weigh" value="${prefs.minWeighMg}" step="any" min="0.1">
        <span class="hint">${allMode ? "Also the floor for each stock itself" : "Anything below this gets a stock solution"}</span>
      </div>
      <div class="field">
        <label for="${panelId}-stock-aliquot">Preferred aliquot (µL)</label>
        <input type="number" id="${panelId}-stock-aliquot" value="${prefs.aliquotUL}" step="any" min="1">
        <span class="hint">Aim for a volume your pipette handles well</span>
      </div>
    </div>`;

  if (!plans.length) {
    return `
      <details class="assumptions" id="${panelId}-stock-solutions">
        <summary>Stock solutions</summary>
        <div class="body">
          <p class="guide-note">Every component in this recipe is above your weighing threshold of ${fmtNum(prefs.minWeighMg)} mg, so no stock solution is needed. Switch to "every reagent" below if you'd rather assemble the whole reaction by pipette.</p>
          ${settings}
        </div>
      </details>`;
  }

  const rows = plans.map((p) => `
    <tr>
      <td>${nameBreaks(p.name)}</td>
      <td class="num">${fmtMass(p.massG)}</td>
      <td class="num stock-make">${fmtNum(p.plan.massMg)}&nbsp;mg in&nbsp;${fmtNum(p.plan.volML)}&nbsp;mL<span class="stock-conc"><span class="sep">, </span>${fmtNum(p.plan.concMgML)}&nbsp;mg/mL</span></td>
      <td class="num"><strong>${fmtUL(p.plan.aliquotUL)}</strong></td>
    </tr>`).join("");

  const totalAliquotUL = plans.reduce((s, p) => s + p.plan.aliquotUL, 0);
  const totalAliquotML = totalAliquotUL / 1000;

  let volNote;
  if (volTotalL == null) {
    volNote = ` Remember each aliquot brings its own solvent into the reaction.`;
  } else if (totalAliquotML > volTotalL * 1000) {
    volNote = ` <strong>The aliquots come to ${fmtUL(totalAliquotUL)}, more than the ${fmtVol(volTotalL * 1000)} reaction volume itself.</strong> Use more concentrated stocks (raise the weighed mass or lower the stock volume), or run at a larger scale.`;
  } else {
    volNote = ` The aliquots add ${fmtUL(totalAliquotUL)} of solvent in total, which is part of your ${fmtVol(volTotalL * 1000)} reaction volume, not on top of it, so subtract it from the solvent you add separately.`;
  }

  const lead = allMode
    ? `Every reagent below is prepared as a stock solution, so the reaction is assembled entirely by pipette. This costs more solvent and setup time, but it is far more reproducible at small scale and makes parallel screening practical.`
    : `${plans.length === 1 ? "One component is" : `${plans.length} components are`} below ${fmtNum(prefs.minWeighMg)} mg, too little to weigh accurately. Make ${plans.length === 1 ? "this stock solution" : "these stock solutions"} instead and deliver the aliquot by pipette.`;

  const neatNote = neat.length
    ? `<p class="guide-note">Added neat by syringe rather than as a stock: ${neat.map((c) => `${c.name} (${fmtVol(c.neatVolML)})`).join(", ")}. Dissolving a bulk liquid in solvent only to redilute it wastes volume you need for the reaction.</p>`
    : "";

  // Reagents a plain stock does not suit, and what to do instead. A Cu(I)
  // halide dissolves poorly until the ligand binds it and then oxidizes in air;
  // a Ru alkylidene decomposes slowly in solution; a photocatalyst bleaches and
  // would start the reaction early in room light.
  const note = (p, t) => p ? `<p class="guide-note calc-advice"><strong>${p.name.replace(/ \(photocatalyst\)$/, "")} as a stock:</strong> ${t}</p>` : "";
  const cu1 = plans.find((p) => /^Cu(Br|Cl|I)$/.test(p.name));
  const ru = plans.find((p) => /Grubbs/.test(p.name));
  const photo = plans.find((p) => /\(photocatalyst\)$/.test(p.name));
  const cuNote =
    note(cu1, cu1 && `it dissolves poorly in most ATRP solvents until its ligand complexes it, and the Cu(I) complex oxidizes to Cu(II) in air. Make one stock of ${cu1.name} and ligand together, in degassed solvent under inert gas, and use it the same day, or scale up until the ${cu1.name} can be weighed directly.`) +
    note(ru, "the ruthenium alkylidene decomposes slowly in solution, faster in air. Dissolve it in dry, degassed solvent (DCM or THF) immediately before use rather than keeping the stock.") +
    note(photo, photo && `keep it in a foil-wrapped vial, since room light ${/eosin|fluorescein/i.test(photo.name) ? "slowly bleaches the dye and " : ""}starts the polymerization early once the stock meets the monomer and CTA.`);

  return `
    <div class="card" id="${panelId}-stock-solutions">
      <h3>Stock solutions</h3>
      <p class="guide-note">${lead}${volNote}</p>
      ${cuNote}
      <div class="table-scroll">
        <table class="recipe recipe-data recipe-tight">
          <thead><tr><th>Component</th><th>Needed</th><th>Stock to make</th><th>Deliver</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      ${neatNote}
      ${settings}
    </div>`;
}

/* Re-bound after every render, since the results body is rewritten. */
function wireStockPrefInputs(panelId, onChange) {
  const minEl = $(`${panelId}-stock-min-weigh`);
  const aliEl = $(`${panelId}-stock-aliquot`);
  const modeEl = $(`${panelId}-stock-mode`);
  if (!minEl || !aliEl || !modeEl) return;
  const apply = () => {
    const minWeighMg = parseFloat(minEl.value);
    const aliquotUL = parseFloat(aliEl.value);
    if (!(minWeighMg > 0) || !(aliquotUL > 0)) return;
    setStockPrefs({ minWeighMg, aliquotUL, mode: modeEl.value });
    onChange();
  };
  minEl.addEventListener("change", apply);
  aliEl.addEventListener("change", apply);
  modeEl.addEventListener("change", apply);
}

/* On a phone the answer sits roughly three screens below the inputs, so the
   two numbers that matter ride along in a fixed bar while you are still
   editing the recipe. It steps out of the way as soon as the Results card
   itself is on screen, and never appears on the two-column desktop layout. */
const summaryBar = (function () {
  let bar = null;
  let card = null;      // the Results card the bar is standing in for
  let cards = [];       // every card holding a shown answer (PU splits its two over steps)
  let scrollHooked = false;
  let queued = false;

  function setVisible(on) {
    if (!bar) return;
    bar.hidden = !on;
    document.body.classList.toggle("has-calc-summary", on);
  }

  // Measured rather than observed. An earlier version drove this from an
  // IntersectionObserver, which meant visibility was only ever recomputed
  // when a callback happened to fire: if the bar was left hidden and the
  // card was already being watched, nothing could bring it back. Reading
  // the rect is cheap and always tells the truth.
  function resultsOnScreen() {
    if (!card) return false;
    return cards.some((c) => {
      const r = c.getBoundingClientRect();
      return r.bottom > 0 && r.top < window.innerHeight;
    });
  }

  function apply() {
    setVisible(!!card && !resultsOnScreen());
  }

  function hookScroll() {
    if (scrollHooked) return;
    scrollHooked = true;
    const onScroll = () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; apply(); });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    // rAF is parked while the tab is hidden, so any scrolling that happened
    // in the meantime never reached apply(). Resync on the way back.
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden) apply();
    });
  }

  // The Mₙ tile keeps its unit in the sub line, which the bar does not show.
  function tileUnit(t) {
    const m = (t.querySelector(".sub") || { textContent: "" }).textContent.match(/^k?g\/mol/);
    return m ? m[0] : "";
  }

  // Screen readers hear the headline answer once typing pauses for a second;
  // a live results card would read the whole card on every keystroke.
  // Armed by the first input or click, so the renders on page load stay silent.
  let live = null, liveTimer = 0, lastSaid = null, armed = false;
  ["input", "click"].forEach((ev) => document.addEventListener(ev, () => { armed = true; }, true));
  function announce(tile) {
    clearTimeout(liveTimer);
    if (!live) {
      live = document.createElement("div");
      live.className = "sr-only";
      live.setAttribute("role", "status");
      document.body.appendChild(live);
    }
    if (!tile) return;
    // An error message stands in for the answer when the inputs are invalid.
    const v = tile.querySelector(".value");
    const text = tile.classList.contains("error-msg") ? tile.textContent.trim()
      : `${tile.dataset.bar}: ${v ? v.textContent : ""} ${tileUnit(tile)}`.trim();
    if (!armed) { lastSaid = text; return; }
    if (text === lastSaid) return;
    liveTimer = setTimeout(() => { live.textContent = text; lastSaid = text; }, 1000);
  }

  function refresh() {
    const panel = document.querySelector(".panel.active");
    const tiles = panel ? panel.querySelectorAll(".stat--primary[data-bar]") : [];
    announce(tiles[0] || (panel && panel.querySelector(".error-msg")));
    if (!tiles.length || window.matchMedia("(min-width: 1000px)").matches) {
      card = null;
      setVisible(false);
      return;
    }

    if (!bar) {
      bar = document.createElement("div");
      bar.className = "calc-summary-bar";
      bar.hidden = true;
      document.body.appendChild(bar);
    }

    const shown = Array.prototype.slice.call(tiles, 0, 2);
    bar.innerHTML =
      shown.map((t) => {
        const v = t.querySelector(".value");
        const unit = tileUnit(t);
        return `<div class="csb-item">
            <div class="csb-label">${escapeHtml(t.dataset.bar)}</div>
            <div class="csb-value">${escapeHtml(v ? v.textContent : "")}${unit ? `<span class="csb-unit">&nbsp;${unit}</span>` : ""}</div>
          </div>`;
      }).join("") +
      `<button type="button" class="csb-jump">Results</button>`;

    card = shown[0].closest(".card");
    cards = shown.map((t) => t.closest(".card")).filter(Boolean);
    bar.querySelector(".csb-jump").addEventListener("click", () => {
      // The next answer card down the page, else the nearest one above: on PU,
      // below both steps the jump goes back to Step 2, not all the way to Step 1.
      const next = cards.find((c) => c.getBoundingClientRect().top > 0) || cards[cards.length - 1];
      if (!next) return;
      next.scrollIntoView({ behavior: scrollMotion(), block: "start" });
      // Bring keyboard and screen-reader focus along, so Tab continues from the results, not the bar.
      if (!next.hasAttribute("tabindex")) next.setAttribute("tabindex", "-1");
      next.focus({ preventScroll: true });
    });

    hookScroll();
    apply();
  }

  return { refresh: refresh };
})();

// A catalyst, ligand, photocatalyst or initiator with no molecular weight or no
// equivalents printed "0 µg" or "n/a" as an amount to weigh. Returns the fields
// at fault, for the parts of the recipe that are switched on.
const SECONDARY_INPUT_MSG = "Enter a molecular weight and an amount above zero for each catalyst, ligand or initiator in the recipe, or untick it to leave it out.";
function secondaryInputErrors(prefix, secondary) {
  const on = (s) => !!$(`${prefix}-${s}`) && $(`${prefix}-${s}`).checked;
  let need = [];
  if (secondary === "atrp" && on("cat-enable")) need = ["cat-mw", "cat-eq", "lig-mw", "lig-eq"];
  else if (secondary === "raft" && on("pet-toggle")) need = ["pet-mw", "pet-ppm"];
  else if (secondary === "raft" && on("cat-enable")) need = ["cat-mw", "cat-ratio"];
  return need.filter((f) => !(parseFloat($(`${prefix}-${f}`).value) > 0)).map((f) => `${prefix}-${f}`);
}

function renderResults(cfg, core, ctx) {
  const id = cfg.id;
  const body = $(`${id}-results-body`);

  if (core.error) {
    body.innerHTML = `<div class="error-msg">${core.error}</div>`;
    summaryBar.refresh();
    return;
  }
  const secBad = secondaryInputErrors(id, cfg.secondary);
  if (secBad.length) {
    markInvalid($(`panel-${id}`), secBad.map((f) => [f, false]));
    body.innerHTML = `<div class="error-msg">${SECONDARY_INPUT_MSG}</div>`;
    summaryBar.refresh();
    return;
  }

  let secondaryRows = "";
  let secondaryStats = "";
  let sec = null;
  const stockComponents = [];   // everything weighable, checked for tiny masses

  if (cfg.secondary === "atrp") {
    const enable = $(`${id}-cat-enable`).checked;
    if (enable) {
      const catMw = parseFloat($(`${id}-cat-mw`).value);
      const catEq = parseFloat($(`${id}-cat-eq`).value) || 0;
      const ligMw = parseFloat($(`${id}-lig-mw`).value);
      const ligEq = parseFloat($(`${id}-lig-eq`).value) || 0;
      const catName = $(`${id}-cat-select`).options[$(`${id}-cat-select`).selectedIndex].text.split(" (")[0];
      const ligName = $(`${id}-lig-select`).options[$(`${id}-lig-select`).selectedIndex].text.split(" (")[0];
      const nCat = core.nX_mol * catEq;
      const mCat = nCat * catMw;
      const nLig = core.nX_mol * ligEq;
      const mLig = nLig * ligMw;
      secondaryRows += `<tr><td>${catName}</td><td class="num">${fmtMol(nCat)}</td><td class="num">${fmtMass(mCat)}</td><td class="num"></td></tr>`;
      secondaryRows += `<tr><td>${ligName}</td><td class="num">${fmtMol(nLig)}</td><td class="num">${fmtMass(mLig)}</td><td class="num"></td></tr>`;
      sec = { catName, mCat, ligName, mLig };
      stockComponents.push({ name: catName, massG: mCat }, { name: ligName, massG: mLig });
      // Low-copper ATRP papers quote Cu as molar ppm of monomer, not per initiator.
      if (nCat > 0 && core.nM_mol > 0) {
        secondaryStats += `<div class="stat"><div class="label">Cu loading</div><div class="value">${fmtNum(nCat / core.nM_mol * 1e6)}&nbsp;ppm</div><div class="sub">molar, relative to monomer; ARGET and ICAR ATRP run at about 10&ndash;100&nbsp;ppm</div></div>`;
      }
    }
  } else if (cfg.secondary === "raft") {
    const petOn = $(`${id}-pet-toggle`) && $(`${id}-pet-toggle`).checked;
    if (petOn) {
      const petMw = parseFloat($(`${id}-pet-mw`).value);
      const ppm = parseFloat($(`${id}-pet-ppm`).value) || 0;
      const petIdx = Number($(`${id}-pet-select`).value);
      const petItem = PET_PHOTOCATALYSTS[petIdx];
      const petName = $(`${id}-pet-select`).options[$(`${id}-pet-select`).selectedIndex].text.split(" (")[0];
      const nPet = core.nM_mol * ppm / 1e6;
      const mPet = nPet * petMw;
      secondaryRows += `<tr><td>${petName} (photocatalyst)</td><td class="num">${fmtMol(nPet)}</td><td class="num">${fmtMass(mPet)}</td><td class="num"></td></tr>`;
      sec = {
        petName, mPet, petPpm: ppm,
        petLight: petItem ? petItem.light : "an appropriate visible LED",
        petStock: planStockSolution(mPet, getStockPrefs()),
      };
      stockComponents.push({ name: `${petName} (photocatalyst)`, massG: mPet });
    } else if ($(`${id}-cat-enable`).checked) {
      const initMw = parseFloat($(`${id}-cat-mw`).value);
      const ratio = parseFloat($(`${id}-cat-ratio`).value) || 1;
      const initName = $(`${id}-cat-select`).options[$(`${id}-cat-select`).selectedIndex].text.split(" (")[0];
      const nInit = core.nX_mol / ratio;
      const mInit = nInit * initMw;
      secondaryRows += `<tr><td>${initName}</td><td class="num">${fmtMol(nInit)}</td><td class="num">${fmtMass(mInit)}</td><td class="num"></td></tr>`;
      sec = { initName, mInit };
      const tC = parseFloat($(`${id}-cat-temp`).value), hours = parseFloat($(`${id}-cat-time`).value);
      Object.assign(sec, { tC, hours });
      const live = raftLivingFraction(RADICAL_INITIATORS[Number($(`${id}-cat-select`).value)], tC, hours, ratio);
      secondaryStats += live
        ? `<div class="stat"><div class="label">Living chains (est.)</div><div class="value">${(live.living * 100).toFixed(live.living > 0.995 ? 1 : 0)}%</div><div class="sub">${(live.spent * 100).toFixed(0)}% of the initiator spent after ${fmtNum(hours)} h at ${fmtNum(tC)}&nbsp;&deg;C; f = 0.5, worst-case termination</div></div>`
        : `<div class="stat"><div class="label">Living chains (est.)</div><div class="value">&mdash;</div><div class="sub">needs an initiator with a known decomposition rate, a temperature and a time</div></div>`;
      if (live) secondaryStats += initiatorRateNote(RADICAL_INITIATORS[Number($(`${id}-cat-select`).value)], initName, tC, hours, live.spent);
      stockComponents.push({ name: initName, massG: mInit });
    }
  } else if (cfg.secondary === "romp") {
    const loadingPct = 100 / core.R;
    secondaryStats += `
      <div class="stat">
        <div class="label">Catalyst loading</div>
        <div class="value">${fmtNum(loadingPct)} mol%</div>
        <div class="sub">relative to monomer</div>
      </div>`;
  }

  const monomerName = $(`${id}-monomer-select`).options[$(`${id}-monomer-select`).selectedIndex].text.split(" (")[0];
  const agentName = ctx.macroMode
    ? (safeName($(`${id}-agent-macro-name`).value) || cap(cfg.macroTerm))
    : $(`${id}-agent-select`).options[$(`${id}-agent-select`).selectedIndex].text.split(" (")[0];

  const monomerVolRow = ctx.densityM
    ? `<td class="num">${fmtVol((core.massM_g / ctx.densityM))}</td>`
    : `<td class="num"></td>`;

  // Predicted Đ tile. Controlled mechanisms get a live ideal-floor estimate
  // and a deep link that prefills the target DP and conversion in the full
  // predictor; FRP keeps its literature range (the feed ratio does not set Đ).
  const Dfloor = predictDispersityFloor(id, core.R, core.conversion);
  const dispTile = Dfloor != null
    ? `
      <div class="stat stat--muted" title="${escapeHtml("Ideal lower bound from the exchange model. Real Đ usually runs higher (typically " + cfg.typicalDj + "). " + cfg.dispersityNote)}">
        <div class="label">Predicted Đ (ideal floor)</div>
        <div class="value">&asymp; ${Dfloor < 1.1 ? Dfloor.toFixed(3) : Dfloor.toFixed(2)}</div>
        <div class="sub"><a href="dispersity-predictor.html?mech=${DISP_MECH[id]}&dp=${Math.round(core.R)}&conv=${core.conversion.toFixed(2)}">Refine in the dispersity predictor</a></div>
      </div>`
    : `
      <div class="stat stat--muted" title="${escapeHtml(cfg.dispersityNote)}">
        <div class="label">Typical Đ (dispersity)</div>
        <div class="value">${cfg.typicalDj}</div>
        <div class="sub">set by kinetics, not the feed ratio</div>
      </div>`;

  // Hierarchy: the two numbers that answer the question lead, the feed ratio
  // supports them, and the tiles that are context rather than results
  // (a predicted dispersity, a concentration you supplied) recede.
  const statGrid = `
    <div class="stat-grid">
      <div class="stat stat--primary" data-bar="${id === "frp" ? "Feed-ratio Mₙ" : "Predicted Mₙ"}">
        <div class="label">${id === "frp" ? "Feed-ratio Mₙ estimate" : "Predicted Mₙ"} at ${fmtNum(core.conversion * 100)}% conv.</div>
        <div class="value">${fmtNum(core.predictedMn)}</div>
        <div class="sub">${id === "frp" ? 'g/mol, one chain per initiator; real FRP Mₙ is set by kinetics. <a href="radical-kinetics.html">Estimate it from the kinetics</a>' : "g/mol"}</div>
      </div>
      <div class="stat stat--primary" data-bar="Ratio [M]:[X]">
        <div class="label">Target ratio [M]:[X]</div>
        <div class="value">${fmtNum(core.R)}&nbsp;:&nbsp;1</div>
        <div class="sub">${id === "frp" ? "DP only if each initiator made one chain" : "DP at full conversion"}</div>
      </div>
      ${/* at 100% conversion this repeats the tile above it, number for number */ core.conversion < 0.9995 ? `
      <div class="stat">
        <div class="label">Mₙ at full conversion</div>
        <div class="value">${fmtNum(core.theoreticalMnFull)}</div>
        <div class="sub">g/mol</div>
      </div>` : ""}
      ${ctx.macroMode ? `
      <div class="stat">
        <div class="label">New block Mₙ added</div>
        <div class="value">${fmtNum(core.predictedMn - ctx.mwX)}</div>
        <div class="sub">g/mol, at stated conversion</div>
      </div>` : ""}
      ${core.actualConc != null ? `
      <div class="stat stat--muted">
        <div class="label">Monomer concentration</div>
        <div class="value">${fmtNum(core.actualConc)}</div>
        <div class="sub">mol/L</div>
      </div>` : ""}
      ${dispTile}
      ${secondaryStats}
    </div>
  `;

  const volumeRows = core.volTotalL != null ? `
    <tr>
      <td>Solvent (to volume)</td>
      <td class="num"></td>
      <td class="num"></td>
      <td class="num">${core.solventVolumeML != null ? fmtVol(core.solventVolumeML) : `to ${fmtVol(core.volTotalL * 1000)}`}</td>
    </tr>
    <tr>
      <td><strong>Total reaction volume</strong></td>
      <td class="num"></td>
      <td class="num"></td>
      <td class="num"><strong>${fmtVol(core.volTotalL * 1000)}</strong></td>
    </tr>
  ` : "";

  // The agent can also land below weighing range when targeting a high Mn,
  // so it goes through the same check. The monomer only matters in
  // all-reagents mode, and carries its neat volume so a liquid can be called
  // out as syringe-delivered instead of being pointlessly dissolved.
  if (!ctx.macroMode) stockComponents.unshift({ name: agentName, massG: core.massX_g });
  stockComponents.unshift({
    name: monomerName,
    massG: core.massM_g,
    neatVolML: ctx.densityM ? core.massM_g / ctx.densityM : null,
  });

  const stockPrefs = getStockPrefs();
  const stockHTML = stockSolutionsHTML(id, stockComponents, stockPrefs, core.volTotalL);

  const recipeText = buildRecipeText(cfg, core, ctx, monomerName, agentName, secondaryRows, stockComponents, stockPrefs);
  const procedureSteps = techniqueProcedureSteps(cfg, core, ctx, { monomer: monomerName, agent: agentName }, sec);
  // The steps quote masses, some too small to weigh; point at the stock plan
  // that already covers them (same rule as stockSolutionsHTML).
  const stocked = stockComponents.filter((c) => !(stockPrefs.mode === "all" && c.neatVolML != null) &&
    planStockSolution(c.massG, stockPrefs, stockPrefs.mode === "all")).map((c) => c.name);
  if (stocked.length) {
    const names = stocked.length > 1 ? `${stocked.slice(0, -1).join(", ")} and ${stocked[stocked.length - 1]}` : stocked[0];
    procedureSteps.unshift(`Make up the stock solutions listed above for ${names}; each mass below is what its aliquot delivers.`);
  }

  const agentSel = $(`${id}-agent-select`);
  const cuSel = id === "atrp" && $(`${id}-cat-enable`) && $(`${id}-cat-enable`).checked ? $(`${id}-cat-select`) : null;
  const rompCat = id === "romp" && !ctx.macroMode && agentSel ? cfg.agents[Number(agentSel.value)] : null;
  const catNote = catalystNotes(id, cuSel && (ATRP_CU_SOURCES[Number(cuSel.value)] || {}).name, rompCat && rompCat.name);
  const agentNote = (id === "raft" && !ctx.macroMode && agentSel ? raftAgentNote(monomerName, cfg.agents[Number(agentSel.value)]) : "") +
    techniqueMonomerNote(id, monomerName) + catNote +
    (id === "atrp" && !ctx.macroMode ? atrpInitiatorNote(monomerName, agentName) : "") +
    (id === "frp" && /persulfate/i.test(agentName) ? `<p class="guide-note calc-advice"><strong>Initiator note:</strong> ${escapeHtml(agentName)} dissolves in water, not in organic monomers or solvents. Use it for aqueous solution polymerization of a water-soluble monomer; for a water-insoluble one such as styrene, that is an emulsion, which the <a href="#em">Emulsion tab</a> plans.</p>` : "");

  body.innerHTML = `
    ${statGrid}
    ${agentNote}
    <div class="table-scroll">
    <table class="recipe recipe-data">
      <thead><tr><th>Component</th><th>Amount</th><th>Mass</th><th>Volume</th></tr></thead>
      <tbody>
        <tr><td>${nameBreaks(monomerName)}</td><td class="num">${fmtMol(core.nM_mol)}</td><td class="num">${fmtMass(core.massM_g)}</td>${monomerVolRow}</tr>
        <tr><td>${nameBreaks(agentName)}</td><td class="num">${fmtMol(core.nX_mol)}</td><td class="num">${fmtMass(core.massX_g)}</td><td class="num"></td></tr>
        ${secondaryRows}
        ${volumeRows}
      </tbody>
    </table>
    </div>
    ${stockHTML}
    ${procedureBlock(cfg.label, procedureSteps, false)}
    <div class="actions">
      <button class="copy-btn" id="${id}-copy-btn">Copy recipe as text</button>
    </div>
  `;

  // recalc lives in wirePanel's closure, not here; the panel element carries
  // a reference to it so the re-render can be triggered from this scope.
  wireStockPrefInputs(id, () => {
    const panel = $(`panel-${id}`);
    if (panel && panel._recalc) panel._recalc();
  });

  const copyBtn = $(`${id}-copy-btn`);
  copyBtn.addEventListener("click", () => copyWithFeedback(copyBtn, recipeText + adviceText(panelAdvice(id))));

  summaryBar.refresh();
}

function buildRecipeText(cfg, core, ctx, monomerName, agentName, secondaryRowsHTML, stockComponents, stockPrefs) {
  const lines = [];
  lines.push(`${cfg.label} recipe, target Mₙ ${fmtNum(core.theoreticalMnFull)} g/mol (ratio ${fmtNum(core.R)}:1)`);
  if (cfg.id === "frp") lines.push(`Feed-ratio Mₙ estimate at ${fmtNum(core.conversion * 100)}% conversion: ${fmtNum(core.predictedMn)} g/mol (one chain per initiator; real FRP Mₙ is set by kinetics)`);
  // at full conversion this repeats the target in the line above, as on screen
  else if (core.conversion < 0.9995) lines.push(`Predicted Mₙ at ${fmtNum(core.conversion * 100)}% conversion: ${fmtNum(core.predictedMn)} g/mol`);
  lines.push("");
  lines.push(`${monomerName}: ${fmtMol(core.nM_mol)}, ${fmtMass(core.massM_g)}${ctx.densityM ? `, ${fmtVol(core.massM_g / ctx.densityM)}` : ""}`);
  lines.push(`${agentName}: ${fmtMol(core.nX_mol)}, ${fmtMass(core.massX_g)}`);
  const tmp = document.createElement("div");
  // Bare <tr> markup is dropped when parsed into a <div>; it needs a table around it.
  tmp.innerHTML = `<table><tbody>${secondaryRowsHTML}</tbody></table>`;
  tmp.querySelectorAll("tr").forEach((tr) => {
    const tds = tr.querySelectorAll("td");
    lines.push(`${tds[0].textContent}: ${tds[1].textContent}, ${tds[2].textContent}`);
  });
  if (core.volTotalL != null) {
    lines.push(`Solvent (to volume): ${core.solventVolumeML != null ? fmtVol(core.solventVolumeML) : `to ${fmtVol(core.volTotalL * 1000)}`}`);
    lines.push(`Total reaction volume: ${fmtVol(core.volTotalL * 1000)}`);
  }
  if (stockComponents && stockPrefs) {
    const allMode = stockPrefs.mode === "all";
    const stockLines = [];
    const neatLines = [];
    stockComponents.forEach((c) => {
      if (allMode && c.neatVolML != null) {
        neatLines.push(`${c.name}: ${fmtVol(c.neatVolML)} neat by syringe`);
        return;
      }
      const plan = planStockSolution(c.massG, stockPrefs, allMode);
      if (!plan) return;
      stockLines.push(`${c.name}: dissolve ${fmtNum(plan.massMg)} mg in ${fmtNum(plan.volML)} mL (${fmtNum(plan.concMgML)} mg/mL), deliver ${fmtUL(plan.aliquotUL)}`);
    });
    if (stockLines.length) {
      lines.push("");
      lines.push(allMode
        ? "Stock solutions (all reagents):"
        : `Stock solutions (components below ${fmtNum(stockPrefs.minWeighMg)} mg):`);
      stockLines.forEach((l) => lines.push(`  ${l}`));
      neatLines.forEach((l) => lines.push(`  ${l}`));
    }
  }
  return lines.join("\n");
}

/* ---------------------------------------------------------------------
   Suggested experimental procedures
   Rendered under each recipe. These are deliberately generic starting
   points - the disclaimer below is part of the deliverable, not
   boilerplate, and must stay attached wherever a procedure is shown
   (including print).
--------------------------------------------------------------------- */

function disclaimerHTML(extraLead) {
  return `
    <div class="procedure-disclaimer">
      <strong>&#9888;&#65039; Safety &amp; disclaimer:</strong> ${extraLead ? extraLead + " " : ""}This auto-generated outline is a
      generic starting point for planning, provided &ldquo;as is&rdquo; without warranty of any
      kind. It is not a validated procedure, and it knows nothing about the specific hazards
      of your reagents, solvents, scale, or equipment. Before any lab work: read the SDS for
      every chemical involved, follow your institution's safety protocols and waste-disposal
      rules, and have your plan reviewed by someone qualified in your lab. Work in a fume
      hood with appropriate PPE. PolyTechniques and its author accept no liability for how
      this information is used.
    </div>`;
}

function disclaimerCompactHTML() {
  return `
    <div class="procedure-disclaimer procedure-disclaimer-compact">
      <strong>&#9888;&#65039;</strong> Guidance only, provided &ldquo;as is&rdquo;. Verify against
      the SDS and your institution's safety protocols before any lab work.
    </div>`;
}

/* Collapsed by default: the procedure is reference material you read once,
   not something you rescan on every recalculation, and at ~9 steps plus the
   safety block it was pushing the numbers off screen. The step count sits in
   the summary so it still advertises itself. */
function procedureBlock(titleNote, steps, compact, extraLead) {
  return `
    <details class="procedure procedure-fold">
      <summary>
        <span class="procedure-title">Suggested starting procedure${titleNote ? ` <span class="procedure-note">(${titleNote})</span>` : ""}</span>
        <span class="procedure-count">${steps.length} steps</span>
      </summary>
      <ol class="procedure-steps">${steps.map((s) => `<li>${s}</li>`).join("")}</ol>
      ${compact ? disclaimerCompactHTML() : disclaimerHTML(extraLead)}
    </details>`;
}

/* A collapsed <details> does not print its contents, and the procedure is
   exactly the part people carry to the bench. Open everything for printing,
   then put it back so the screen state is unchanged. */
(function keepDetailsInPrint() {
  let reopened = [];
  window.addEventListener("beforeprint", () => {
    reopened = Array.prototype.slice.call(document.querySelectorAll("details:not([open])"));
    reopened.forEach((d) => (d.open = true));
  });
  window.addEventListener("afterprint", () => {
    reopened.forEach((d) => (d.open = false));
    reopened = [];
  });
})();

// A listed reagent name carries a capital ("Styrene", "4-Cyano-4-..."); mid-sentence
// in a procedure it takes lower case. Formulas and abbreviations (CuBr, Me6TREN, AIBN)
// and names after people (Grubbs, Hoveyda) keep theirs.
function prose(name) {
  if (/^[A-Z][a-z]?[A-Z0-9]|^(Grubbs|Hoveyda)/.test(name)) return name;
  return String(name).replace(/^([^A-Za-z]*)([A-Z])(?=[a-z])/, (m, pre, c) => pre + c.toLowerCase());
}

function techniqueProcedureSteps(cfg, core, ctx, names, sec) {
  names = { monomer: prose(names.monomer), agent: prose(names.agent) };
  if (sec) {
    sec = Object.assign({}, sec);
    ["catName", "ligName", "initName", "petName"].forEach((k) => { if (sec[k]) sec[k] = prose(sec[k]); });
  }
  const monomerAmt = `${fmtMass(core.massM_g)}${ctx.densityM ? ` (${fmtVol(core.massM_g / ctx.densityM)})` : ""} of ${names.monomer}`;
  const agentAmt = `${fmtMass(core.massX_g)} of ${names.agent}`;
  const solventStep = core.volTotalL != null
    ? `Add solvent to a total reaction volume of ${fmtVol(core.volTotalL * 1000)}${core.solventVolumeML != null ? ` (roughly ${fmtVol(core.solventVolumeML)} of solvent)` : ""}.`
    : `Add your reaction solvent now if running in solution (this recipe was calculated without a set volume; bulk is also common).`;
  const convTarget = fmtNum(core.conversion * 100);
  const monitorStep = `Pull small aliquots periodically and track conversion against an internal standard (see <a href="conversion-monitoring.html">monitoring conversion</a>); this recipe assumes stopping near ${convTarget}% conversion.`;
  const workupStep = `Precipitate the polymer into a suitable non-solvent, filter or decant, and dry to constant mass under vacuum.`;
  const charStep = `Characterize: M<sub>n</sub> and Đ by GPC, composition and end groups by NMR.`;

  if (cfg.id === "atrp") {
    return [
      `Charge a dry Schlenk flask (or septum-capped vial at small scale) with a stir bar${sec && sec.mCat != null ? `, ${fmtMass(sec.mCat)} of ${sec.catName}, and ${fmtMass(sec.mLig)} of ${sec.ligName}` : " and your copper catalyst / ligand system"}.`,
      ctx.macroMode
        ? `Add ${monomerAmt} (inhibitor removed) and ${agentAmt}, dissolved together.`
        : `Add ${monomerAmt} (inhibitor removed).`,
      solventStep,
      `Seal and degas thoroughly. Three freeze-pump-thaw cycles is standard for ATRP (see the <a href="air-free-technique.html">air-free guide</a>), then backfill with inert gas.`,
      ctx.macroMode
        ? `Place the flask in a bath preheated to your chosen reaction temperature and stir.`
        : `Under positive inert pressure, add ${agentAmt} (separately degassed) by syringe, then place the flask in a bath preheated to your chosen reaction temperature.`,
      monitorStep,
      `Stop the reaction by cooling and exposing to air (oxidizes the Cu(I) activator).`,
      `Remove the copper catalyst by passing a THF or DCM solution of the polymer through a short neutral alumina plug, or stirring with an appropriate resin.`,
      workupStep,
      charStep,
    ];
  }
  if (cfg.id === "raft" && sec && sec.petName) {
    return [
      sec.petStock
        ? `Prepare a photocatalyst stock solution: at ${fmtNum(sec.petPpm)} ppm versus monomer you need ${fmtMass(sec.mPet)} of ${sec.petName}, far too little to weigh. Dissolve ${fmtNum(sec.petStock.massMg)} mg in ${fmtNum(sec.petStock.volML)} mL of your reaction solvent (${fmtNum(sec.petStock.concMgML)} mg/mL) and deliver ${fmtUL(sec.petStock.aliquotUL)} of that stock. Stock solutions of the dyes keep for a while in the dark but make them fresh if precision matters.`
        : `Weigh ${fmtMass(sec.mPet)} of ${sec.petName} (${fmtNum(sec.petPpm)} ppm versus monomer).`,
      `Charge a septum-capped vial with a stir bar, ${agentAmt}, and the photocatalyst aliquot. No thermal initiator is used; the radicals come from photoactivation of the CTA itself, which is why end-group fidelity is so high in PET-RAFT.`,
      `Add ${monomerAmt} (inhibitor removal recommended). Avoid primary amines in the system, with one deliberate exception: adding a tertiary amine such as triethylamine enables a reductive quenching cycle that consumes residual oxygen, letting eosin Y systems run without rigorous degassing.`,
      solventStep,
      `Degas by sparging with nitrogen or argon for 15&ndash;20 min${/eosin|fluorescein/i.test(sec.petName) ? `, or skip it entirely if you took the amine route: ${/eosin/i.test(sec.petName) ? "eosin Y" : "fluorescein"} with triethylamine polymerizes fully open to air under ordinary blue or green LEDs` : ""}. Keep the vial shielded from light until you mean to start. See the <a href="air-free-technique.html#oxygen-tolerant">oxygen tolerance guide</a>.`,
      `Irradiate with ${sec.petLight} at room temperature with stirring, positioning the vial a few centimeters from the source. Chain growth only happens while the light is on, so switching it off pauses the polymerization cleanly and switching back on resumes it.`,
      monitorStep,
      `Stop by switching the light off and exposing to air.`,
      workupStep + ` A retained thiocarbonylthio end group usually leaves the polymer pale yellow to pink, which is normal.`,
      charStep,
    ];
  }
  if (cfg.id === "raft") {
    return [
      `Charge a flask or septum-capped vial with a stir bar, ${agentAmt}${sec && sec.mInit != null ? `, and ${fmtMass(sec.mInit)} of ${sec.initName}` : `, and your radical initiator (CTA : initiator around 5&nbsp;:&nbsp;1 to 10&nbsp;:&nbsp;1 is typical)`}. Azo initiators are the safe default; peroxides and persulfates can oxidize the thiocarbonylthio group.`,
      `Add ${monomerAmt} (inhibitor removal recommended). Avoid primary amines anywhere in the system (monomer functionality, solvent, additives): they cleave the CTA chain end by aminolysis.`,
      solventStep,
      `Degas: sparge with nitrogen or argon for 20&ndash;30 min, or freeze-pump-thaw for more rigor (see the <a href="air-free-technique.html">air-free guide</a>).`,
      (() => {
        // Use the temperature and time entered for the living-chain estimate, so the
        // procedure and the tile describe the same run.
        const ini = RADICAL_INITIATORS[Number(($("raft-cat-select") || {}).value)];
        // No initiator in the recipe (sec unset): don't quote the unused selection's range.
        if (!sec || !isFinite(sec.tC)) return `Place in a bath preheated for the initiator, ${initiatorTempPhrase(sec ? ini : null)}, and stir.`;
        return `Place in a bath preheated to ${fmtNum(sec.tC)}&nbsp;&deg;C and stir${sec.hours > 0 ? ` for about ${fmtNum(sec.hours)} h` : ""}${ini && ini.t10 != null ? ` (${sec.initName}'s 10-hour half-life temperature is ${ini.t10}&nbsp;&deg;C)` : ""}.`;
      })(),
      monitorStep,
      `Stop by cooling and exposing to air. Don't leave the reaction hot long after conversion plateaus; continued radical generation with no monomer left degrades the thiocarbonylthio end groups and accumulates dead chains.`,
      workupStep + ` A retained thiocarbonylthio end group usually leaves the polymer pale yellow to pink, which is normal.`,
      charStep,
    ];
  }
  if (cfg.id === "romp") {
    return [
      `In a glovebox, or on a Schlenk line under inert gas, dissolve ${monomerAmt} in dry, degassed solvent (DCM and THF are common). ${core.volTotalL != null ? `Target a total volume near ${fmtVol(core.volTotalL * 1000)}.` : ""}`,
      `Separately dissolve ${agentAmt} in a small amount of the same dry, degassed solvent.`,
      `Add the catalyst solution to the stirred monomer solution in one quick portion at room temperature.`,
      `Monitor conversion. ROMP of strained monomers is often complete within minutes to an hour (see <a href="conversion-monitoring.html">monitoring conversion</a>).`,
      // Ethyl vinyl ether: 72.11 g/mol, 0.753 g/mL.
      `Quench with a large excess of ethyl vinyl ether (roughly 100 equivalents versus catalyst${core.nX_mol > 0 ? `, about ${fmtVol(+(core.nX_mol * 100 * 72.11 / 0.753).toPrecision(2))}` : ""}) and stir 15&ndash;30 min to cap the chain ends.`,
      workupStep,
      charStep,
    ];
  }
  // FRP
  return [
    `Charge a flask with a stir bar, ${monomerAmt} (inhibitor removed), and ${agentAmt}.`,
    solventStep,
    `Degas by sparging with nitrogen or argon for 15&ndash;30 min (freeze-pump-thaw for more rigor).`,
    `Heat with stirring to ${initiatorTempPhrase(ctx.macroMode ? null : RADICAL_INITIATORS[Number(($("frp-agent-select") || {}).value)])}.`,
    monitorStep + ` Watch the exotherm in bulk or concentrated runs, since conventional FRP can autoaccelerate (Trommsdorff effect). A plateau short of the target has two usual causes: the initiator is spent (dead-end polymerization; use a longer-lived initiator or add a second charge), or, in bulk below the polymer's T<sub>g</sub>, the mixture has vitrified.`,
    `Stop by cooling and exposing to air.`,
    workupStep,
    charStep,
  ];
}

/* ---------------------------------------------------------------------
   Polyurethane (two-step prepolymer route)
   Step 1 caps a polyol with excess diisocyanate at a set NCO:OH ratio;
   step 2 doses a chain extender against the prepolymer's %NCO. All the
   arithmetic is equivalents-based, and step 2 accepts a measured %NCO
   (e.g. from in-line IR against a calibration) in place of the theoretical value.
--------------------------------------------------------------------- */

const PU_NCO_MW = 42.02; // molecular weight of one NCO group
const PU_KOH = 56100;    // mg KOH per mol, for OH-number conversion

const PU_POLYOLS = [
  { name: "PTMEG 2000", ohn: 56.1, f: 2 },
  { name: "PTMEG 1000", ohn: 112.2, f: 2 },
  { name: "PPG 2000", ohn: 56.1, f: 2 },
  { name: "PPG 1000", ohn: 112.2, f: 2 },
  { name: "PCL diol 2000", ohn: 56.1, f: 2 },
  { name: "Polyester adipate diol 2000", ohn: 56.1, f: 2 },
  { name: "PEG 1000", ohn: 112.2, f: 2 },
  { name: "HTPB (R-45 type)", ohn: 46.6, f: 2.4 },
  { name: "Custom (enter values below)", ohn: null, f: null },
];

const PU_DIISOS = [
  { name: "MDI (4,4'-)", eq: 125.13, mw: 250.26, nco: 33.6, note: "Solid, melts ~40 °C; handle melted under dry N₂" },
  { name: "TDI (80/20)", eq: 87.08, mw: 174.16, nco: 48.3, note: "High vapor pressure, a serious inhalation hazard" },
  { name: "IPDI", eq: 111.14, mw: 222.28, nco: 37.8, note: "Aliphatic, UV-stable products; slow, usually catalyzed" },
  { name: "HDI", eq: 84.10, mw: 168.20, nco: 50.0, note: "Aliphatic; monomer is volatile and hazardous" },
  { name: "H12MDI (Desmodur W)", eq: 131.18, mw: 262.35, nco: 32.0, note: "Aliphatic, low viscosity" },
  { name: "Custom (enter value below)", eq: null, mw: null, nco: null, note: "" },
];

const PU_CATALYSTS = [
  { name: "None", pct: null, note: "" },
  { name: "DBTDL (dibutyltin dilaurate)", pct: 0.02, note: "The standard tin gelation catalyst; strongly selective for NCO-OH. An organotin, increasingly regulated" },
  { name: "Stannous octoate (T-9)", pct: 0.05, note: "Common in castables and foams; less hydrolytically stable than DBTDL" },
  { name: "DABCO (TEDA, tertiary amine)", pct: 0.1, note: "Amine catalyst; also accelerates the water-NCO side reaction, so keep everything rigorously dry" },
  { name: "Bismuth neodecanoate", pct: 0.1, note: "Lower-toxicity tin alternative with good gelation selectivity" },
  { name: "Zinc octoate", pct: 0.2, note: "Mild; often paired with an amine or used in tin-free systems" },
  { name: "Custom (enter wt% below)", pct: null, note: "" },
];

const PU_EXTENDERS = [
  { name: "1,4-Butanediol (BDO)", eq: 45.06, mw: 90.12, type: "diol", note: "The workhorse urethane extender" },
  { name: "Ethylene glycol", eq: 31.03, mw: 62.07, type: "diol", note: "Higher hard-segment density than BDO" },
  { name: "1,6-Hexanediol", eq: 59.09, mw: 118.17, type: "diol", note: "Softer hard segments, better hydrolysis resistance" },
  { name: "Glycerol", eq: 30.70, mw: 92.09, type: "triol", note: "f = 3: crosslinker, not a linear extender" },
  { name: "Trimethylolpropane (TMP)", eq: 44.72, mw: 134.17, type: "triol", note: "f = 3: crosslinker, not a linear extender" },
  { name: "MOCA (diamine)", eq: 133.58, mw: 267.16, type: "amine", note: "Forms urea hard segments (urethane-urea). Suspected human carcinogen, strict handling controls required" },
  { name: "DETDA / Ethacure 100 (diamine)", eq: 89.14, mw: 178.27, type: "amine", note: "Liquid aromatic diamine, fast, with a short pot life" },
  { name: "Custom (enter value below)", eq: null, mw: null, type: "diol", note: "" },
];

function puFmt(n, digits) {
  if (!isFinite(n)) return "n/a";
  if (n === 0) return "0";
  const abs = Math.abs(n);
  if (abs >= 10000) return n.toFixed(0);
  if (abs >= 100) return n.toFixed(digits === 0 ? 0 : 1);
  if (abs >= 1) return n.toFixed(digits == null ? 2 : digits);
  return n.toFixed(3);
}

function polyurethaneTemplate() {
  const opts = (list) => list.map((item, i) => `<option value="${i}">${escapeHtml(item.name)}</option>`).join("");
  return `
    <div class="panel-head">
      <div>
        <h2>Polyurethane</h2>
        <p>Two-step prepolymer route: cap a polyol with excess diisocyanate, then chain extend the prepolymer.</p>
      </div>
      <button type="button" class="copy-btn print-btn" onclick="window.print()">Print recipe</button>
    </div>

    ${presetBarHTML("pu")}

    <div class="calc-inputs">
    <div class="card">
      <label class="checkbox-row" style="margin-bottom:0;">
        <input type="checkbox" id="pu-simple-mode">
        <span>Simplified mode: diol-only block copolymer, molecular weights only</span>
      </label>
    </div>

    <div class="card">
      <h3>Step 1: Prepolymer (capping)</h3>
      <div class="grid">
        <div class="field">
          <label for="pu-polyol-select">Polyol (diol)</label>
          <select id="pu-polyol-select">${opts(PU_POLYOLS)}</select>
          <span class="hint pu-advanced-only">Autofills OH number and functionality; edit freely</span>
          <span class="hint pu-simple-only">Autofills Mₙ; edit freely</span>
        </div>
        <div class="field pu-advanced-only">
          <label for="pu-ohn">OH number (mg KOH/g)</label>
          <input type="number" id="pu-ohn" value="56.1" step="any" min="0.1">
          <span class="hint">From the polyol's COA. Eq wt = 56100&nbsp;&divide;&nbsp;OH#</span>
        </div>
        <div class="field pu-advanced-only">
          <label for="pu-f">Functionality (OH per chain)</label>
          <input type="number" id="pu-f" value="2" step="any" min="1">
          <span class="hint">2 for a diol; HTPB is often ~2.2&ndash;2.5</span>
        </div>
        <div class="field pu-simple-only">
          <label for="pu-mn">Polyol Mₙ (g/mol)</label>
          <input type="number" id="pu-mn" value="2000" step="any" min="1">
          <span class="hint">Number-average molecular weight of the diol soft segment</span>
        </div>
        <div class="field">
          <label for="pu-polyol-mass">Polyol mass (g)</label>
          <input type="number" id="pu-polyol-mass" value="100" step="any" min="0">
        </div>
        <div class="field">
          <label for="pu-iso-select">Diisocyanate</label>
          <select id="pu-iso-select">${opts(PU_DIISOS)}</select>
        </div>
        <div class="field pu-advanced-only">
          <label for="pu-iso-eq">Diisocyanate eq wt (g/eq NCO)</label>
          <input type="number" id="pu-iso-eq" value="125.13" step="any" min="1">
          <span class="hint">= 4202&nbsp;&divide;&nbsp;%NCO of the isocyanate</span>
        </div>
        <div class="field pu-simple-only">
          <label for="pu-iso-mw">Diisocyanate MW (g/mol)</label>
          <input type="number" id="pu-iso-mw" value="250.26" step="any" min="1">
          <span class="hint">Molecular weight of the diisocyanate molecule</span>
        </div>
        <div class="field">
          <label for="pu-ratio">NCO : OH capping ratio</label>
          <input type="number" id="pu-ratio" value="2.0" step="any" min="1">
          <span class="hint">1.6&ndash;2.2 typical. Below ~2, some chain coupling during capping is unavoidable; at 2+ more free diisocyanate remains</span>
        </div>
      </div>
    </div>

    <div class="card">
      <h3>Step 2: Chain extension</h3>
      <div class="grid">
        <div class="field">
          <label for="pu-prepoly-mass">Prepolymer mass to extend (g)</label>
          <input type="number" id="pu-prepoly-mass" value="" step="any" min="0">
          <span class="hint">Defaults to the full Step 1 batch; edit if extending a portion</span>
        </div>
        <div class="field pu-advanced-only">
          <label for="pu-nco-measured">%NCO of prepolymer (measured, optional)</label>
          <input type="number" id="pu-nco-measured" value="" step="any" min="0">
          <span class="hint">Leave blank to use the Step 1 theoretical value. For real work, quantify from your in-line IR calibration</span>
        </div>
        <div class="field">
          <label for="pu-ext-select">Chain extender <span class="pu-advanced-only">/ curative</span></label>
          <select id="pu-ext-select"></select>
          <span class="hint" id="pu-ext-note"></span>
        </div>
        <div class="field pu-advanced-only">
          <label for="pu-ext-eq">Extender eq wt (g/eq)</label>
          <input type="number" id="pu-ext-eq" value="45.06" step="any" min="1">
          <span class="hint">MW &divide; number of reactive OH/NH<sub>2</sub> groups</span>
        </div>
        <div class="field pu-simple-only">
          <label for="pu-ext-mw">Extender MW (g/mol)</label>
          <input type="number" id="pu-ext-mw" value="90.12" step="any" min="1">
          <span class="hint">Molecular weight of the diol chain extender</span>
        </div>
        <div class="field">
          <label for="pu-index">Extender index (eq OH per eq NCO)</label>
          <input type="number" id="pu-index" value="0.95" step="any" min="0.1" max="1.5">
          <span class="hint">0.90&ndash;1.00 typical; slightly sub-stoichiometric leaves NCO for allophanate/biuret crosslinking on cure</span>
        </div>
        <div class="field">
          <label for="pu-cat-select">Cure catalyst (optional)</label>
          <select id="pu-cat-select">${PU_CATALYSTS.map((c, i) => `<option value="${i}">${escapeHtml(c.name)}</option>`).join("")}</select>
          <span class="hint" id="pu-cat-note"></span>
        </div>
        <div class="field">
          <label for="pu-cat-pct">Catalyst loading (wt% of final batch)</label>
          <input type="number" id="pu-cat-pct" value="" step="any" min="0" max="5">
          <span class="hint">0.01&ndash;0.2 wt% typical; more catalyst = shorter pot life. The diol and diisocyanate reaction proceeds without a catalyst, and is often run uncatalyzed to suppress side reactions; the catalyst mainly buys rate and pot-life control, not a different product.</span>
        </div>
      </div>
    </div>
    </div><!-- /.calc-inputs -->

    <div class="calc-output">
    <div class="card" id="pu-results">
      <h3>Prepolymer</h3>
      <div class="stat-grid" id="pu-prep-stats"></div>
      <h3 style="margin-top:18px;">Chain extension</h3>
      <div class="stat-grid" id="pu-ext-stats"></div>
    </div>

    <div class="card">
      <div id="pu-procedure"></div>
    </div>
    </div><!-- /.calc-output -->

    <!-- Reading matter spans both columns under the calculator. -->
    <div class="calc-after">
    <div class="card">
      <h3>How this works</h3>
      <div class="pu-advanced-only">
        <p class="guide-note">
          First, <strong>cap</strong> a hydroxyl-terminated polyol with an excess of diisocyanate so every chain end
          becomes an isocyanate (the NCO:OH ratio, typically 1.6&ndash;2.2:1, sets how much free NCO remains). The
          theoretical %NCO below assumes the capping reaction goes to completion, with every polyol OH consumed and
          none left over, which is why measuring the real value in Step 2 matters. Second,
          <strong>chain extend</strong> the NCO-terminated prepolymer with a short diol or diamine, building the hard
          segments and driving molecular weight up. In practice, <strong>measure the real %NCO</strong> of your
          prepolymer before extending by following the isocyanate stretch at ~2270 cm<sup>&minus;1</sup> by in-line IR
          and quantify against a calibration. Side reactions, moisture, and polyol batch variation all pull the real
          value below theory, and Step 2 accepts your measured value for exactly that reason. Although the urethane
          bond forms by addition, with no small molecule split off, the chain still builds by step-growth, so its
          molecular weight is set by the Step 2 stoichiometry (the Carothers limit X<sub>n</sub> = (1 + r) &divide; (1 &minus; r),
          with r the equivalents ratio). That is the deeper reason the extender index has to sit close to 1.00: a
          couple percent off stoichiometry caps how high Mₙ can climb, quite apart from leaving free NCO for
          allophanate/biuret crosslinking.
        </p>
        <div class="guide-formula">
          <span class="eq">Polyol eq wt = 56100 &divide; OH#</span> <span class="eq">Diisocyanate eq wt = 4202 &divide; %NCO</span> <span class="eq">%NCO<sub>prepolymer</sub> = 4202 &times; (eq NCO &minus; eq OH) &divide; total mass</span>
        </div>
        <p class="guide-note" style="margin-top:8px;">
          OH# and %NCO are read directly off your polyol and isocyanate certificates of analysis. Nothing here is titrated as part of this synthesis. 56100 and 4202 are just the standard conversion constants for turning those two reporting conventions into equivalent weight (100 &times; 42.02, the molecular weight of the &minus;NCO group itself, for the isocyanate side).
        </p>
      </div>
      <div class="pu-simple-only">
        <p class="guide-note">
          A segmented polyurethane block copolymer, built the same two-step way, using molecular weights directly
          for every reagent. First, <strong>cap</strong> a diol (the soft segment, given as an Mₙ) with
          excess diisocyanate so both chain ends become isocyanates. Second, <strong>chain extend</strong> with a
          short diol to consume the leftover isocyanate, building the hard segment and driving up molecular weight.
          Follow the reaction by in-line IR (isocyanate stretch at ~2270 cm<sup>&minus;1</sup>) if you have the setup for it.
        </p>
        <div class="guide-formula">
          <span class="eq">Polyol eq wt = Mₙ &divide; 2</span> <span class="eq">Diisocyanate eq wt = MW &divide; 2</span> <span class="eq">Extender eq wt = MW &divide; 2</span>
        </div>
        <p class="guide-note" style="margin-top:8px;">
          Dividing by 2 assumes every reagent here is difunctional (a linear diol soft segment, a diisocyanate, and a diol chain extender), which is exactly what a segmented block copolymer needs.
        </p>
      </div>
    </div>

    <div class="card pu-advanced-only reference-card">
      <h3>Reference data</h3>
      <p class="guide-note">Typical values for common building blocks. Always use the certificate of analysis for your actual lot, since OH number and %NCO vary batch to batch, and that variation is exactly why measured %NCO beats theoretical for the extension step.</p>
      <div class="table-scroll">
        <table class="recipe">
          <thead><tr><th>Diisocyanate</th><th>Eq wt (g/eq)</th><th>%NCO</th><th>Notes</th></tr></thead>
          <tbody>${PU_DIISOS.filter((d) => d.eq).map((d) =>
            `<tr><td>${d.name}</td><td class="num">${d.eq.toFixed(2)}</td><td class="num">${d.nco.toFixed(1)}</td><td>${d.note}</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
      <div class="table-scroll" style="margin-top:14px;">
        <table class="recipe">
          <thead><tr><th>Extender</th><th>Eq wt (g/eq)</th><th>Type</th><th>Notes</th></tr></thead>
          <tbody>${PU_EXTENDERS.filter((e) => e.eq).map((e) =>
            `<tr><td>${e.name}</td><td class="num">${e.eq.toFixed(2)}</td><td>${e.type}</td><td>${e.note}</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
      <div class="table-scroll" style="margin-top:14px;">
        <table class="recipe">
          <thead><tr><th>Cure catalyst</th><th>Typical loading (wt%)</th><th>Notes</th></tr></thead>
          <tbody>${PU_CATALYSTS.filter((c) => c.pct).map((c) =>
            `<tr><td>${c.name}</td><td class="num">${c.pct}</td><td>${c.note}</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>

    <div class="card pu-simple-only reference-card">
      <h3>Reference data</h3>
      <p class="guide-note">Typical molecular weights for common building blocks. Always use the certificate of analysis for your actual lot.</p>
      <div class="table-scroll">
        <table class="recipe">
          <thead><tr><th>Diisocyanate</th><th>MW (g/mol)</th><th>Notes</th></tr></thead>
          <tbody>${PU_DIISOS.filter((d) => d.mw).map((d) =>
            `<tr><td>${d.name}</td><td class="num">${d.mw.toFixed(2)}</td><td>${d.note}</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
      <div class="table-scroll" style="margin-top:14px;">
        <table class="recipe">
          <thead><tr><th>Diol extender</th><th>MW (g/mol)</th><th>Notes</th></tr></thead>
          <tbody>${PU_EXTENDERS.filter((e) => e.mw && e.type === "diol").map((e) =>
            `<tr><td>${e.name}</td><td class="num">${e.mw.toFixed(2)}</td><td>${e.note}</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
      <div class="table-scroll" style="margin-top:14px;">
        <table class="recipe">
          <thead><tr><th>Cure catalyst</th><th>Typical loading (wt%)</th><th>Notes</th></tr></thead>
          <tbody>${PU_CATALYSTS.filter((c) => c.pct).map((c) =>
            `<tr><td>${c.name}</td><td class="num">${c.pct}</td><td>${c.note}</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>
    </div><!-- /.calc-after -->
  `;
}

function wirePolyurethanePanel() {
  let prepolyMassDirty = false;

  function isSimple() { return $("pu-simple-mode").checked; }

  // In simple mode only difunctional diol extenders make sense (no amine/triol
  // curatives), so the dropdown gets rebuilt with a filtered option list
  // whenever the mode toggles. Falls back to index 0 if the previous
  // selection doesn't exist in the new list.
  function populateExtenderSelect() {
    const sel = $("pu-ext-select");
    const prevValue = sel.value;
    const indices = PU_EXTENDERS.map((e, i) => i).filter((i) => !isSimple() || PU_EXTENDERS[i].type === "diol");
    sel.innerHTML = indices.map((i) => `<option value="${i}">${escapeHtml(PU_EXTENDERS[i].name)}</option>`).join("");
    sel.value = indices.includes(parseInt(prevValue, 10)) ? prevValue : String(indices[0]);
  }

  function applyExtenderDefaults() {
    const e = PU_EXTENDERS[parseInt($("pu-ext-select").value, 10)];
    if (!e) return;
    if (e.eq != null) $("pu-ext-eq").value = e.eq;
    if (e.mw != null) $("pu-ext-mw").value = e.mw;
    $("pu-ext-note").textContent = e.note || "";
  }

  function recalcPu() {
    const simple = isSimple();
    const mPolyol = parseFloat($("pu-polyol-mass").value);
    const ratio = parseFloat($("pu-ratio").value);
    const prepStats = $("pu-prep-stats");
    // These messages list several fields; marking the failing ones says which to fix.
    const mark = (checks) => markInvalid($("panel-pu"), checks);
    mark([]);

    let f, eqwtPolyol;
    if (simple) {
      f = 2;
      const mn = parseFloat($("pu-mn").value);
      if (!(mn > 0)) {
        mark([["pu-mn", false]]);
        prepStats.innerHTML = '<div class="error-msg">Enter a polyol Mₙ, polyol mass, diisocyanate MW, and an NCO:OH ratio &ge; 1.</div>';
        $("pu-ext-stats").innerHTML = ""; $("pu-procedure").innerHTML = "";
        return;
      }
      eqwtPolyol = mn / 2;
    } else {
      const ohn = parseFloat($("pu-ohn").value);
      f = parseFloat($("pu-f").value);
      if (!(ohn > 0) || !(f >= 1)) {
        mark([["pu-ohn", ohn > 0], ["pu-f", f >= 1]]);
        prepStats.innerHTML = '<div class="error-msg">Enter an OH number, functionality &ge; 1, polyol mass, diisocyanate eq wt, and an NCO:OH ratio &ge; 1.</div>';
        $("pu-ext-stats").innerHTML = ""; $("pu-procedure").innerHTML = "";
        return;
      }
      eqwtPolyol = PU_KOH / ohn;
    }

    const eqIso = simple ? parseFloat($("pu-iso-mw").value) / 2 : parseFloat($("pu-iso-eq").value);

    if (!(mPolyol > 0) || !(eqIso > 0) || !(ratio >= 1)) {
      mark([["pu-polyol-mass", mPolyol > 0], [simple ? "pu-iso-mw" : "pu-iso-eq", eqIso > 0], ["pu-ratio", ratio >= 1]]);
      prepStats.innerHTML = `<div class="error-msg">Enter a polyol mass, diisocyanate ${simple ? "MW" : "eq wt"}, and an NCO:OH ratio &ge; 1.</div>`;
      $("pu-ext-stats").innerHTML = ""; $("pu-procedure").innerHTML = "";
      return;
    }

    // ---- Step 1: capping ----
    const polyolMn = eqwtPolyol * f;
    const eqOH = mPolyol / eqwtPolyol;
    const eqNCO = eqOH * ratio;
    const mIso = eqNCO * eqIso;
    const mPrepTotal = mPolyol + mIso;
    const freeNCOeq = eqNCO - eqOH;
    const theoNCO = (PU_NCO_MW * freeNCOeq / mPrepTotal) * 100;
    const isoMassFraction = mIso / mPrepTotal;
    const idealMn = polyolMn + f * (2 * eqIso);

    prepStats.innerHTML =
      `<div class="stat stat--primary" data-bar="Diisocyanate"><div class="label">Diisocyanate to charge</div><div class="value">${puFmt(mIso, 2)} g</div><div class="sub">${puFmt(eqNCO * 1000, 1)} meq NCO at ${puFmt(ratio, 2)}&nbsp;:&nbsp;1</div></div>` +
      `<div class="stat"><div class="label">Polyol eq wt</div><div class="value">${puFmt(eqwtPolyol, 1)}</div><div class="sub">g/eq OH; Mₙ &asymp; <span data-mn="${polyolMn}" data-mn-unit>${puFmt(polyolMn, 0)} g/mol</span> at f = ${puFmt(f, 2)}</div></div>` +
      `<div class="stat"><div class="label">OH equivalents</div><div class="value">${puFmt(eqOH * 1000, 1)}</div><div class="sub">meq, from ${puFmt(mPolyol, 1)} g polyol</div></div>` +
      (simple
        ? `<div class="stat"><div class="label">Free NCO remaining</div><div class="value">${puFmt(freeNCOeq * 1000, 1)}</div><div class="sub">meq, in ${puFmt(mPrepTotal, 1)} g prepolymer at 100% OH conversion</div></div>`
        : `<div class="stat"><div class="label">Theoretical %NCO</div><div class="value">${puFmt(theoNCO, 2)}%</div><div class="sub">of ${puFmt(mPrepTotal, 1)} g prepolymer at 100% OH conversion; confirm by dibutylamine back-titration (ASTM D2572) or in-line IR</div></div>`) +
      `<div class="stat"><div class="label">Idealized capped adduct Mₙ</div><div class="value">${puFmt(idealMn, 0)}</div><div class="sub">g/mol${ratio < 2 ? "; ratio &lt; 2: real Mₙ runs higher from chain coupling" : "; real prepolymer also contains free diisocyanate"}</div></div>`;

    // A polyol above f = 2 branches. With every OH reacted, Flory-Stockmayer
    // (r = OH/NCO, f_NCO = 2) puts the prepolymer at its gel point when
    // NCO:OH = f - 1: 1.4 for HTPB at 2.4, 2 for a triol. Past capping, the
    // extended product is a network either way.
    if (f > 2) {
      const crit = f - 1;
      prepStats.innerHTML += `<p class="guide-note calc-advice" style="grid-column:1/-1;">${ratio <= crit
        ? `<strong>Gel risk:</strong> at polyol functionality ${puFmt(f, 2)} the prepolymer itself reaches its gel point by full OH conversion unless NCO:OH is above ${puFmt(crit, 2)}&nbsp;:&nbsp;1 (Flory&ndash;Stockmayer); ${puFmt(ratio, 2)}&nbsp;:&nbsp;1 is not. Raise the ratio.`
        : `<strong>Network former:</strong> polyol functionality ${puFmt(f, 2)} is above 2, so the chain-extended product crosslinks into a thermoset rather than a melt-processable elastomer. The prepolymer stays below its gel point at this ratio (it needs NCO:OH above ${puFmt(crit, 2)}&nbsp;:&nbsp;1).`}</p>`;
    }

    // Keep step 2's default mass in sync until the user edits it
    if (!prepolyMassDirty) $("pu-prepoly-mass").value = puFmt(mPrepTotal, 2);
    if (!simple) $("pu-nco-measured").placeholder = `${puFmt(theoNCO, 2)} (theoretical)`;

    // ---- Step 2: chain extension ----
    const mPre = parseFloat($("pu-prepoly-mass").value);
    const measured = simple ? NaN : parseFloat($("pu-nco-measured").value);
    const usingMeasured = !simple && isFinite(measured) && measured > 0;
    // Free-NCO-per-gram of prepolymer, computed once at Step 1 and simply
    // scaled by whatever mass is being extended - this sidesteps %NCO
    // entirely in simple mode while giving the identical result.
    const freeNCOperGram = freeNCOeq / mPrepTotal;
    const pctNCO = usingMeasured ? measured : theoNCO;
    const eqExt = simple ? parseFloat($("pu-ext-mw").value) / 2 : parseFloat($("pu-ext-eq").value);
    const index = parseFloat($("pu-index").value);
    const extStats = $("pu-ext-stats");
    const extSel = PU_EXTENDERS[parseInt($("pu-ext-select").value, 10)] || PU_EXTENDERS[0];

    if (!(mPre > 0) || !(eqExt > 0) || !(index > 0) || (!simple && !(pctNCO > 0))) {
      mark([["pu-prepoly-mass", mPre > 0], [simple ? "pu-ext-mw" : "pu-ext-eq", eqExt > 0], ["pu-index", index > 0], ["pu-nco-measured", simple || pctNCO > 0]]);
      extStats.innerHTML = `<div class="error-msg">Enter a prepolymer mass, an extender ${simple ? "MW" : "eq wt"}, and an index${simple ? "" : ", plus a %NCO &gt; 0"}.</div>`;
      $("pu-procedure").innerHTML = "";
      return;
    }

    const eqNCOavail = simple ? mPre * freeNCOperGram : (mPre * pctNCO / 100) / PU_NCO_MW;
    const eqExtNeeded = eqNCOavail * index;
    const mExt = eqExtNeeded * eqExt;
    const mFinal = mPre + mExt;
    const hardSeg = ((mPre * isoMassFraction) + mExt) / mFinal * 100;

    const catSel = PU_CATALYSTS[parseInt($("pu-cat-select").value, 10)] || PU_CATALYSTS[0];
    const catPct = parseFloat($("pu-cat-pct").value);
    const useCat = catSel.name !== "None" && isFinite(catPct) && catPct > 0;
    const mCat = useCat ? (catPct / 100) * mFinal : 0;
    const catMassText = mCat < 1 ? `${puFmt(mCat * 1000, 1)} mg` : `${puFmt(mCat, 2)} g`;
    const catShort = catSel.name.replace(/ \(.*$/, "");

    extStats.innerHTML =
      `<div class="stat stat--primary" data-bar="Extender"><div class="label">Extender to charge</div><div class="value">${puFmt(mExt, 2)} g</div><div class="sub">${puFmt(eqExtNeeded * 1000, 1)} meq at index ${puFmt(index, 2)}</div></div>` +
      `<div class="stat"><div class="label">NCO to consume</div><div class="value">${puFmt(eqNCOavail * 1000, 1)}</div><div class="sub">meq${simple ? ", from Step 1's free NCO" : `, at ${puFmt(pctNCO, 2)}% NCO (${usingMeasured ? "measured" : "theoretical"})`}</div></div>` +
      `<div class="stat"><div class="label">Final batch mass</div><div class="value">${puFmt(mFinal, 1)} g</div><div class="sub">prepolymer + extender</div></div>` +
      `<div class="stat"><div class="label">Hard segment content</div><div class="value">${puFmt(hardSeg, 1)}%</div><div class="sub">diisocyanate + extender, by mass; soft segment ${puFmt(100 - hardSeg, 1)}%</div></div>` +
      (useCat ? `<div class="stat"><div class="label">${escapeHtml(catShort)} to charge</div><div class="value">${catMassText}</div><div class="sub">${puFmt(catPct, 3)} wt% of final batch</div></div>` : "") +
      // Chemistry warnings as advice notes (amber, copied with the recipe) rather
      // than tiles, which read as results.
      (!simple && extSel.type === "amine" ? `<p class="guide-note calc-advice" style="grid-column:1/-1;"><strong>Urea hard segments:</strong> an amine curative gives a urethane-urea, with faster reaction, shorter pot life and a harder product.</p>` : "") +
      (!simple && extSel.type === "triol" ? `<p class="guide-note calc-advice" style="grid-column:1/-1;"><strong>Crosslinked network:</strong> an f = 3 curative makes this a thermoset, not a linear TPU.</p>` : "") +
      // Excess OH: Carothers with r = 1/index caps how many units can couple.
      (index > 1 ? `<p class="guide-note calc-advice" style="grid-column:1/-1;"><strong>OH-terminated chains:</strong> excess OH caps growth at X<sub>n</sub> &asymp; ${puFmt((1 + 1 / index) / (1 - 1 / index), 0)} units (Carothers, r = 1/index); stay at or below 1.00 for a high-M<sub>n</sub> elastomer.</p>` : "");

    const isoSel = PU_DIISOS[parseInt($("pu-iso-select").value, 10)] || PU_DIISOS[0];
    const polyolSel = PU_POLYOLS[parseInt($("pu-polyol-select").value, 10)] || PU_POLYOLS[0];
    const shortName = (s) => s.replace(/ \(.*$/, "");
    const irStep = simple
      ? `Follow the capping reaction by in-line IR if available: watch the isocyanate stretch at ~2270 cm<sup>&minus;1</sup> decay as the polyol OH is consumed (the urethane carbonyl grows in at ~1700&ndash;1730 cm<sup>&minus;1</sup>), plateauing once capping is complete. Store any unused prepolymer under dry inert gas, since it is moisture-reactive.`
      : `Follow the capping reaction by in-line IR: watch the isocyanate stretch at ~2270 cm<sup>&minus;1</sup> decay as the polyol OH is consumed (the urethane carbonyl grows in at ~1700&ndash;1730 cm<sup>&minus;1</sup>). The step is done when the NCO band plateaus at the level corresponding to the theoretical ${puFmt(theoNCO, 2)}% free NCO. Quantify against your calibration, or titrate a weighed sample by dibutylamine back-titration (ASTM D2572), and enter the measured value in Step 2. Store any unused prepolymer under dry inert gas, since it is moisture-reactive.`;
    const puSteps = [
      `Dry ${puFmt(mPolyol, 1)} g of ${prose(shortName(polyolSel.name))} at 80&ndash;100 &deg;C under vacuum (&lt;1&nbsp;Torr) for 1&ndash;2&nbsp;h, until bubbling stops. Residual water consumes NCO and generates CO<sub>2</sub> bubbles in the final part.`,
      `Cool to 60&ndash;70 &deg;C and blanket with dry nitrogen. Charge ${puFmt(mIso, 2)} g of ${prose(shortName(isoSel.name))}${/^MDI/.test(isoSel.name) ? " (melted first: 4,4'-MDI is a solid that melts near 40 &deg;C)" : ""} with stirring.`,
      `React at 70&ndash;80 &deg;C under dry N<sub>2</sub> for 2&ndash;3 h (aliphatic isocyanates are slower and may need a tin catalyst such as DBTDL at 0.01&ndash;0.05 wt%).`,
      irStep,
      `For chain extension: warm ${puFmt(mPre, 1)} g of prepolymer to 60&ndash;80 &deg;C to lower viscosity, and degas under vacuum until bubble-free.`,
      ...(useCat ? [`Pre-dissolve ${catMassText} of ${prose(shortName(catSel.name))} in the chain extender (or dose it into the degassed prepolymer just before extension). At ${puFmt(catPct, 3)} wt%, expect the pot life to shorten noticeably, so run a small trial batch first.`] : []),
      `Add ${puFmt(mExt, 2)} g of ${prose(shortName(extSel.name))}${/^MOCA/.test(extSel.name) ? " (melted first, at about 110 &deg;C)" : ""} and mix rapidly but thoroughly for 1&ndash;2 min, avoiding air entrainment.${extSel.type === "amine" ? " Amine curatives react fast, so know your pot life before you scale up." : ""}`,
      `Degas briefly if pot life allows, then cast into preheated, release-coated molds.`,
      `Cure (typical: 100 &deg;C for 16 h for aromatic systems; adjust to your chemistry). If the IR probe survives your cure setup, the extension/cure can be followed the same way: the 2270 cm<sup>&minus;1</sup> NCO band decaying to baseline is your endpoint. Post-cure/condition about a week at room temperature before testing.`,
      `Characterize: hardness and tensile after conditioning; confirm full NCO consumption by the absence of the 2270 cm<sup>&minus;1</sup> band; DSC/DMA for the soft-segment T<sub>g</sub> and hard-segment transitions.`,
    ];
    const catHazard = useCat && /DBTDL|octoate|neodecanoate/i.test(catSel.name)
      ? " Organotin and organometallic catalysts (DBTDL, stannous octoate, bismuth/zinc carboxylates) carry their own handling precautions, so avoid skin contact and check your SDS, particularly for organotins."
      : "";
    $("pu-procedure").innerHTML = procedureBlock(
      simple ? "diol-only block copolymer" : "two-step prepolymer route",
      puSteps,
      false,
      "Diisocyanates are potent respiratory and skin sensitizers. Handle them only with proper engineering controls (fume hood, sealed transfers), and note that MOCA is a suspected human carcinogen subject to strict occupational limits." + catHazard
    );
    // The same "Copy recipe as text" the other recipe tabs carry: what to weigh, in order.
    const puText = [
      `Polyurethane recipe (${simple ? "diol-only block copolymer" : "two-step prepolymer route"})`,
      "",
      "Step 1: prepolymer",
      `  ${shortName(polyolSel.name)}: ${puFmt(mPolyol, 1)} g`,
      `  ${shortName(isoSel.name)}: ${puFmt(mIso, 2)} g (NCO:OH ${puFmt(ratio, 2)} : 1)`,
      "",
      `Step 2: chain extension of ${puFmt(mPre, 1)} g prepolymer`,
      `  ${shortName(extSel.name)}: ${puFmt(mExt, 2)} g (index ${puFmt(index, 2)})`,
      ...(useCat ? [`  ${catShort}: ${catMassText} (${puFmt(catPct, 3)} wt%)`] : []),
      "",
      `Final batch: ${puFmt(mFinal, 1)} g`,
    ].join("\n");
    $("pu-procedure").insertAdjacentHTML("beforeend", '<div class="actions"><button type="button" class="copy-btn" id="pu-copy-btn">Copy recipe as text</button></div>');
    const puCopy = $("pu-copy-btn");
    puCopy.addEventListener("click", () => copyWithFeedback(puCopy, puText + adviceText(panelAdvice("pu"))));
  }

  $("pu-simple-mode").addEventListener("change", function () {
    $("panel-pu").classList.toggle("pu-simple", this.checked);
    populateExtenderSelect();
    applyExtenderDefaults();
    recalcPu();
  });

  $("pu-polyol-select").addEventListener("change", function () {
    const p = PU_POLYOLS[parseInt(this.value, 10)];
    if (p && p.ohn != null) {
      $("pu-ohn").value = p.ohn;
      $("pu-f").value = p.f;
      $("pu-mn").value = puFmt((PU_KOH / p.ohn) * p.f, 0);
    }
    recalcPu();
  });
  $("pu-iso-select").addEventListener("change", function () {
    const d = PU_DIISOS[parseInt(this.value, 10)];
    if (d && d.eq != null) { $("pu-iso-eq").value = d.eq; $("pu-iso-mw").value = d.mw; }
    recalcPu();
  });
  $("pu-ext-select").addEventListener("change", function () {
    applyExtenderDefaults();
    recalcPu();
  });
  $("pu-cat-select").addEventListener("change", function () {
    const c = PU_CATALYSTS[parseInt(this.value, 10)];
    if (c) $("pu-cat-pct").value = c.pct != null ? c.pct : "";
    $("pu-cat-note").textContent = c ? c.note : "";
    recalcPu();
  });
  $("pu-prepoly-mass").addEventListener("input", () => { prepolyMassDirty = true; });

  ["pu-ohn", "pu-f", "pu-mn", "pu-polyol-mass", "pu-iso-eq", "pu-iso-mw", "pu-ratio",
   "pu-prepoly-mass", "pu-nco-measured", "pu-ext-eq", "pu-ext-mw", "pu-index", "pu-cat-pct"].forEach((id) => {
    $(id).addEventListener("input", recalcPu);
  });

  populateExtenderSelect();
  applyExtenderDefaults();
  $("pu-cat-note").textContent = PU_CATALYSTS[0].note;
  recalcPu();

  wirePresetBar("pu", () => collectPanelState("pu"), (state) => {
    applyPanelState("pu", state, recalcPu);
    // Restoring sets the selects without their change handlers; bring the reagent notes along (not the eq wts).
    const c = PU_CATALYSTS[parseInt($("pu-cat-select").value, 10)];
    $("pu-cat-note").textContent = c ? c.note : "";
    const e = PU_EXTENDERS[parseInt($("pu-ext-select").value, 10)];
    $("pu-ext-note").textContent = e ? e.note || "" : "";
  });
}

/* ---------------------------------------------------------------------
   Emulsion polymerization
   Micellar (Smith-Ewart) nucleation: a water-soluble initiator (KPS)
   generates radicals in the aqueous phase, which are captured by
   surfactant (SDS) micelles above the CMC to nucleate particles; monomer
   diffuses in from droplets to feed particle growth. Particle number is
   the classic Smith-Ewart scaling estimate - an order-of-magnitude
   planning tool, not a validated prediction. An advanced option layers a
   RAFT or ATRP mediator on top for a controlled/living particle interior.
--------------------------------------------------------------------- */

const EM_NA = 6.02214076e23;

// kpA (L/mol/s) and kpEa (kJ/mol): IUPAC benchmark PLP-SEC Arrhenius fits,
// Hutchinson & Beuermann, Pure Appl. Chem. 2019, 91, 1883, Table 1.
// phiSat: saturation monomer concentration in homopolymer particles at 50 °C
// (Maxwell, Verdurmen & German, Makromol. Chem. 1992, 193, 2677, Table 1:
// 5.3, 6.6, 5.3, 7.0 mol/L) as a volume fraction, using the densities here.
const EM_MONOMERS = [
  { name: "Styrene", mw: 104.15, density: 0.906, polyDensity: 1.05, phiSat: 0.61, kpA: 4.27e7, kpEa: 32.5, sdsArea: 0.47 },
  { name: "Methyl methacrylate", mw: 100.12, density: 0.940, polyDensity: 1.18, phiSat: 0.70, kpA: 2.67e6, kpEa: 22.4, sdsArea: 1.52 },
  { name: "n-Butyl acrylate", mw: 128.17, density: 0.898, polyDensity: 1.08, phiSat: 0.76, kpA: 2.21e7, kpEa: 17.9 },
  { name: "Vinyl acetate", mw: 86.09, density: 0.934, polyDensity: 1.19, phiSat: 0.65, kpA: 1.35e7, kpEa: 20.4 },
  { name: "Custom (enter values below)", mw: null, density: null, polyDensity: null, phiSat: null, kpA: null, kpEa: null },
];
// kp at a temperature in °C, to three significant figures (the fits are good to about 10%).
const emKpAt = (m, tC) => Number((m.kpA * Math.exp(-m.kpEa * 1000 / (8.314462618 * (tC + 273.15)))).toPrecision(3));

const EM_SURFACTANTS = [
  { name: "SDS (sodium dodecyl sulfate)", mw: 288.38, cmc: 8.2, area: 0.47 },
  { name: "Custom (enter values below)", mw: null, cmc: null, area: null },
];

const EM_INITIATORS = [
  { name: "KPS (potassium persulfate)", mw: 270.32 },
  { name: "Custom (enter MW below)", mw: null },
];

// mantissa: decimals in the scientific form (2 gives 4.22 × 10¹⁸).
function emFmt(n, digits, mantissa = 2) {
  if (!isFinite(n)) return "n/a";
  if (n === 0) return "0";
  const abs = Math.abs(n);
  // 4.22 × 10¹⁸ rather than 4.22e+18. Unicode superscripts, not <sup>, so the
  // value still reads right when Copy results takes the tile as plain text.
  if (abs >= 10000 || abs < 1e-3) {
    const [m, e] = n.toExponential(mantissa).split("e");
    const sup = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };
    return m + " × 10" + String(Number(e)).replace(/[-0-9]/g, (c) => sup[c]);
  }
  if (abs >= 100) return n.toFixed(1);
  if (abs >= 1) return n.toFixed(digits == null ? 2 : digits);
  return n.toFixed(3);
}

function emulsionTemplate() {
  const opts = (list) => list.map((item, i) => `<option value="${i}">${escapeHtml(item.name)}</option>`).join("");
  return `
    <div class="panel-head">
      <div>
        <h2>Emulsion polymerization</h2>
        <p>Micellar (Smith-Ewart) nucleation with SDS and KPS: predicted particle number and size, with an advanced option for a RAFT or ATRP mediator.</p>
      </div>
      <button type="button" class="copy-btn print-btn" onclick="window.print()">Print recipe</button>
    </div>

    ${presetBarHTML("em")}

    <div class="calc-inputs">
    <div class="card">
      <h3>Recipe</h3>
      <div class="grid">
        <div class="field">
          <label for="em-monomer-select">Monomer</label>
          <select id="em-monomer-select">${opts(EM_MONOMERS)}</select>
          <span class="hint">Autofills density, polymer density, saturation swelling, and k<sub>p</sub> at the reaction temperature; edit freely</span>
        </div>
        <div class="field">
          <label for="em-monomer-mass">Monomer mass (g)</label>
          <input type="number" id="em-monomer-mass" value="100" step="any" min="0">
        </div>
        <div class="field">
          <label for="em-water-mass">Water mass (g)</label>
          <input type="number" id="em-water-mass" value="300" step="any" min="0">
        </div>
        <div class="field">
          <label for="em-conversion">Target conversion (%)</label>
          <input type="number" id="em-conversion" value="95" step="any" min="1" max="100">
        </div>
        <div class="field">
          <label for="em-surf-select">Surfactant</label>
          <select id="em-surf-select">${opts(EM_SURFACTANTS)}</select>
        </div>
        <div class="field">
          <label for="em-surf-mass">Surfactant mass (g)</label>
          <input type="number" id="em-surf-mass" value="3" step="any" min="0">
        </div>
        <div class="field">
          <label for="em-init-select">Initiator</label>
          <select id="em-init-select">${opts(EM_INITIATORS)}</select>
        </div>
        <div class="field">
          <label for="em-init-mass">Initiator mass (g)</label>
          <input type="number" id="em-init-mass" value="0.3" step="any" min="0">
        </div>
        <div class="field">
          <label for="em-temp">Reaction temperature (&deg;C)</label>
          <input type="number" id="em-temp" value="70" step="any">
          <span class="hint">Sets k<sub>p</sub> for the listed monomers. The initiator half-life below is still yours to enter for this temperature</span>
        </div>
        <div class="field">
          <label for="em-half-life">Initiator half-life at this temperature (h)</label>
          <input type="number" id="em-half-life" value="5" step="any" min="0.01">
          <span class="hint">From your supplier/literature data at your actual temperature and pH; this varies a lot and matters a lot. For KPS buffered near neutral, Kolthoff and Miller measured about 8 h at 70 &deg;C; an unbuffered charge turns acidic and decomposes faster, hence the 5 h default. For a persulfate it rescales when you change the temperature (E<sub>a</sub> about 140 kJ/mol)</span>
        </div>
        <div class="field">
          <label for="em-f">Initiator efficiency, f</label>
          <input type="number" id="em-f" value="1" step="any" min="0.01" max="1">
          <span class="hint">Fraction of radicals generated that successfully initiate; 1 is a common simplifying assumption for aqueous persulfate</span>
        </div>
        <div class="field">
          <label for="em-sek">Smith-Ewart constant, k</label>
          <select id="em-sek">
            <option value="0.53">0.53, upper bound</option>
            <option value="0.37">0.37, lower bound</option>
          </select>
          <span class="hint">Smith-Ewart limits: 0.53 if only micelles capture radicals, 0.37 if growing particles take their share</span>
        </div>
      </div>
    </div>

    <div class="card">
      <label class="checkbox-row" style="margin-bottom:0;">
        <input type="checkbox" id="em-mediator-enable">
        <span>Advanced: add a controlled/living radical mediator (RAFT or ATRP)</span>
      </label>
      <div id="em-mediator-body" class="em-mediator-body" hidden style="margin-top:14px;">
        <div class="grid">
          <div class="field">
            <label for="em-mediator-type">Mediator</label>
            <select id="em-mediator-type">
              <option value="raft">RAFT agent (CTA)</option>
              <option value="atrp">ATRP (initiator + Cu catalyst)</option>
            </select>
            <span class="hint" id="em-mediator-hint"></span>
          </div>
          <div class="field">
            <label for="em-target-dp">Target DP ([M] : [mediator])</label>
            <input type="number" id="em-target-dp" value="200" step="any" min="1">
          </div>
        </div>

        <div class="grid em-mediator-raft" style="margin-top:12px;">
          <div class="field">
            <label for="em-cta-select">RAFT CTA</label>
            <select id="em-cta-select">${opts(RAFT_CTAS)}</select>
          </div>
          <div class="field">
            <label for="em-cta-mw">CTA MW (g/mol)</label>
            <input type="number" id="em-cta-mw" value="${RAFT_CTAS[0].mw}" step="any">
          </div>
          <p class="guide-note calc-advice" style="grid-column:1/-1; margin:0;"><strong>Small CTA in ab initio emulsion:</strong> a low-molecular-weight, water-insoluble RAFT agent like these often gives a red oily layer or coagulum, retardation and lost control, because it partitions poorly between water, droplets and particles. The established route is a water-soluble macro-RAFT agent that grows into amphiphilic blocks and self-assembles into the particles (Ferguson et al., <em>Macromolecules</em> 2005, 38, 2191); miniemulsion, with the CTA in the droplets from the start, is the other.</p>
        </div>

        <div class="grid em-mediator-atrp" style="margin-top:12px;">
          <div class="field">
            <label for="em-atrp-init-select">Alkyl halide initiator</label>
            <select id="em-atrp-init-select">${opts(ATRP_INITIATORS)}</select>
          </div>
          <div class="field">
            <label for="em-atrp-init-mw">Initiator MW (g/mol)</label>
            <input type="number" id="em-atrp-init-mw" value="${ATRP_INITIATORS[0].mw}" step="any">
          </div>
          <div class="field">
            <label for="em-cu-select">Cu source</label>
            <select id="em-cu-select">${opts(ATRP_CU_SOURCES)}</select>
          </div>
          <div class="field">
            <label for="em-cu-mw">Cu source MW (g/mol)</label>
            <input type="number" id="em-cu-mw" value="${ATRP_CU_SOURCES[0].mw}" step="any">
          </div>
          <div class="field">
            <label for="em-cu-eq">Cu : initiator ratio</label>
            <input type="number" id="em-cu-eq" value="1" step="any" min="0">
          </div>
          <div class="field">
            <label for="em-lig-select">Ligand</label>
            <select id="em-lig-select">${opts(ATRP_LIGANDS)}</select>
          </div>
          <div class="field">
            <label for="em-lig-mw">Ligand MW (g/mol)</label>
            <input type="number" id="em-lig-mw" value="${ATRP_LIGANDS[0].mw}" step="any">
          </div>
          <div class="field">
            <label for="em-lig-eq">Ligand : Cu ratio</label>
            <input type="number" id="em-lig-eq" value="1.1" step="any" min="0">
          </div>
        </div>
      </div>
    </div>
    </div><!-- /.calc-inputs -->

    <div class="calc-output">
    <div class="card" id="em-results">
      <h3>Results</h3>
      <div class="stat-grid" id="em-stats"></div>
      <div class="stat-grid" id="em-mediator-stats" style="margin-top:16px;"></div>
    </div>

    <div class="card">
      <div id="em-procedure"></div>
    </div>
    </div><!-- /.calc-output -->

    <!-- Reading matter spans both columns under the calculator. -->
    <div class="calc-after">
    <div class="card">
      <h3>How this works</h3>
      <p class="guide-note">
        Surfactant (SDS) above its critical micelle concentration (CMC) self-assembles into micelles; a
        water-soluble initiator (KPS, potassium persulfate) decomposes thermally in the aqueous phase to generate
        sulfate radical anions. Each adds a few monomer units in the water until the oligoradical is surface-active enough to enter a micelle, which nucleates a particle (Smith-Ewart Interval I).
        Monomer diffuses from larger, surfactant-stabilized droplets through the water phase to feed the growing
        particles (Interval II) until the droplets are exhausted (Interval III). Particle number is set almost
        entirely during nucleation and stays roughly constant afterward, so the final particle size is just the
        total polymer volume divided among however many particles nucleated. Because each particle propagates in
        near isolation between radical entries, that same particle number also sets the chain length, not just the
        rate: more particles means less termination and higher molecular weight. That is why emulsion can deliver
        high rate and high molecular weight at once, and why adding surfactant (more, smaller particles) lifts both,
        whereas more initiator raises the rate but lowers molecular weight, as in a bulk polymerization.
      </p>
      <div class="guide-formula">
        <span class="eq">N &asymp; k (R<sub>i</sub> &divide; &mu;)<sup>0.4</sup> (a<sub>s</sub> &middot; [S])<sup>0.6</sup></span> <span class="eq">(Smith-Ewart, particles per volume of water)</span>
      </div>
      <p class="guide-note" style="margin-top:8px;">
        This is a textbook scaling estimate, not a validated simulation. Treat it as order-of-magnitude and
        useful for trends (more surfactant &rarr; smaller particles, more initiator &rarr; more particles), not as
        an exact prediction. Real particle size depends on agitation, addition method (batch vs. monomer-starved
        feed), electrolyte, trace metals, and impurities, none of which are captured here. Every reference constant
        below (a<sub>s</sub>, k<sub>p</sub>, &phi;<sub>sat</sub>, the initiator half-life) is editable, so use
        your own literature or supplier data where you have it.
      </p>
      <p class="guide-note" style="margin-top:8px;">
        The 0.6 (3/5) power on surfactant is the ideal Smith-Ewart limit, not a fixed law. Once particles nucleate
        and then coagulate, the observed surfactant exponent slides from about 1.2 at low surfactant down to 0.4 at
        high surfactant, one more reason to read this as order-of-magnitude. Styrene, with little radical desorption,
        tracks the ideal 0.6 (and 0.4 on R<sub>i</sub>) dependence most closely; more water-soluble monomers deviate more.
      </p>
      <p class="guide-note" style="margin-top:8px;">
        The Smith-Ewart picture also assumes radicals are captured by micelles, which holds best for styrene (water
        solubility ~0.3 g/L). Well above the CMC even methyl methacrylate (~16 g/L) still nucleates &gt;99%
        micellarly, but nearer the CMC, and for the more water-soluble vinyl acetate (~20&ndash;24 g/L), a real fraction of particles
        nucleate homogeneously in the water phase, so treat the predicted particle number and size for those cases
        as a rougher, lower-confidence estimate.
      </p>
    </div>

    <div class="card reference-card">
      <h3>Reference data</h3>
      <p class="guide-note">Typical literature values. Always verify against your reagent's COA and your own kinetic data where it exists. Half-life values are approximate order-of-magnitude figures, not certified constants. &phi;<sub>sat</sub> is the saturation monomer concentration in homopolymer latex particles at 50&nbsp;&deg;C (Maxwell, Verdurmen &amp; German, <i>Makromol. Chem.</i> 1992, 193, 2677) expressed as a volume fraction. k<sub>p</sub> comes from the IUPAC benchmark Arrhenius fits (Hutchinson &amp; Beuermann, <i>Pure Appl. Chem.</i> 2019, 91, 1883; &plusmn;10%, &plusmn;15% for vinyl acetate) and is evaluated at your reaction temperature. For butyl acrylate above about 60&nbsp;&deg;C, backbiting makes the effective rate lower than this chain-end value. The SDS area per molecule, 0.47&nbsp;nm<sup>2</sup>, is its saturation value on polystyrene latex with no added salt (Piirma &amp; Chen, <i>J. Colloid Interface Sci.</i> 1980, 74, 90); on PMMA latex the same study found 1.52&nbsp;nm<sup>2</sup>, so the field follows the monomer for those two. For other monomers there is no measured value here: edit it (it is also larger when hot and smaller in salt). The 0.40&nbsp;nm<sup>2</sup> often quoted is the air&ndash;water value.</p>
      <div class="table-scroll">
        <table class="recipe">
          <thead><tr><th>Monomer</th><th>Density (g/mL)</th><th>Polymer density (g/mL)</th><th>&phi;<sub>sat</sub></th><th>k<sub>p</sub> at 50&nbsp;&deg;C (L/mol/s)</th></tr></thead>
          <tbody>${EM_MONOMERS.filter((m) => m.mw).map((m) =>
            `<tr><td>${m.name}</td><td class="num">${m.density.toFixed(3)}</td><td class="num">${m.polyDensity.toFixed(2)}</td><td class="num">${m.phiSat.toFixed(2)}</td><td class="num">${emKpAt(m, 50)}</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
      <div class="table-scroll" style="margin-top:14px;">
        <table class="recipe">
          <thead><tr><th>Surfactant</th><th>MW (g/mol)</th><th>CMC (mmol/L)</th><th>Area/molecule (nm&sup2;)</th></tr></thead>
          <tbody>${EM_SURFACTANTS.filter((s) => s.mw).map((s) =>
            `<tr><td>${s.name}</td><td class="num">${s.mw}</td><td class="num">${s.cmc}</td><td class="num">${s.area}</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>
    </div><!-- /.calc-after -->
  `;
}

function wireEmulsionPanel() {
  function toggleMediatorFields() {
    const type = $("em-mediator-type").value;
    document.querySelectorAll(".em-mediator-raft").forEach((el) => { el.style.display = type === "raft" ? "" : "none"; });
    document.querySelectorAll(".em-mediator-atrp").forEach((el) => { el.style.display = type === "atrp" ? "" : "none"; });
    $("em-mediator-hint").textContent = type === "raft"
      ? "Ab initio emulsion RAFT: the same KPS above still generates the radicals; a CTA:initiator ratio of roughly 5–10\u00a0:\u00a01 is typical."
      : "ATRP is normally run as a miniemulsion (pre-homogenized droplets carrying the catalyst), not classical ab initio emulsion. The particle size above assumes micellar nucleation and may not apply; treat it as reflecting the homogenized droplet size instead. It also needs a hydrophobic ligand, such as dNbpy from the ligand list or BPMODA, since water-soluble PMDETA carries the copper out of the droplets, and a nonionic surfactant such as Brij 98, since anionic SDS binds the copper.";
  }

  function recalcEmulsion() {
    const mMonomer = parseFloat($("em-monomer-mass").value);
    const mWater = parseFloat($("em-water-mass").value);
    const conversion = parseFloat($("em-conversion").value);
    const mSurf = parseFloat($("em-surf-mass").value);
    const mInit = parseFloat($("em-init-mass").value);
    const halfLifeH = parseFloat($("em-half-life").value);
    const f = parseFloat($("em-f").value);
    const k = parseFloat($("em-sek").value);

    const monomerMw = parseFloat($("em-monomer-mw").value);
    const monomerDensity = parseFloat($("em-monomer-density").value);
    const polyDensity = parseFloat($("em-poly-density").value);
    const phiSat = parseFloat($("em-phi-sat").value);
    const kp = parseFloat($("em-kp").value);

    const surfMw = parseFloat($("em-surf-mw").value);
    const cmc = parseFloat($("em-cmc").value);
    const area = parseFloat($("em-area").value);
    const initMw = parseFloat($("em-init-mw").value);

    const stats = $("em-stats");
    // As on the single-technique tabs: the inputs an error names are marked invalid.
    const vals = { "em-monomer-mass": mMonomer, "em-water-mass": mWater, "em-conversion": conversion, "em-surf-mass": mSurf, "em-init-mass": mInit,
      "em-half-life": halfLifeH, "em-f": f, "em-monomer-mw": monomerMw, "em-monomer-density": monomerDensity, "em-poly-density": polyDensity,
      "em-phi-sat": phiSat, "em-kp": kp, "em-surf-mw": surfMw, "em-cmc": cmc, "em-area": area, "em-init-mw": initMw };
    const markIds = (ids) => markInvalid($("panel-em"), ids.map((i) => [i, false]));
    const bad = [mMonomer, mWater, conversion, mSurf, mInit, halfLifeH, f, k,
      monomerMw, monomerDensity, polyDensity, phiSat, kp, surfMw, cmc, area, initMw]
      .some((v) => !isFinite(v));
    if (bad || mMonomer <= 0 || mWater <= 0 || halfLifeH <= 0) {
      markIds(Object.keys(vals).filter((i) => !isFinite(vals[i]) || (/monomer-mass|water-mass|half-life/.test(i) && vals[i] <= 0)));
      stats.innerHTML = '<div class="error-msg">Fill in every field (use "Custom" and enter your own values if a reagent isn\'t listed).</div>';
      $("em-procedure").innerHTML = "";
      return null;
    }
    // Values the model cannot mean: say which, rather than print 0 nm or n/a.
    const outOfRange = [
      [conversion > 0 && conversion <= 100, "Conversion must be above 0 and at most 100%.", ["em-conversion"]],
      [f > 0 && f <= 1, "Initiator efficiency f must be above 0 and at most 1.", ["em-f"]],
      [phiSat > 0 && phiSat < 1, "Saturation swelling &phi;<sub>sat</sub> is a volume fraction, so it must be between 0 and 1.", ["em-phi-sat"]],
      [kp > 0, "k<sub>p</sub> must be greater than zero.", ["em-kp"]],
      [monomerMw > 0 && surfMw > 0 && initMw > 0, "Molecular weights must be greater than zero.", ["em-monomer-mw", "em-surf-mw", "em-init-mw"]],
      [monomerDensity > 0 && polyDensity > 0, "Monomer and polymer densities must be greater than zero.", ["em-monomer-density", "em-poly-density"]],
      [area > 0, "The surfactant area per molecule must be greater than zero.", ["em-area"]],
      [mInit > 0, "Add initiator: with none there are no radicals to nucleate particles.", ["em-init-mass"]],
    ].find(([ok]) => !ok);
    const ids = outOfRange ? outOfRange[2] : [];
    markIds(ids.length > 1 ? ids.filter((i) => !(vals[i] > 0)) : ids);
    if (outOfRange) {
      stats.innerHTML = `<div class="error-msg">${outOfRange[1]}</div>`;
      $("em-procedure").innerHTML = "";
      return null;
    }

    const Vwater = mWater; // cm3, assuming water density 1 g/mL

    // ---- Surfactant: total vs. micellar (above CMC) concentration ----
    const molSurf = mSurf / surfMw;
    const sTotalM = molSurf / (Vwater / 1000); // mol/L
    const sMicellarM = Math.max(sTotalM - cmc / 1000, 0);
    const belowCmc = sTotalM < cmc / 1000;
    const sMicellarMolecPerCm3 = sMicellarM * EM_NA / 1000;
    const areaCm2 = area * 1e-14; // nm^2 -> cm^2
    const asS = areaCm2 * sMicellarMolecPerCm3; // cm^-1

    // ---- Radical generation rate ----
    const kd = Math.log(2) / (halfLifeH * 3600); // s^-1
    const molInit = mInit / initMw;
    const initM = molInit / (Vwater / 1000); // mol/L
    const RiMolPerLs = 2 * f * kd * initM;
    const RiMolecPerCm3s = RiMolPerLs * EM_NA / 1000;

    // ---- Particle growth rate, mu (cm^3/s per particle) ----
    const MpMolPerL = phiSat * monomerDensity * 1000 / monomerMw; // saturation monomer conc in particle
    const v1Cm3 = monomerMw / (monomerDensity * EM_NA); // volume of one monomer molecule
    const mu = kp * MpMolPerL * v1Cm3;

    // ---- Smith-Ewart particle number ----
    const NperCm3 = k * Math.pow(RiMolecPerCm3s / mu, 0.4) * Math.pow(asS, 0.6);
    const NperL = NperCm3 * 1000;
    const totalParticles = NperL * (Vwater / 1000);

    // ---- Final particle size from mass balance ----
    const massPolymer = mMonomer * (conversion / 100);
    const volPolymerCm3 = massPolymer / polyDensity;
    const volPerParticleCm3 = volPolymerCm3 / totalParticles;
    const diamCm = Math.pow((6 * volPerParticleCm3) / Math.PI, 1 / 3);
    const diamNm = diamCm * 1e7;

    // ---- Solids content ----
    const totalCharge = mMonomer + mWater + mSurf + mInit;
    // What a dried aliquot weighs: polymer plus every nonvolatile charged, the
    // persulfate residue included, so the gravimetric conversion check compares like with like.
    const solidsPct = ((massPolymer + mSurf + mInit) / totalCharge) * 100;

    stats.innerHTML =
      // Below the CMC there are no micelles: say so as a warning, and leave the
      // particle tiles blank rather than showing 0 and "n/a nm".
      (belowCmc ? `<p class="guide-note calc-advice" style="grid-column:1/-1;"><strong>Below the CMC, no micelles:</strong> ${emFmt(sTotalM * 1000, 2)} mmol/L of surfactant against a CMC of ${emFmt(cmc, 2)} mmol/L. Micellar nucleation does not apply, so no particle number or size is predicted; add surfactant or expect homogeneous nucleation.</p>` : "") +
      `<div class="stat stat--primary" data-bar="Particle diameter"><div class="label">Predicted particle diameter</div><div class="value">${belowCmc ? "&mdash;" : `${+diamNm.toPrecision(2)} nm`}</div><div class="sub">${belowCmc ? "not predicted below the CMC" : `at ${emFmt(conversion, 1)}% conversion; order-of-magnitude estimate only`}</div></div>` +
      `<div class="stat"><div class="label">Predicted particle number</div><div class="value">${belowCmc ? "&mdash;" : emFmt(NperL, 2, 1)}</div><div class="sub">${belowCmc ? "no micelles to nucleate particles" : `particles/L water; ${emFmt(totalParticles, 2, 1)} in the batch`}</div></div>` +
      `<div class="stat"><div class="label">Solids content</div><div class="value">${emFmt(solidsPct, 1)}%</div><div class="sub">nonvolatiles (polymer, surfactant, initiator) of total charge</div></div>` +
      `<div class="stat"><div class="label">Surfactant available for micelles</div><div class="value">${emFmt(sMicellarM * 1000, 2)}</div><div class="sub">${belowCmc ? `mmol/L: none, below the ${emFmt(cmc, 2)} mmol/L CMC` : `mmol/L above the ${emFmt(cmc, 2)} mmol/L CMC`}</div></div>` +
      `<div class="stat"><div class="label">Radical generation rate, R<sub>i</sub></div><div class="value">${emFmt(RiMolPerLs, 2)}</div><div class="sub">mol radicals / (L&middot;s), k<sub>d</sub> = ${emFmt(kd, 2)} s⁻¹</div></div>`;

    // Vinyl acetate dissolves in water (2.0-2.4 wt% at 20 C, PubChem), so the micellar picture fits it worst.
    if (!belowCmc && /vinyl acetate/i.test((EM_MONOMERS[parseInt($("em-monomer-select").value, 10)] || {}).name || "")) {
      stats.insertAdjacentHTML("beforeend", `<p class="guide-note calc-advice" style="grid-column:1/-1;"><strong>Monomer note:</strong> vinyl acetate dissolves in water (about 2&nbsp;wt% at 20&nbsp;&deg;C), so many particles nucleate in the water phase rather than in micelles, and radicals leave particles readily. The Smith-Ewart estimate fits it worst: treat the particle number and size as rough.</p>`);
    }

    // Short reagent name for the procedure; a "Custom" entry reads as the generic word.
    const shortName = (list, id, generic) => {
      const item = list[parseInt($(id).value, 10)];
      const n = item ? item.name.replace(/ \(.*$/, "") : generic;
      return /^Custom/.test(n) ? generic : n;
    };
    return { mMonomer, mWater, mSurf, mInit, molInit, conversion, monomerName: shortName(EM_MONOMERS, "em-monomer-select", "monomer"), surfName: shortName(EM_SURFACTANTS, "em-surf-select", "surfactant"), initName: shortName(EM_INITIATORS, "em-init-select", "initiator"), diamNm, solidsPct };
  }

  function recalcMediator(base) {
    const enabled = $("em-mediator-enable").checked;
    const mediatorStats = $("em-mediator-stats");
    if (!enabled || !base) { mediatorStats.innerHTML = ""; return null; }

    const type = $("em-mediator-type").value;
    const targetDP = parseFloat($("em-target-dp").value);
    const monomerMw = parseFloat($("em-monomer-mw").value);
    // A zero or blank agent MW charged "0 g" or "n/a g"; say which field instead.
    const medCard = $("em-mediator-body").closest(".card");
    const medError = (msg, ids) => { markInvalid(medCard, ids.map((i) => [i, false])); mediatorStats.innerHTML = `<div class="error-msg">${msg}</div>`; return null; };
    if (!(targetDP > 0) || !isFinite(monomerMw)) return medError("Enter a target DP.", ["em-target-dp"]);

    const nMonomer = base.mMonomer / monomerMw;
    const nMediator = nMonomer / targetDP;

    if (type === "raft") {
      const ctaMw = parseFloat($("em-cta-mw").value);
      if (!(ctaMw > 0)) return medError("Enter the RAFT agent's molecular weight.", ["em-cta-mw"]);
      const ctaName = RAFT_CTAS[parseInt($("em-cta-select").value, 10)].name.replace(/ \(.*$/, "");
      const mCta = nMediator * ctaMw;
      const mnFull = targetDP * monomerMw + ctaMw;
      const mnPred = targetDP * (base.conversion / 100) * monomerMw + ctaMw;
      mediatorStats.innerHTML =
        `<div class="stat"><div class="label">${escapeHtml(ctaName)} to charge</div><div class="value">${emFmt(mCta, 3)} g</div><div class="sub">${emFmt(nMediator * 1000, 3)} mmol${base.molInit > 0 ? `, ${emFmt(nMediator / base.molInit, 1)}&nbsp;:&nbsp;1 vs. ${escapeHtml(base.initName)} (typical 5&ndash;10 : 1${nMediator / base.molInit < 5 ? "; lower starts more chains from initiator, without a RAFT end" : nMediator / base.molInit > 10 ? "; higher slows the polymerization" : ""})` : ""}</div></div>` +
        `<div class="stat"><div class="label">Target Mₙ, full conversion</div><div class="value">${fmtNum(mnFull)}</div><div class="sub">g/mol</div></div>` +
        `<div class="stat"><div class="label">Predicted Mₙ at ${emFmt(base.conversion, 1)}%</div><div class="value">${fmtNum(mnPred)}</div><div class="sub">g/mol</div></div>`;
      // The RAFT tab's agent-match advice: a dithiobenzoate stops vinyl acetate, a xanthate barely controls styrene.
      mediatorStats.insertAdjacentHTML("beforeend", raftAgentNote(base.monomerName, RAFT_CTAS[parseInt($("em-cta-select").value, 10)]));
      return { type, name: ctaName, mass: mCta };
    }

    const initMw = parseFloat($("em-atrp-init-mw").value);
    const initName = ATRP_INITIATORS[parseInt($("em-atrp-init-select").value, 10)].name.replace(/ \(.*$/, "");
    const cuMw = parseFloat($("em-cu-mw").value);
    const cuName = ATRP_CU_SOURCES[parseInt($("em-cu-select").value, 10)].name.replace(/ \(.*$/, "");
    const cuEq = parseFloat($("em-cu-eq").value) || 0;
    const ligMw = parseFloat($("em-lig-mw").value);
    const ligName = ATRP_LIGANDS[parseInt($("em-lig-select").value, 10)].name.replace(/ \(.*$/, "");
    const ligEq = parseFloat($("em-lig-eq").value) || 0;
    const badMw = [["em-atrp-init-mw", initMw], ["em-cu-mw", cuMw], ["em-lig-mw", ligMw]].filter(([, v]) => !(v > 0)).map(([i]) => i);
    if (badMw.length) return medError("Enter molecular weights above zero for the initiator, copper source and ligand.", badMw);

    const mInitiator = nMediator * initMw;
    const mCu = nMediator * cuEq * cuMw;
    const mLig = nMediator * cuEq * ligEq * ligMw;
    const mnFull = targetDP * monomerMw + initMw;
    const mnPred = targetDP * (base.conversion / 100) * monomerMw + initMw;
    mediatorStats.innerHTML =
      `<div class="stat"><div class="label">${escapeHtml(initName)} to charge</div><div class="value">${emFmt(mInitiator, 3)} g</div><div class="sub">${emFmt(nMediator * 1000, 3)} mmol</div></div>` +
      `<div class="stat"><div class="label">${escapeHtml(cuName)} to charge</div><div class="value">${emFmt(mCu, 3)} g</div><div class="sub">at ${emFmt(cuEq, 2)}&nbsp;:&nbsp;1 vs. initiator</div></div>` +
      `<div class="stat"><div class="label">${escapeHtml(ligName)} to charge</div><div class="value">${emFmt(mLig, 3)} g</div><div class="sub">at ${emFmt(ligEq, 2)}&nbsp;:&nbsp;1 vs. Cu</div></div>` +
      `<div class="stat"><div class="label">Target Mₙ, full conversion</div><div class="value">${fmtNum(mnFull)}</div><div class="sub">g/mol</div></div>` +
      `<div class="stat"><div class="label">Predicted Mₙ at ${emFmt(base.conversion, 1)}%</div><div class="value">${fmtNum(mnPred)}</div><div class="sub">g/mol</div></div>`;
    mediatorStats.insertAdjacentHTML("beforeend", techniqueMonomerNote("atrp", base.monomerName) + atrpInitiatorNote(base.monomerName, initName));
    return { type, name: initName, mass: mInitiator, extra: [[cuName, mCu], [ligName, mLig]] };
  }

  function renderProcedure(base, mediator) {
    if (!base) { $("em-procedure").innerHTML = ""; return; }
    const steps = [
      `Charge ${emFmt(base.mWater, 1)} g of water and ${emFmt(base.mSurf, 2)} g of ${prose(base.surfName)} to the reactor, purge with nitrogen, and heat to ${isFinite(parseFloat($("em-temp").value)) ? `${emFmt(parseFloat($("em-temp").value), 0)}&nbsp;&deg;C` : "the reaction temperature"} with agitation.`,
      mediator && mediator.type === "atrp"
        ? `Pre-homogenize ${emFmt(base.mMonomer, 1)} g of ${prose(base.monomerName)} with ${emFmt(mediator.mass, 3)} g of ${prose(mediator.name)}, the copper and ligand amounts above, and a costabilizer such as hexadecane, to form a miniemulsion before charging, since ATRP's hydrophobic catalyst won't redistribute between droplets the way monomer and radicals do in a classical batch charge.`
        : `Charge ${emFmt(base.mMonomer, 1)} g of ${prose(base.monomerName)} (inhibitor removed) to the reactor with continued agitation.`,
      mediator && mediator.type === "raft"
        ? `Add ${emFmt(mediator.mass, 3)} g of ${prose(mediator.name)} along with the monomer. It partitions into the organic phase and mediates chain growth once particles nucleate.`
        : "",
      mediator && mediator.type === "atrp"
        ? `Bring the degassed miniemulsion to temperature to start the polymerization. The alkyl halide and the Cu(I) complex initiate it, so leave out the ${prose(base.initName)}: a persulfate here adds uncontrolled radicals. The AGET route instead charges Cu(II) and starts it with a water-soluble reductant such as ascorbic acid.`
        : `Dissolve ${emFmt(base.mInit, 3)} g of ${prose(base.initName)} in a small aliquot of water and add it to start the reaction (or feed it in over time for better control of the exotherm).`,
      (() => {
        // The same nonvolatiles the solids tile counts: polymer, surfactant, initiator.
        const total = base.mMonomer + base.mWater + base.mSurf + base.mInit;
        const fixed = base.mSurf + base.mInit;
        const at = (x) => emFmt((base.mMonomer * x + fixed) / total * 100, 1);
        return `Hold at temperature, monitoring conversion gravimetrically: pull a small aliquot into a tared pan with a drop of hydroquinone solution (so it stops polymerizing while it dries), weigh it, dry to constant mass, and weigh again. Solids should reach ${at(1)}% at full conversion (${at(base.conversion / 100)}% at your ${emFmt(base.conversion, 0)}% target); conversion = (solids fraction &times; ${emFmt(total, 1)} g &minus; ${emFmt(fixed, 2)} g) &divide; ${emFmt(base.mMonomer, 1)} g.`;
      })(),
      `Once at target conversion, cool the batch and add a shortstop/inhibitor if you need to halt the reaction immediately.`,
      `Filter the latex through cheesecloth or a 100&ndash;325 mesh screen to remove any coagulum before use.`,
      `Characterize: particle size by DLS, Mₙ/&#272; by GPC after breaking the latex and isolating the polymer, and solids content by gravimetric analysis.`,
    ].filter(Boolean);
    const mediatorHazard = mediator && mediator.type === "atrp"
      ? " ATRP catalyst/ligand systems carry their own handling requirements, so check the SDS for the copper source and ligand."
      : (mediator && mediator.type === "raft" ? " RAFT agents are typically strongly colored (yellow/pink/red) and can have a distinct odor. This is normal, not necessarily a sign of decomposition." : "");
    $("em-procedure").innerHTML = procedureBlock(
      mediator ? `emulsion, ${mediator.type === "raft" ? "RAFT-mediated" : "ATRP-mediated"}` : "conventional emulsion",
      steps,
      false,
      // Only when a persulfate is actually charged: the ATRP route leaves it out.
      (/persulfate|^KPS$|^APS$/i.test(base.initName) && !(mediator && mediator.type === "atrp") ? `${base.initName} is a strong oxidizer. Keep it away from reducing agents and organics in bulk, and handle per its SDS. ` : "") +
      "Monomers carry standard flammability/inhalation hazards; work in a fume hood with appropriate PPE." + mediatorHazard
    );
    // The same "Copy recipe as text" the other recipe tabs carry. The ATRP route leaves the persulfate out.
    const atrpRoute = mediator && mediator.type === "atrp";
    const emText = [
      `Emulsion recipe (${mediator ? (mediator.type === "raft" ? "RAFT-mediated" : "ATRP-mediated") : "conventional"})`,
      "",
      `  Water: ${emFmt(base.mWater, 1)} g`,
      `  ${base.surfName}: ${emFmt(base.mSurf, 2)} g`,
      `  ${base.monomerName}: ${emFmt(base.mMonomer, 1)} g`,
      ...(atrpRoute ? [] : [`  ${base.initName}: ${emFmt(base.mInit, 3)} g`]),
      ...(mediator ? [`  ${mediator.name}: ${emFmt(mediator.mass, 3)} g`] : []),
      ...((mediator && mediator.extra) || []).map(([n, g]) => `  ${n}: ${emFmt(g, 3)} g`),
      "",
      `Target conversion: ${emFmt(base.conversion, 1)}%`,
    ].join("\n");
    $("em-procedure").insertAdjacentHTML("beforeend", '<div class="actions"><button type="button" class="copy-btn" id="em-copy-btn">Copy recipe as text</button></div>');
    const emCopy = $("em-copy-btn");
    emCopy.addEventListener("click", () => copyWithFeedback(emCopy, emText + adviceText(panelAdvice("em"))));
  }

  function recalcAll() {
    const base = recalcEmulsion();
    const mediator = recalcMediator(base);
    renderProcedure(base, mediator);
  }

  $("em-monomer-select").addEventListener("change", function () {
    const mo = EM_MONOMERS[parseInt(this.value, 10)];
    if (mo && mo.mw != null) {
      $("em-monomer-mw").value = mo.mw;
      $("em-monomer-density").value = mo.density;
      $("em-poly-density").value = mo.polyDensity;
      $("em-phi-sat").value = mo.phiSat;
    }
    // SDS packs far more sparsely on PMMA than on polystyrene (Piirma & Chen 1980):
    // where the area is sourced for this polymer, it follows the monomer.
    const surf = EM_SURFACTANTS[parseInt($("em-surf-select").value, 10)];
    if (mo && mo.mw != null && surf && /^SDS/.test(surf.name)) $("em-area").value = mo.sdsArea || surf.area;
    syncKp();
    recalcAll();
  });
  // A persulfate half-life follows the temperature: rescale it by Arrhenius
  // (Ea about 140 kJ/mol, Kolthoff and Miller 1951) from the values on screen
  // when the field gains focus, so a half-life the user typed is kept as the
  // anchor and a restored recipe is never touched. A custom initiator has no
  // known Ea and keeps whatever was entered.
  let hlAnchor = null;
  $("em-temp").addEventListener("focus", () => {
    hlAnchor = { t: parseFloat($("em-temp").value), h: parseFloat($("em-half-life").value) };
  });
  $("em-temp").addEventListener("input", () => {
    const init = EM_INITIATORS[parseInt($("em-init-select").value, 10)];
    const t = parseFloat($("em-temp").value);
    if (hlAnchor && init && /persulfate/i.test(init.name) && isFinite(t) && isFinite(hlAnchor.t) && hlAnchor.h > 0) {
      const h = hlAnchor.h * Math.exp((140000 / 8.314) * (1 / (t + 273.15) - 1 / (hlAnchor.t + 273.15)));
      $("em-half-life").value = +h.toPrecision(3);
    }
    syncKp(); recalcAll();
  });
  $("em-surf-select").addEventListener("change", function () {
    const s = EM_SURFACTANTS[parseInt(this.value, 10)];
    if (s && s.mw != null) {
      const mo = EM_MONOMERS[parseInt($("em-monomer-select").value, 10)];
      $("em-surf-mw").value = s.mw; $("em-cmc").value = s.cmc;
      $("em-area").value = /^SDS/.test(s.name) && mo && mo.sdsArea ? mo.sdsArea : s.area;
    }
    recalcAll();
  });
  $("em-init-select").addEventListener("change", function () {
    const i = EM_INITIATORS[parseInt(this.value, 10)];
    if (i && i.mw != null) $("em-init-mw").value = i.mw;
    recalcAll();
  });

  $("em-mediator-enable").addEventListener("change", function () {
    $("em-mediator-body").hidden = !this.checked;
    recalcAll();
  });
  $("em-mediator-type").addEventListener("change", () => { toggleMediatorFields(); recalcAll(); });
  $("em-cta-select").addEventListener("change", function () {
    $("em-cta-mw").value = RAFT_CTAS[parseInt(this.value, 10)].mw;
    recalcAll();
  });
  $("em-atrp-init-select").addEventListener("change", function () {
    $("em-atrp-init-mw").value = ATRP_INITIATORS[parseInt(this.value, 10)].mw;
    recalcAll();
  });
  $("em-cu-select").addEventListener("change", function () {
    $("em-cu-mw").value = ATRP_CU_SOURCES[parseInt(this.value, 10)].mw;
    recalcAll();
  });
  $("em-lig-select").addEventListener("change", function () {
    $("em-lig-mw").value = ATRP_LIGANDS[parseInt(this.value, 10)].mw;
    setLigandEq(this, $("em-lig-eq"), 1.1);
    recalcAll();
  });

  // Insert hidden fields for the currently-selected monomer/surfactant/initiator's
  // editable reference values (autofilled by the selects above, but need to
  // exist in the DOM for recalc to read/write them)
  const hiddenFieldsHtml = `
    <div class="grid" style="margin-top:12px;">
      <div class="field"><label for="em-monomer-mw">Monomer MW (g/mol)</label><input type="number" id="em-monomer-mw" value="${EM_MONOMERS[0].mw}" step="any"></div>
      <div class="field"><label for="em-monomer-density">Monomer density (g/mL)</label><input type="number" id="em-monomer-density" value="${EM_MONOMERS[0].density}" step="any"></div>
      <div class="field"><label for="em-poly-density">Polymer density (g/mL)</label><input type="number" id="em-poly-density" value="${EM_MONOMERS[0].polyDensity}" step="any"></div>
      <div class="field"><label for="em-phi-sat">Saturation swelling, &phi;<sub>sat</sub></label><input type="number" id="em-phi-sat" value="${EM_MONOMERS[0].phiSat}" step="any" min="0.05" max="0.95"></div>
      <div class="field"><label for="em-kp">k<sub>p</sub> (L/mol/s)</label><input type="number" id="em-kp" value="" step="any" min="0.1"></div>
      <div class="field"><label for="em-surf-mw">Surfactant MW (g/mol)</label><input type="number" id="em-surf-mw" value="${EM_SURFACTANTS[0].mw}" step="any"></div>
      <div class="field"><label for="em-cmc">CMC (mmol/L)</label><input type="number" id="em-cmc" value="${EM_SURFACTANTS[0].cmc}" step="any" min="0"></div>
      <div class="field"><label for="em-area">Area/molecule (nm&sup2;)</label><input type="number" id="em-area" value="${EM_SURFACTANTS[0].area}" step="any" min="0.01"></div>
      <div class="field"><label for="em-init-mw">Initiator MW (g/mol)</label><input type="number" id="em-init-mw" value="${EM_INITIATORS[0].mw}" step="any"></div>
    </div>
  `;
  $("em-monomer-select").closest(".card").insertAdjacentHTML("beforeend", hiddenFieldsHtml);

  ["em-monomer-mass", "em-water-mass", "em-conversion", "em-surf-mass", "em-init-mass",
   "em-half-life", "em-f", "em-monomer-mw", "em-monomer-density", "em-poly-density",
   "em-phi-sat", "em-kp", "em-surf-mw", "em-cmc", "em-area", "em-init-mw",
   "em-target-dp", "em-cta-mw", "em-atrp-init-mw", "em-cu-mw", "em-cu-eq", "em-lig-mw", "em-lig-eq"].forEach((id) => {
    $(id).addEventListener("input", recalcAll);
  });
  $("em-sek").addEventListener("change", recalcAll);

  // Listed monomers take kp from the benchmark fit at the reaction temperature;
  // "Custom" keeps whatever was typed.
  function syncKp() {
    const mo = EM_MONOMERS[parseInt($("em-monomer-select").value, 10)];
    const t = parseFloat($("em-temp").value);
    if (mo && mo.kpA && isFinite(t)) $("em-kp").value = emKpAt(mo, t);
  }
  syncKp();

  toggleMediatorFields();
  recalcAll();

  wirePresetBar("em", () => collectPanelState("em"), (state) => {
    applyPanelState("em", state, recalcAll);
    $("em-mediator-body").hidden = !$("em-mediator-enable").checked;
    toggleMediatorFields();
  });
}

/* ---------------------------------------------------------------------
   Block Copolymer builder
--------------------------------------------------------------------- */

function blockCopolymerTemplate() {
  return `
    <div class="panel-head">
      <div>
        <h2>Block copolymer</h2>
        <p>Design block copolymers (diblock, triblock, &hellip;) by sequential monomer addition in ATRP, RAFT or ROMP, or from a free-radical macroinitiator.</p>
      </div>
      <button type="button" class="copy-btn print-btn" onclick="window.print()">Print recipe</button>
    </div>

    ${presetBarHTML("bcp")}

    <div class="calc-inputs">
    <div class="card">
      <h3>Technique</h3>
      <div class="grid">
        <div class="field">
          <label>Polymerization technique</label>
          <select id="bcp-technique">
            ${TYPES.map((t) => `<option value="${t.id}">${t.label}</option>`).join("")}
          </select>
        </div>
      </div>
    </div>

    <div class="card">
      <h3 id="bcp-agent-heading">Initiator (R–X)</h3>
      <label class="checkbox-row">
        <input type="checkbox" id="bcp-agent-macro-toggle">
        <span id="bcp-agent-macro-label">Chain extend from an existing macroinitiator (block copolymer)</span>
      </label>
      <div id="bcp-agent-normal-fields" class="grid grid-pick"></div>
      <div id="bcp-agent-macro-fields" class="grid" style="display:none;">
        <div class="field">
          <label>Macroinitiator name (optional)</label>
          <input type="text" id="bcp-agent-macro-name" placeholder="e.g. PEG113-Br">
        </div>
        <div class="field">
          <label>Macroinitiator Mₙ (g/mol)</label>
          <input type="number" id="bcp-agent-macro-mn" value="5000" step="any" min="0">
          <span class="hint">Mₙ of the existing chain (GPC/NMR), including its reactive end group</span>
        </div>
      </div>
    </div>

    <div class="card" id="bcp-secondary-card" style="display:none;"></div>

    <div class="card">
      <h3>Chain scale (sets total moles of chains, from Block 1)</h3>
      <div class="field" style="margin-bottom:12px;">
        <label>Set scale by</label>
        <div class="radio-row">
          <label class="radio-opt"><input type="radio" name="bcp-scale-mode" value="mass" checked> Mass of Block 1 monomer</label>
          <label class="radio-opt"><input type="radio" name="bcp-scale-mode" value="moles"> Moles of Block 1 monomer</label>
          <label class="radio-opt"><input type="radio" name="bcp-scale-mode" value="conc"> Target concentration + volume</label>
        </div>
      </div>
      <div class="grid">
        <div class="field" id="bcp-scale-mass-field">
          <label>Block 1 monomer mass (g)</label>
          <input type="number" id="bcp-scale-mass" value="1" step="any" min="0">
        </div>
        <div class="field" id="bcp-scale-moles-field" style="display:none;">
          <label>Block 1 monomer amount (mmol)</label>
          <input type="number" id="bcp-scale-moles" value="10" step="any" min="0">
        </div>
        <div class="field" id="bcp-scale-conc-vol-field" style="display:none;">
          <label>Total reaction volume (mL)</label>
          <input type="number" id="bcp-scale-volume" value="10" step="any" min="0">
        </div>
        <div class="field" id="bcp-target-conc-field">
          <label id="bcp-target-conc-label">Target [monomer] (mol/L), optional</label>
          <input type="number" id="bcp-target-conc" value="1" step="any" min="0" placeholder="optional">
          <span class="hint" id="bcp-target-conc-hint">Also computes total volume &amp; solvent needed</span>
        </div>
      </div>
    </div>

    <div id="bcp-blocks"></div>

    <div style="margin: -4px 0 4px;">
      <button type="button" class="copy-btn" id="bcp-add-block">+ Add block</button>
    </div>
    </div><!-- /.calc-inputs -->

    <div class="calc-output">
    <div class="card" id="bcp-results">
      <h3>Results</h3>
      <div id="bcp-results-body"></div>
    </div>

    <details class="assumptions">
      <summary>Formulas &amp; assumptions</summary>
      <div class="body">
        <ul>
          <li>Each block's feed ratio is designed assuming the previous block reacted to completion before the next monomer was added (standard sequential addition protocol). Cumulative Mₙ values "at full conversion" chain onto each other in that order.</li>
          <li>The predicted Mₙ for a given block also accounts for that block's own stated conversion; earlier blocks are assumed fully converted by the time it's added.</li>
          <li>All blocks share the same population of chains (moles of agent/macroinitiator, set by Block 1's scale), one chain per agent molecule, 100% efficiency assumed.</li>
          <li>Composition (mol%/wt%) is calculated from the target feed ratios, not measured values, and covers the blocks listed here: end groups and any macroinitiator are left out.</li>
          <li>Solvent/volume is computed for the initial (Block 1) charge only. Later block additions change the total volume but aren't rediluted automatically.</li>
          <li><strong>Block order matters chemically</strong>; for ATRP and RAFT the results flag a sequence that works against it. For RAFT (and analogously ATRP), the block whose propagating radical is the better homolytic leaving group must come first: methacrylates/methacrylamides before acrylates, styrenics, or acrylamides, and any of those before vinyl esters/amides. Reversing the order gives slow, incomplete reinitiation off the macro-agent. The RAFT tab's agent chooser flags this for specific pairings.</li>
          <li>See the single technique tabs for assumptions specific to ATRP, RAFT, ROMP, and FRP.</li>
        </ul>
      </div>
    </details>
    </div><!-- /.calc-output -->
  `;
}

function blockCardHTML(idx, monomerSet, isFirst, mn0) {
  return `
    <div class="card bcp-block" data-index="${idx}">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
        <h3 class="block-title" style="margin:0;">Block</h3>
        ${isFirst ? "" : `<button type="button" class="copy-btn bcp-remove-block">Remove block</button>`}
      </div>
      <div class="grid">
        <div class="field field-wide">
          <label>Monomer</label>
          <select class="block-monomer-select">${optionsHTML(monomerSet)}</select>
        </div>
        <div class="field">
          <label>MW (g/mol)</label>
          <input type="number" class="block-monomer-mw" value="${monomerSet[0].mw}" step="any">
        </div>
        <div class="field">
          <label>Density (g/mL)</label>
          <input type="number" class="block-monomer-density" value="${monomerSet[0].density != null ? monomerSet[0].density : ""}" step="any" placeholder="optional">
        </div>
      </div>
      <div class="field" style="margin:12px 0;">
        <label>Target basis</label>
        <div class="radio-row">
          <label class="radio-opt"><input type="radio" name="bcp-block-${idx}-target-mode" value="mn" checked> ${isFirst ? "Target Mₙ of this block (g/mol, full conversion)" : "Target cumulative Mₙ after this block (g/mol, full conversion)"}</label>
          <label class="radio-opt"><input type="radio" name="bcp-block-${idx}-target-mode" value="dp"> Target DP added by this block</label>
        </div>
      </div>
      <div class="grid">
        <div class="field">
          <label class="block-target-label">${isFirst ? "Target Mₙ (g/mol)" : "Target cumulative Mₙ (g/mol)"}</label>
          <input type="number" class="block-target-value" value="${mn0}" step="any" min="0">
        </div>
        <div class="field">
          <label>Conversion (%)</label>
          <input type="number" class="block-conversion" value="100" step="any" min="0" max="100">
        </div>
      </div>
    </div>`;
}

let bcpBlockCounter = 0;

function addBlock(monomerSet, isFirst) {
  const idx = bcpBlockCounter++;
  // 20 kg/mol per block, so an added block's cumulative target always exceeds the one before it.
  const blockMn = () => 20000 * (Array.from(document.querySelectorAll("#bcp-blocks .bcp-block")).indexOf(blockEl) + 1);
  const wrap = document.createElement("div");
  wrap.innerHTML = blockCardHTML(idx, monomerSet, isFirst, 20000 * (document.querySelectorAll("#bcp-blocks .bcp-block").length + 1)).trim();
  const blockEl = wrap.firstElementChild;
  $("bcp-blocks").appendChild(blockEl);

  bindDbSelect(
    blockEl.querySelector(".block-monomer-select"),
    blockEl.querySelector(".block-monomer-mw"),
    blockEl.querySelector(".block-monomer-density"),
    monomerSet,
    recalcBcp
  );

  const radios = blockEl.querySelectorAll('input[type="radio"]');
  radios.forEach((r) => {
    r.addEventListener("change", () => {
      const label = blockEl.querySelector(".block-target-label");
      const valueInput = blockEl.querySelector(".block-target-value");
      if (r.checked && r.value === "mn") {
        label.textContent = isFirst ? "Target Mₙ (g/mol)" : "Target cumulative Mₙ (g/mol)";
        valueInput.value = blockMn();
      } else if (r.checked && r.value === "dp") {
        label.textContent = "Target DP added by this block";
        valueInput.value = 100;
      }
      updateRadioStyles(radios);
      recalcBcp();
    });
  });
  updateRadioStyles(radios);

  renumberBlocks();
  return blockEl;
}

let bcpLabelUid = 0;
function renumberBlocks() {
  const blocks = Array.from(document.querySelectorAll("#bcp-blocks .bcp-block"));
  blocks.forEach((b, i) => {
    b.querySelector(".block-title").textContent = `Block ${i + 1}`;
    // Several identical "Remove block" buttons read the same to a screen reader; name the block.
    const rm = b.querySelector(".bcp-remove-block");
    if (rm) rm.setAttribute("aria-label", `Remove block ${i + 1}`);
    // Every block repeats the same visible labels; name each field by its block title plus its own
    // label, which also follows the target label when the basis switches between Mn and DP.
    const uid = b.dataset.uid || (b.dataset.uid = String(++bcpLabelUid));
    const title = b.querySelector(".block-title");
    title.id = `bcp-bt-${uid}`;
    b.querySelectorAll(".field").forEach((fld, k) => {
      const lab = fld.querySelector("label"), ctl = fld.querySelector("select, input:not([type=radio])");
      if (!lab || !ctl) return;
      lab.id = lab.id || `bcp-bl-${uid}-${k}`;
      ctl.setAttribute("aria-labelledby", `${title.id} ${lab.id}`);
    });
  });
}

// Open on a diblock, so the tab shows what it is for: PMMA then styrene, the
// order in which ATRP and RAFT both reinitiate cleanly, with no caution
// showing. ROMP and FRP stay one block, since the starting example should
// not open on a caution: every second monomer in the ROMP list draws one, and
// a sequential FRP block always does (no living chain end).
function resetBlocks(techniqueId) {
  const monomerSet = techniqueId === "romp" ? CYCLIC_MONOMERS : VINYL_MONOMERS;
  $("bcp-blocks").innerHTML = "";
  const sel = addBlock(monomerSet, true).querySelector(".block-monomer-select");
  if (techniqueId === "romp" || techniqueId === "frp") return;
  const mma = monomerSet.findIndex((m) => /^Methyl methacrylate/.test(m.name));
  if (mma >= 0) {
    sel.value = String(mma);
    sel.dispatchEvent(new Event("change"));
  }
  addBlock(monomerSet, false); // the list's first entry, styrene
}

function readBlockInputs(blockEl) {
  const monomerSelect = blockEl.querySelector(".block-monomer-select");
  const name = monomerSelect.options[monomerSelect.selectedIndex].text.split(" (")[0];
  const targetModeEl = blockEl.querySelector('input[type="radio"]:checked');
  return {
    name,
    mw: parseFloat(blockEl.querySelector(".block-monomer-mw").value),
    density: parseFloat(blockEl.querySelector(".block-monomer-density").value) || null,
    targetMode: targetModeEl ? targetModeEl.value : "dp",
    targetValue: parseFloat(blockEl.querySelector(".block-target-value").value),
    conversionPct: parseFloat(blockEl.querySelector(".block-conversion").value),
  };
}

function renderAgentSection(techniqueId) {
  const cfg = TYPES.find((t) => t.id === techniqueId);
  $("bcp-agent-heading").textContent = cfg.agentLabel;
  $("bcp-agent-macro-label").textContent = `Chain extend from an existing ${cfg.macroTerm} (block copolymer)`;
  $("bcp-agent-normal-fields").innerHTML = `
    <div class="field">
      <label>${cfg.agentLabel}</label>
      <select id="bcp-agent-select">${optionsHTML(cfg.agents)}</select>
    </div>
    <div class="field">
      <label>MW (g/mol)</label>
      <input type="number" id="bcp-agent-mw" value="${cfg.agents[0].mw}" step="any" aria-label="${cfg.agentLabel} MW (g/mol)">
    </div>
  `;
  bindDbSelect($("bcp-agent-select"), $("bcp-agent-mw"), null, cfg.agents, recalcBcp);

  const secCard = $("bcp-secondary-card");
  if (cfg.secondary === "atrp") {
    secCard.style.display = "";
    secCard.innerHTML = `
      <h3>Catalyst system (relative to chain)</h3>
      <label class="checkbox-row">
        <input type="checkbox" id="bcp-cat-enable" checked>
        Include catalyst &amp; ligand in recipe
      </label>
      <div id="bcp-cat-fields" class="subsection">
        <div class="grid">
          <div class="field field-wide">
            <label>Cu source</label>
            <select id="bcp-cat-select">${optionsHTML(ATRP_CU_SOURCES)}</select>
          </div>
          <div class="field">
            <label>Cu source MW (g/mol)</label>
            <input type="number" id="bcp-cat-mw" value="${ATRP_CU_SOURCES[0].mw}" step="any">
          </div>
          <div class="field">
            <label>Cu equivalents (per chain)</label>
            <input type="number" id="bcp-cat-eq" value="1" step="any" min="0">
          </div>
        </div>
        <div class="grid" style="margin-top:12px;">
          <div class="field field-wide">
            <label>Ligand</label>
            <select id="bcp-lig-select">${optionsHTML(ATRP_LIGANDS)}</select>
          </div>
          <div class="field">
            <label>Ligand MW (g/mol)</label>
            <input type="number" id="bcp-lig-mw" value="${ATRP_LIGANDS[0].mw}" step="any">
          </div>
          <div class="field">
            <label>Ligand equivalents (per chain)</label>
            <input type="number" id="bcp-lig-eq" value="1" step="any" min="0">
          </div>
        </div>
      </div>`;
    bindDbSelect($("bcp-cat-select"), $("bcp-cat-mw"), null, ATRP_CU_SOURCES, recalcBcp);
    bindDbSelect($("bcp-lig-select"), $("bcp-lig-mw"), null, ATRP_LIGANDS, recalcBcp);
    $("bcp-lig-select").addEventListener("change", () => {
      setLigandEq($("bcp-lig-select"), $("bcp-lig-eq"), parseFloat($("bcp-cat-eq").value) || 1);
      recalcBcp();
    });
    keepLigandRatio($("bcp-cat-eq"), $("bcp-lig-eq"));
    $("bcp-cat-enable").addEventListener("change", () => {
      const enabled = $("bcp-cat-enable").checked;
      $("bcp-cat-fields").style.opacity = enabled ? "1" : "0.4";
      $("bcp-cat-fields").querySelectorAll("input,select").forEach((i) => (i.disabled = !enabled));
      recalcBcp();
    });
  } else if (cfg.secondary === "raft") {
    secCard.style.display = "";
    secCard.innerHTML = `
      <h3>Radical coinitiator</h3>
      <label class="checkbox-row">
        <input type="checkbox" id="bcp-cat-enable" checked>
        Include a radical initiator in recipe
      </label>
      <div id="bcp-cat-fields" class="subsection">
        <div class="grid">
          <div class="field field-wide">
            <label>Initiator</label>
            <select id="bcp-cat-select">${optionsHTML(RADICAL_INITIATORS)}</select>
          </div>
          <div class="field">
            <label>Initiator MW (g/mol)</label>
            <input type="number" id="bcp-cat-mw" value="${RADICAL_INITIATORS[0].mw}" step="any">
          </div>
          <div class="field">
            <label>[CTA] : [Initiator] ratio</label>
            <input type="number" id="bcp-cat-ratio" value="5" step="any" min="0.01">
            <span class="hint">Typically 5 to 10</span>
          </div>
          <div class="field">
            <label>Reaction temperature (&deg;C)</label>
            <input type="number" id="bcp-cat-temp" value="70" step="any">
          </div>
          <div class="field">
            <label>Time per block (h)</label>
            <input type="number" id="bcp-cat-time" value="8" step="any" min="0">
            <span class="hint">Initiator charged once, at the start</span>
          </div>
        </div>
      </div>`;
    bindDbSelect($("bcp-cat-select"), $("bcp-cat-mw"), null, RADICAL_INITIATORS, recalcBcp);
    $("bcp-cat-enable").addEventListener("change", () => {
      const enabled = $("bcp-cat-enable").checked;
      $("bcp-cat-fields").style.opacity = enabled ? "1" : "0.4";
      $("bcp-cat-fields").querySelectorAll("input,select").forEach((i) => (i.disabled = !enabled));
      recalcBcp();
    });
  } else {
    secCard.style.display = "none";
    secCard.innerHTML = "";
  }
}

// Sequential RAFT: the initiator is charged once, so chains keep dying block
// after block, and every chain dead before the next addition is homopolymer in
// the product. Same estimate as the RAFT tab, evaluated at the end of each block.
function bcpLivingTile(res) {
  if (res.cfg.secondary !== "raft" || !$("bcp-cat-enable") || !$("bcp-cat-enable").checked) return "";
  const ini = RADICAL_INITIATORS[Number($("bcp-cat-select").value)];
  const tC = parseFloat($("bcp-cat-temp").value), hours = parseFloat($("bcp-cat-time").value);
  const ratio = parseFloat($("bcp-cat-ratio").value) || 1;
  const n = res.blockResults.length;
  const ends = res.blockResults.map((b, i) => raftLivingFraction(ini, tC, hours * (i + 1), ratio));
  if (!ends[0]) return `<div class="stat"><div class="label">Living chains (est.)</div><div class="value">&mdash;</div><div class="sub">needs an initiator with a known decomposition rate, a temperature and a time</div></div>`;
  const pct = (x) => (x.living * 100).toFixed(x.living > 0.995 ? 1 : 0) + "%";
  const trail = n > 1 ? ends.map((e, i) => `block ${i + 1}: ${pct(e)}`).join(", ") : `${(ends[0].spent * 100).toFixed(0)}% of the initiator spent`;
  const iniName = $("bcp-cat-select").options[$("bcp-cat-select").selectedIndex].text.split(" (")[0];
  const note = initiatorRateNote(ini, iniName, tC, hours * n, ends[n - 1].spent);
  return `<div class="stat"><div class="label">Living chains after block ${n} (est.)</div><div class="value">${pct(ends[n - 1])}</div><div class="sub">${trail}; ${fmtNum(hours)} h per block at ${fmtNum(tC)}&nbsp;&deg;C, f = 0.5, worst-case termination</div></div>` + note;
}

// Cu as molar ppm of monomer, as on the ATRP tab. All the Cu is present from
// the start, so it is quoted against the block 1 monomer it first meets.
function bcpCuTile(res) {
  if (res.cfg.secondary !== "atrp" || !$("bcp-cat-enable") || !$("bcp-cat-enable").checked) return "";
  const nCat = res.nX_mol * (parseFloat($("bcp-cat-eq").value) || 0);
  const nM1 = res.blockResults[0] && res.blockResults[0].nM;
  if (!(nCat > 0) || !(nM1 > 0)) return "";
  return `<div class="stat"><div class="label">Cu loading</div><div class="value">${fmtNum(nCat / nM1 * 1e6)}&nbsp;ppm</div><div class="sub">molar, relative to the block 1 monomer; ARGET and ICAR ATRP run at about 10&ndash;100&nbsp;ppm</div></div>`;
}

function computeBcpSecondary(res) {
  const cfg = res.cfg;
  let rowsHTML = "";
  const lines = [];
  const masses = [];   // name and grams, for the procedure's too-small-to-weigh check
  if (cfg.secondary === "atrp") {
    if ($("bcp-cat-enable").checked) {
      const catMw = parseFloat($("bcp-cat-mw").value);
      const catEq = parseFloat($("bcp-cat-eq").value) || 0;
      const ligMw = parseFloat($("bcp-lig-mw").value);
      const ligEq = parseFloat($("bcp-lig-eq").value) || 0;
      const catName = $("bcp-cat-select").options[$("bcp-cat-select").selectedIndex].text.split(" (")[0];
      const ligName = $("bcp-lig-select").options[$("bcp-lig-select").selectedIndex].text.split(" (")[0];
      const nCat = res.nX_mol * catEq;
      const mCat = nCat * catMw;
      const nLig = res.nX_mol * ligEq;
      const mLig = nLig * ligMw;
      rowsHTML += `<tr><td>${catName}</td><td class="num">${fmtMol(nCat)}</td><td class="num">${fmtMass(mCat)}</td><td class="num"></td></tr>`;
      rowsHTML += `<tr><td>${ligName}</td><td class="num">${fmtMol(nLig)}</td><td class="num">${fmtMass(mLig)}</td><td class="num"></td></tr>`;
      lines.push(`${catName}: ${fmtMol(nCat)}, ${fmtMass(mCat)}`);
      lines.push(`${ligName}: ${fmtMol(nLig)}, ${fmtMass(mLig)}`);
      masses.push({ name: catName, g: mCat }, { name: ligName, g: mLig });
    }
  } else if (cfg.secondary === "raft") {
    if ($("bcp-cat-enable").checked) {
      const initMw = parseFloat($("bcp-cat-mw").value);
      const ratio = parseFloat($("bcp-cat-ratio").value) || 1;
      const initName = $("bcp-cat-select").options[$("bcp-cat-select").selectedIndex].text.split(" (")[0];
      const nInit = res.nX_mol / ratio;
      const mInit = nInit * initMw;
      rowsHTML += `<tr><td>${initName}</td><td class="num">${fmtMol(nInit)}</td><td class="num">${fmtMass(mInit)}</td><td class="num"></td></tr>`;
      lines.push(`${initName}: ${fmtMol(nInit)}, ${fmtMass(mInit)}`);
      masses.push({ name: initName, g: mInit });
    }
  }
  return { rowsHTML, lines, masses };
}

function computeBcp() {
  const techniqueId = $("bcp-technique").value;
  const cfg = TYPES.find((t) => t.id === techniqueId);
  const macroMode = $("bcp-agent-macro-toggle").checked;
  const mwX = macroMode ? parseFloat($("bcp-agent-macro-mn").value) : parseFloat($("bcp-agent-mw").value);
  const agentName = macroMode
    ? (safeName($("bcp-agent-macro-name").value) || cap(cfg.macroTerm))
    : $("bcp-agent-select").options[$("bcp-agent-select").selectedIndex].text.split(" (")[0];

  // Each error names its inputs (an id, or a block's own field) so the panel can mark them.
  const fail = (error, ...fields) => ({ error, fields });
  if (!(mwX > 0)) return fail("Enter a valid agent / macroinitiator molecular weight.", macroMode ? "bcp-agent-macro-mn" : "bcp-agent-mw");
  const endX = endGroupMass(cfg, $("bcp-agent-select"), mwX, macroMode);   // what the agent leaves on the chain

  const secBad = secondaryInputErrors("bcp", cfg.secondary);
  if (secBad.length) return fail(SECONDARY_INPUT_MSG, ...secBad);

  const blockEls = Array.from(document.querySelectorAll("#bcp-blocks .bcp-block"));
  if (blockEls.length === 0) return { error: "Add at least one block." };

  const b1 = readBlockInputs(blockEls[0]);
  if (!(b1.mw > 0)) return fail("Block 1: monomer MW must be greater than zero.", blockEls[0].querySelector(".block-monomer-mw"));

  const DP1 = b1.targetMode === "mn" ? (b1.targetValue - endX) / b1.mw : b1.targetValue;
  if (!isFinite(DP1) || DP1 <= 0) {
    return fail("Block 1: target Mₙ must exceed the agent/macroinitiator Mₙ (or choose a positive DP).", blockEls[0].querySelector(".block-target-value"));
  }

  const scaleMode = document.querySelector('input[name="bcp-scale-mode"]:checked').value;
  let nM1;
  let volTotalL = null;
  if (scaleMode === "mass") {
    const v = parseFloat($("bcp-scale-mass").value);
    if (!(v > 0)) return fail("Enter a Block 1 monomer mass above zero.", "bcp-scale-mass");
    nM1 = v / b1.mw;
  } else if (scaleMode === "moles") {
    const v = parseFloat($("bcp-scale-moles").value);
    if (!(v > 0)) return fail("Enter a Block 1 monomer amount above zero.", "bcp-scale-moles");
    nM1 = v / 1000;
  } else {
    const conc = parseFloat($("bcp-target-conc").value);
    const vol = parseFloat($("bcp-scale-volume").value);
    if (!(conc > 0) || !(vol > 0)) return fail("Enter a target concentration and a total volume above zero.", ...[!(conc > 0) && "bcp-target-conc", !(vol > 0) && "bcp-scale-volume"].filter(Boolean));
    nM1 = (conc * vol) / 1000;
    volTotalL = vol / 1000;
  }
  const nX_mol = nM1 / DP1;

  if (scaleMode !== "conc") {
    const targetConcRaw = parseFloat($("bcp-target-conc").value);
    if (targetConcRaw > 0) volTotalL = nM1 / targetConcRaw;
  }

  let cumulativeMnFull = endX;
  const blockResults = [];
  for (let i = 0; i < blockEls.length; i++) {
    const b = readBlockInputs(blockEls[i]);
    if (!(b.mw > 0)) return fail(`Block ${i + 1}: monomer MW must be greater than zero.`, blockEls[i].querySelector(".block-monomer-mw"));
    if (b.density != null && !(b.density > 0)) return fail(`Block ${i + 1}: monomer density must be above zero, or left blank to skip the volumes.`, blockEls[i].querySelector(".block-monomer-density"));
    if (!(b.conversionPct > 0 && b.conversionPct <= 100)) return fail(`Block ${i + 1}: conversion must be above 0 and at most 100%.`, blockEls[i].querySelector(".block-conversion"));
    const DPi = b.targetMode === "mn" ? (b.targetValue - cumulativeMnFull) / b.mw : b.targetValue;
    if (!isFinite(DPi) || DPi <= 0) {
      return fail(`Block ${i + 1}: target cumulative Mₙ must exceed the Mₙ after the previous block (or choose a positive DP).`, blockEls[i].querySelector(".block-target-value"));
    }
    const nMi = nX_mol * DPi;
    const massMi = nMi * b.mw;
    const volMi = b.density ? massMi / b.density : null;
    const mnAfterFull = cumulativeMnFull + DPi * b.mw;
    const conv = b.conversionPct / 100;
    const mnPredicted = cumulativeMnFull + DPi * conv * b.mw;
    blockResults.push({
      index: i, name: b.name, mw: b.mw, DP: DPi, conversionPct: b.conversionPct,
      nM: nMi, massM: massMi, volM: volMi,
      mnBeforeFull: cumulativeMnFull, mnAfterFull, mnPredicted,
    });
    cumulativeMnFull = mnAfterFull;
  }

  const totalDP = blockResults.reduce((s, b) => s + b.DP, 0);
  const totalMnFull = cumulativeMnFull;
  // Both percentages over the blocks built here, so each column sums to 100;
  // dividing mass by the whole chain Mn counted end groups (or a macroinitiator) in.
  const totalBlockMass = blockResults.reduce((s, b) => s + b.DP * b.mw, 0);
  blockResults.forEach((b) => {
    b.molPct = (b.DP / totalDP) * 100;
    b.wtPct = ((b.DP * b.mw) / totalBlockMass) * 100;
  });

  const massX = nX_mol * mwX;
  let solventVolumeML = null;
  if (volTotalL != null && blockResults[0].volM != null) {
    solventVolumeML = volTotalL * 1000 - blockResults[0].volM;
  }

  const actualConc = volTotalL ? nM1 / volTotalL : null;
  const totalMnPredicted = blockResults[blockResults.length - 1].mnPredicted;

  return {
    error: null, cfg, macroMode, mwX, agentName, massX, nX_mol,
    blockResults, totalMnFull, totalMnPredicted, volTotalL, solventVolumeML, actualConc,
  };
}

function buildBcpRecipeText(res, secondary) {
  const lines = [];
  const n = res.blockResults.length;
  lines.push(`Block copolymer recipe (${res.cfg.label}), ${n} block${n === 1 ? "" : "s"}`);
  const predicted = fmtNum(res.totalMnPredicted) !== fmtNum(res.totalMnFull) ? `; predicted at stated conversions: ${fmtNum(res.totalMnPredicted)} g/mol` : "";
  lines.push(`Final Mₙ at full conversion: ${fmtNum(res.totalMnFull)} g/mol${predicted}`);
  lines.push("");
  res.blockResults.forEach((b) => {
    lines.push(`Block ${b.index + 1} (${b.name}): DP ${fmtNum(b.DP)}, cumulative Mₙ ${fmtNum(b.mnAfterFull)} g/mol (${fmtNum(b.molPct)} mol%, ${fmtNum(b.wtPct)} wt%)`);
  });
  lines.push("");
  lines.push(`${res.agentName}: ${fmtMol(res.nX_mol)}, ${fmtMass(res.massX)}`);
  secondary.lines.forEach((l) => lines.push(l));
  res.blockResults.forEach((b) => {
    lines.push(`Block ${b.index + 1} monomer, ${b.name}: ${fmtMol(b.nM)}, ${fmtMass(b.massM)}${b.volM != null ? `, ${fmtVol(b.volM)}` : ""}`);
  });
  if (res.volTotalL != null) {
    lines.push(`Solvent (to initial volume): ${res.solventVolumeML != null ? fmtVol(res.solventVolumeML) : `to ${fmtVol(res.volTotalL * 1000)}`}`);
    lines.push(`Initial reaction volume: ${fmtVol(res.volTotalL * 1000)}`);
  }
  // As the single-technique copy does: what is too small to weigh, with its stock.
  const prefs = getStockPrefs();
  const stocks = (res.macroMode ? [] : [{ name: res.agentName, g: res.massX }]).concat(secondary.masses)
    .map((m) => ({ name: m.name, plan: planStockSolution(m.g, prefs) })).filter((m) => m.plan);
  if (stocks.length) {
    lines.push("");
    lines.push(`Stock solutions (components below ${fmtNum(prefs.minWeighMg)} mg):`);
    stocks.forEach(({ name, plan }) => lines.push(`  ${name}: dissolve ${fmtNum(plan.massMg)} mg in ${fmtNum(plan.volML)} mL (${fmtNum(plan.concMgML)} mg/mL), deliver ${fmtUL(plan.aliquotUL)}`));
  }
  return lines.join("\n");
}

// Leaving-group family of a listed vinyl monomer, by name: methacrylates (3)
// reinitiate from anything, acrylates/acrylamides/styrenics/AN (2) from each
// other, vinyl esters (1) from nothing else. Same ranking as the RAFT chooser.
function monomerFamily(name) {
  const n = String(name).toLowerCase();
  if (/vinyl acetate|vinyl ester/.test(n)) return { rank: 1, fam: "vinyl ester" };
  if (/methacryl/.test(n)) return { rank: 3, fam: "methacrylate" };
  if (/styrene|vinylpyridine/.test(n)) return { rank: 2, fam: "styrenic" };
  if (/acrylamide/.test(n)) return { rank: 2, fam: "acrylamide" };
  if (/acrylonitrile/.test(n)) return { rank: 2, fam: "acrylonitrile" };
  if (/acryl/.test(n)) return { rank: 2, fam: "acrylate" };
  return null;
}

// One note per problem pair, for the controlled radical methods only (ROMP
// has its own monomers and FRP has no living chain end to extend).
function blockOrderNotes(res) {
  const tech = res.cfg.id;
  if (tech === "frp" && res.blockResults.length > 1) {
    return `<p class="guide-note calc-advice"><strong>No living chain end:</strong> free-radical chains terminate within seconds of starting, so a monomer added after the first block polymerizes into a separate homopolymer, not a second block. These amounts are a feed ratio only. A free-radical block copolymer is made from a macroinitiator, a first block that carries azo or peroxide groups (tick the macroinitiator option above), or by switching to ATRP or RAFT.</p>`;
  }
  if (tech !== "atrp" && tech !== "raft") return "";
  const notes = [];
  const an = (w) => (/^[aeiou]/i.test(w) ? "an " : "a ") + w;
  res.blockResults.forEach((b, i) => {
    if (i === 0) return;
    const prev = monomerFamily(res.blockResults[i - 1].name);
    const cur = monomerFamily(b.name);
    if (!prev || !cur) return;
    if (prev.rank >= 2 && cur.rank === 1) {
      notes.push(`Block ${i + 1} (${cur.fam}) after ${an(prev.fam)} block: no conventional ${res.cfg.label} system controls both: one active enough for the ${prev.fam} block traps the vinyl ester radical and inhibits it, and one gentle enough for the vinyl ester leaves the ${prev.fam} uncontrolled.${tech === "raft" ? " A switchable dithiocarbamate is the usual route (see the RAFT tab's agent chooser)." : ""}`);
    } else if (prev.rank === 1 && cur.rank >= 2) {
      notes.push(`Block ${i + 1} (${cur.fam}) after a vinyl ester block: a vinyl-ester-ended macro-agent has a very low transfer constant toward ${an(cur.fam)}, so control is lost. Make the ${cur.fam} block first.`);
    } else if (prev.rank < cur.rank) {
      notes.push(`Block ${i + 1} (${cur.fam}) after ${an(prev.fam)} block: the ${prev.fam} chain end is a poorer leaving group than ${an(cur.fam)} radical needs, so reinitiation is slow and incomplete and leaves a dead-chain shoulder. Grow the ${cur.fam} block first${tech === "atrp" ? ", or switch to a CuCl catalyst for this step (halogen exchange)" : ""}.`);
    }
  });
  return notes.map((t) => `<p class="guide-note calc-advice"><strong>Block order:</strong> ${t}</p>`).join("");
}

// The single-technique tabs' monomer and agent-match notes, per block (each
// monomer once), labelled with the block they concern.
function bcpMonomerNotes(res) {
  const tech = res.cfg.id;
  const cuOn = tech === "atrp" && $("bcp-cat-enable") && $("bcp-cat-enable").checked && $("bcp-cat-select");
  const agentSelBcp = $("bcp-agent-select");
  const macroBcp = $("bcp-agent-macro-toggle") && $("bcp-agent-macro-toggle").checked;
  const rompCat = tech === "romp" && agentSelBcp && !macroBcp ? res.cfg.agents[Number(agentSelBcp.value)] : null;
  const catHtml = catalystNotes(tech, cuOn && (ATRP_CU_SOURCES[Number($("bcp-cat-select").value)] || {}).name, rompCat && rompCat.name);
  const sel = $("bcp-agent-select");
  const macro = $("bcp-agent-macro-toggle") && $("bcp-agent-macro-toggle").checked;
  const cta = tech === "raft" && sel && !macro ? res.cfg.agents[Number(sel.value)] : null;
  const seen = new Set();
  let html = "";
  res.blockResults.forEach((b) => {
    if (seen.has(b.name)) return;
    seen.add(b.name);
    const tag = ` (Block ${b.index + 1})`;
    html += techniqueMonomerNote(tech, b.name).replace("Monomer note:</strong>", `Monomer note${tag}:</strong>`);
    if (cta) html += raftAgentNote(b.name, cta).replace("Agent match:</strong>", `Agent match${tag}:</strong>`);
  });
  // The small-molecule initiator starts only Block 1; later blocks grow from
  // the previous chain end, which blockOrderNotes judges.
  if (tech === "atrp" && !macro && res.blockResults[0]) {
    html += atrpInitiatorNote(res.blockResults[0].name, res.agentName).replace("Initiator note:</strong>", "Initiator note (Block 1):</strong>");
  }
  return html + catHtml;
}

function renderBcpResults(res) {
  const body = $("bcp-results-body");
  markInvalid($("panel-bcp"), (res.fields || []).map((f) => [f, false]));
  if (res.error) {
    body.innerHTML = `<div class="error-msg">${res.error}</div>`;
    return;
  }

  const statGrid = `
    <div class="stat-grid">
      <div class="stat stat--primary" data-bar="Final Mₙ">
        <div class="label">Final Mₙ at full conversion</div>
        <div class="value">${fmtNum(res.totalMnFull)}</div>
        <div class="sub">g/mol</div>
      </div>
      ${/* with every block at full conversion this repeats the tile above it */ fmtNum(res.totalMnPredicted) !== fmtNum(res.totalMnFull) ? `
      <div class="stat">
        <div class="label">Predicted final Mₙ</div>
        <div class="value">${fmtNum(res.totalMnPredicted)}</div>
        <div class="sub">g/mol, at stated conversions</div>
      </div>` : ""}
      <div class="stat" title="${escapeHtml(res.cfg.dispersityNote)}">
        <div class="label">Typical Đ (${res.cfg.label})</div>
        <div class="value">${res.cfg.typicalDj}</div>
        <div class="sub">literature range, not calculated</div>
      </div>
      ${res.actualConc != null ? `
      <div class="stat">
        <div class="label">Block 1 concentration</div>
        <div class="value">${fmtNum(res.actualConc)}</div>
        <div class="sub">mol/L</div>
      </div>` : ""}
      ${bcpLivingTile(res)}
      ${bcpCuTile(res)}
    </div>
  `;

  // Every block at full conversion: the set-conversion column would repeat the one before it.
  const showConv = res.blockResults.some((b) => Math.abs(b.mnPredicted - b.mnAfterFull) > 1e-6 * b.mnAfterFull);
  const blockRows = res.blockResults.map((b) => `
    <tr>
      <td>Block ${b.index + 1}: ${nameBreaks(b.name)}</td>
      <td class="num">${fmtNum(b.DP)}</td>
      <td class="num" data-mn="${b.mnAfterFull}">${fmtNum(b.mnAfterFull)}</td>
      ${showConv ? `<td class="num" data-mn="${b.mnPredicted}">${fmtNum(b.mnPredicted)}</td>` : ""}
      <td class="num">${fmtNum(b.molPct)}</td>
      <td class="num">${fmtNum(b.wtPct)}</td>
    </tr>`).join("");

  const secondary = computeBcpSecondary(res);

  const monomerRows = res.blockResults.map((b, i) => `
    <tr>
      <td>Block ${b.index + 1} monomer, ${b.name}${i > 0 ? ` (add after Block ${i} reaches target conversion)` : ""}</td>
      <td class="num">${fmtMol(b.nM)}</td>
      <td class="num">${fmtMass(b.massM)}</td>
      <td class="num">${b.volM != null ? fmtVol(b.volM) : ""}</td>
    </tr>`).join("");

  const volumeRows = res.volTotalL != null ? `
    <tr>
      <td>Solvent (to initial volume, Block 1 charge)</td>
      <td class="num"></td><td class="num"></td>
      <td class="num">${res.solventVolumeML != null ? fmtVol(res.solventVolumeML) : `to ${fmtVol(res.volTotalL * 1000)}`}</td>
    </tr>
    <tr>
      <td><strong>Initial reaction volume (Block 1)</strong></td>
      <td class="num"></td><td class="num"></td>
      <td class="num"><strong>${fmtVol(res.volTotalL * 1000)}</strong></td>
    </tr>
  ` : "";

  const bcpSteps = (function () {
    const first = res.blockResults[0];
    const steps = [
      `Set up Block 1 exactly as a normal ${res.cfg.label} run: charge ${fmtMass(res.massX)} of ${prose(res.agentName)}${secondary.masses.length ? " plus the catalyst/initiator system from the recipe table" : ""}, then ${fmtMass(first.massM)}${first.volM != null ? ` (${fmtVol(first.volM)})` : ""} of ${prose(first.name)}${res.cfg.id === "romp" ? "" : " (inhibitor removed)"}.${res.volTotalL != null ? ` Add solvent to roughly ${fmtVol(res.volTotalL * 1000)}.` : ""}`,
      `Degas thoroughly (see the <a href="air-free-technique.html">air-free guide</a>) and run at ${(() => {
        // The RAFT card now asks for a temperature; use it, so the steps and the living-chain tile agree.
        const tC = res.cfg.secondary === "raft" && $("bcp-cat-enable") && $("bcp-cat-enable").checked ? parseFloat($("bcp-cat-temp").value) : NaN;
        return isFinite(tC) ? `${fmtNum(tC)}&nbsp;&deg;C` : "your chosen temperature";
      })()}, tracking conversion by aliquot (see <a href="conversion-monitoring.html">monitoring conversion</a>).`,
    ];
    // This tab has no stock planner of its own; send anything too small to
    // weigh to the Stock solutions tab, against the same weighing floor.
    const minG = getStockPrefs().minWeighMg / 1000;
    const small = (res.macroMode ? [] : [{ name: res.agentName, g: res.massX }]).concat(secondary.masses).filter((m) => m.g > 0 && m.g < minG).map((m) => m.name);
    if (small.length) steps.unshift(`Dose ${small.length > 1 ? `${small.slice(0, -1).join(", ")} and ${small[small.length - 1]}` : small[0]} from stock solutions: ${small.length > 1 ? "each is" : "it is"} under ${fmtNum(minG * 1000)}&nbsp;mg, and the <a href="#stock">Stock solutions tab</a> plans one.`);
    res.blockResults.slice(1).forEach((b, i) => {
      steps.push(
        `When Block ${i + 1} reaches its target conversion, pull a sample for GPC/NMR, then add ${fmtMass(b.massM)}${b.volM != null ? ` (${fmtVol(b.volM)})` : ""} of degassed ${prose(b.name)} directly to the living reaction. ${res.cfg.id === "romp" ? "Add it promptly: the ruthenium chain end does not survive isolation, so ROMP blocks are grown in one pot." : `(Alternatively, isolate and purify the intermediate as a ${res.cfg.macroTerm} and start a fresh polymerization: cleaner blocks, but more work.)`}`
      );
    });
    // One block from a small-molecule agent is an ordinary run, not a chain extension.
    const extension = res.blockResults.length > 1 || res.macroMode;
    steps.push(
      extension ? `Chain-end fidelity is everything in sequential addition. Keep conversions per block in the range where the chain ends stay living for your technique, and keep everything rigorously degassed between additions.` : "",
      `After the final block, ${res.cfg.id === "romp" && res.nX_mol > 0
        ? `quench with about ${fmtVol(+(res.nX_mol * 100 * 72.11 / 0.753).toPrecision(2))} of ethyl vinyl ether (roughly 100 equivalents versus catalyst) for 15&ndash;30 min`
        : `quench as usual for ${res.cfg.label}`}, precipitate into a suitable non-solvent, filter, and dry under vacuum.`,
      extension
        ? `Characterize each stage: a clean shift of the whole GPC trace to higher molecular weight after each block, without a residual low-MW shoulder, is the signature of successful chain extension.`
        : `Characterize: M<sub>n</sub> and &#272; by GPC, composition and end groups by NMR.`
    );
    return steps.filter(Boolean);
  })();

  body.innerHTML = `
    ${statGrid}
    ${blockOrderNotes(res)}
    ${bcpMonomerNotes(res)}
    <div class="table-scroll">
    <table class="recipe recipe-data recipe-tight bcp-blocks">
      <thead><tr><th>Block</th><th>DP added</th><th>Mₙ at 100% (g/mol)</th>${showConv ? "<th>Mₙ at set conv. (g/mol)</th>" : ""}<th>mol%</th><th>wt%</th></tr></thead>
      <tbody>${blockRows}</tbody>
    </table>
    </div>
    <h3 style="margin-top:18px;">Recipe (order of addition)</h3>
    <div class="table-scroll">
    <table class="recipe recipe-data">
      <thead><tr><th>Component</th><th>Amount</th><th>Mass</th><th>Volume</th></tr></thead>
      <tbody>
        <tr><td>${nameBreaks(res.agentName)}</td><td class="num">${fmtMol(res.nX_mol)}</td><td class="num">${fmtMass(res.massX)}</td><td class="num"></td></tr>
        ${secondary.rowsHTML}
        ${monomerRows}
        ${volumeRows}
      </tbody>
    </table>
    </div>
    ${procedureBlock(`sequential ${res.cfg.label}`, bcpSteps, false)}
    <div class="actions">
      <button class="copy-btn" id="bcp-copy-btn">Copy recipe as text</button>
    </div>
  `;

  const copyBtn = $("bcp-copy-btn");
  copyBtn.addEventListener("click", () => {
    copyWithFeedback(copyBtn, buildBcpRecipeText(res, secondary) + adviceText(panelAdvice("bcp")));
  });
}

function recalcBcp() {
  renderBcpResults(computeBcp());
}

function collectBcpState() {
  const state = { blocks: [] };
  state.technique = $("bcp-technique").value;
  state.macroMode = $("bcp-agent-macro-toggle").checked;
  state.macroName = $("bcp-agent-macro-name").value;
  state.macroMn = $("bcp-agent-macro-mn").value;
  if (!state.macroMode) {
    state.agentSelect = $("bcp-agent-select").value;
    state.agentMw = $("bcp-agent-mw").value;
  }

  const cfg = TYPES.find((t) => t.id === state.technique);
  if (cfg.secondary === "atrp" || cfg.secondary === "raft") {
    state.secEnable = $("bcp-cat-enable").checked;
    state.secSelect = $("bcp-cat-select").value;
    state.secMw = $("bcp-cat-mw").value;
    if (cfg.secondary === "atrp") {
      state.ligSelect = $("bcp-lig-select").value;
      state.ligMw = $("bcp-lig-mw").value;
      state.catEq = $("bcp-cat-eq").value;
      state.ligEq = $("bcp-lig-eq").value;
    } else {
      state.ctaRatio = $("bcp-cat-ratio").value;
      state.ctaTemp = $("bcp-cat-temp").value;
      state.ctaTime = $("bcp-cat-time").value;
    }
  }

  state.scaleMode = document.querySelector('input[name="bcp-scale-mode"]:checked').value;
  state.scaleMass = $("bcp-scale-mass").value;
  state.scaleMoles = $("bcp-scale-moles").value;
  state.scaleVolume = $("bcp-scale-volume").value;
  state.targetConc = $("bcp-target-conc").value;

  document.querySelectorAll("#bcp-blocks .bcp-block").forEach((blockEl) => {
    const targetModeEl = blockEl.querySelector('input[type="radio"]:checked');
    state.blocks.push({
      monomerSelect: blockEl.querySelector(".block-monomer-select").value,
      mw: blockEl.querySelector(".block-monomer-mw").value,
      density: blockEl.querySelector(".block-monomer-density").value,
      targetMode: targetModeEl ? targetModeEl.value : "mn",
      targetValue: blockEl.querySelector(".block-target-value").value,
      conversion: blockEl.querySelector(".block-conversion").value,
    });
  });

  return state;
}

function applyBcpState(state) {
  $("bcp-technique").value = state.technique;
  $("bcp-technique").dispatchEvent(new Event("change", { bubbles: true }));

  $("bcp-agent-macro-toggle").checked = !!state.macroMode;
  $("bcp-agent-macro-toggle").dispatchEvent(new Event("change", { bubbles: true }));
  $("bcp-agent-macro-name").value = state.macroName || "";
  $("bcp-agent-macro-mn").value = state.macroMn || "";
  if (!state.macroMode && state.agentSelect !== undefined) {
    $("bcp-agent-select").value = state.agentSelect;
    $("bcp-agent-mw").value = state.agentMw;
  }

  if (state.secEnable !== undefined) {
    $("bcp-cat-enable").checked = state.secEnable;
    $("bcp-cat-enable").dispatchEvent(new Event("change", { bubbles: true }));
    $("bcp-cat-select").value = state.secSelect;
    $("bcp-cat-mw").value = state.secMw;
    if (state.ligSelect !== undefined) {
      $("bcp-lig-select").value = state.ligSelect;
      $("bcp-lig-mw").value = state.ligMw;
      $("bcp-cat-eq").value = state.catEq;
      $("bcp-lig-eq").value = state.ligEq;
    }
    if (state.ctaRatio !== undefined) {
      $("bcp-cat-ratio").value = state.ctaRatio;
    }
    if (state.ctaTemp !== undefined) $("bcp-cat-temp").value = state.ctaTemp;
    if (state.ctaTime !== undefined) $("bcp-cat-time").value = state.ctaTime;
  }

  const scaleRadio = document.querySelector(`input[name="bcp-scale-mode"][value="${state.scaleMode}"]`);
  if (scaleRadio) {
    scaleRadio.checked = true;
    scaleRadio.dispatchEvent(new Event("change", { bubbles: true }));
  }
  $("bcp-scale-mass").value = state.scaleMass != null ? state.scaleMass : "";
  $("bcp-scale-moles").value = state.scaleMoles != null ? state.scaleMoles : "";
  $("bcp-scale-volume").value = state.scaleVolume != null ? state.scaleVolume : "";
  $("bcp-target-conc").value = state.targetConc != null ? state.targetConc : "";

  const monomerSet = state.technique === "romp" ? CYCLIC_MONOMERS : VINYL_MONOMERS;
  $("bcp-blocks").innerHTML = "";
  (state.blocks || []).forEach((blockState, i) => {
    const blockEl = addBlock(monomerSet, i === 0);
    blockEl.querySelector(".block-monomer-select").value = blockState.monomerSelect;
    blockEl.querySelector(".block-monomer-mw").value = blockState.mw;
    blockEl.querySelector(".block-monomer-density").value = blockState.density;
    const radio = blockEl.querySelector(`input[type="radio"][value="${blockState.targetMode}"]`);
    if (radio) {
      radio.checked = true;
      radio.dispatchEvent(new Event("change", { bubbles: true }));
    }
    blockEl.querySelector(".block-target-value").value = blockState.targetValue;
    blockEl.querySelector(".block-conversion").value = blockState.conversion;
  });
  if (!state.blocks || !state.blocks.length) resetBlocks(state.technique);

  recalcBcp();
}

function wireBlockCopolymerPanel() {
  renderAgentSection("atrp");
  resetBlocks("atrp");

  $("bcp-technique").addEventListener("change", () => {
    const t = $("bcp-technique").value;
    renderAgentSection(t);
    resetBlocks(t);
    recalcBcp();
  });

  const macroToggle = $("bcp-agent-macro-toggle");
  macroToggle.addEventListener("change", () => {
    $("bcp-agent-normal-fields").style.display = macroToggle.checked ? "none" : "";
    $("bcp-agent-macro-fields").style.display = macroToggle.checked ? "" : "none";
    recalcBcp();
  });
  $("bcp-agent-macro-name").addEventListener("input", recalcBcp);

  const scaleModeRadios = document.querySelectorAll('input[name="bcp-scale-mode"]');
  scaleModeRadios.forEach((r) => {
    r.addEventListener("change", () => {
      applyScaleModeGeneric("bcp");
      updateRadioStyles(scaleModeRadios);
      recalcBcp();
    });
  });
  updateRadioStyles(scaleModeRadios);
  applyScaleModeGeneric("bcp");

  $("bcp-add-block").addEventListener("click", () => {
    const t = $("bcp-technique").value;
    const monomerSet = t === "romp" ? CYCLIC_MONOMERS : VINYL_MONOMERS;
    addBlock(monomerSet, false);
    recalcBcp();
  });

  $("bcp-blocks").addEventListener("click", (e) => {
    if (e.target.matches(".bcp-remove-block")) {
      e.target.closest(".bcp-block").remove();
      renumberBlocks();
      recalcBcp();
      $("bcp-add-block").focus(); // the pressed button is gone; keep keyboard users in the block list
    }
  });
  $("bcp-blocks").addEventListener("input", (e) => {
    if (e.target.matches('input[type="number"]')) recalcBcp();
  });

  const panelRoot = $("panel-bcp");
  panelRoot.addEventListener("input", (e) => {
    if (e.target.matches('input[type="number"]') && !e.target.closest("#bcp-blocks")) recalcBcp();
  });
  panelRoot.addEventListener("change", (e) => {
    if (e.target.matches("select") && !e.target.closest("#bcp-blocks")) recalcBcp();
  });

  recalcBcp();

  wirePresetBar("bcp", collectBcpState, applyBcpState);
}

/* ---------------------------------------------------------------------
   Stock Solutions
--------------------------------------------------------------------- */

function stockSolutionsTemplate() {
  return `
    <div class="panel-head">
      <div>
        <h2>Stock solutions</h2>
        <p>Prepare, dilute and dispense stock solutions for any reagent.</p>
      </div>
      <button type="button" class="copy-btn print-btn" onclick="window.print()">Print</button>
    </div>

    ${presetBarHTML("stock")}

    <div class="card">
      <h3>Prepare a stock solution</h3>
      <div class="grid">
        <div class="field">
          <label>Solute name</label>
          <input type="text" id="stock-prep-name" placeholder="e.g. CuBr" value="Reagent">
        </div>
        <div class="field">
          <label>MW (g/mol)</label>
          <input type="number" id="stock-prep-mw" value="143.45" step="any" min="0">
        </div>
      </div>
      <div class="field" style="margin:12px 0;">
        <label>Solve for</label>
        <div class="radio-row">
          <label class="radio-opt"><input type="radio" name="stock-prep-mode" value="mass" checked> Mass needed</label>
          <label class="radio-opt"><input type="radio" name="stock-prep-mode" value="conc"> Concentration achieved</label>
          <label class="radio-opt"><input type="radio" name="stock-prep-mode" value="vol"> Volume needed</label>
        </div>
      </div>
      <div class="grid">
        <div class="field" id="stock-prep-mass-field" style="display:none;">
          <label>Mass available (g)</label>
          <input type="number" id="stock-prep-mass" value="0.1" step="any" min="0">
        </div>
        <div class="field" id="stock-prep-conc-field">
          <label>Target concentration (mol/L)</label>
          <input type="number" id="stock-prep-conc" value="0.1" step="any" min="0">
        </div>
        <div class="field" id="stock-prep-vol-field">
          <label>Target volume (mL)</label>
          <input type="number" id="stock-prep-vol" value="10" step="any" min="0">
        </div>
      </div>
      <div id="stock-prep-results" style="margin-top:16px;"></div>
    </div>

    <div class="card">
      <h3>Dilute a stock <span style="font-weight:400; color:var(--text-dim); font-size:0.8em;">(C&#8321;V&#8321; = C&#8322;V&#8322;)</span></h3>
      <div class="grid">
        <div class="field">
          <label>Stock concentration, C&#8321; (mol/L)</label>
          <input type="number" id="stock-dilute-c1" value="1" step="any" min="0">
        </div>
        <div class="field">
          <label>Target concentration, C&#8322; (mol/L)</label>
          <input type="number" id="stock-dilute-c2" value="0.1" step="any" min="0">
        </div>
        <div class="field">
          <label>Target final volume, V&#8322; (mL)</label>
          <input type="number" id="stock-dilute-v2" value="10" step="any" min="0">
        </div>
      </div>
      <div id="stock-dilute-results" style="margin-top:16px;"></div>
    </div>

    <div class="card">
      <h3>Dispense a stock for a target amount</h3>
      <div class="grid">
        <div class="field">
          <label>Stock concentration (mol/L)</label>
          <input type="number" id="stock-dispense-conc" value="0.1" step="any" min="0">
        </div>
      </div>
      <div class="field" style="margin:12px 0;">
        <label>Target amount by</label>
        <div class="radio-row">
          <label class="radio-opt"><input type="radio" name="stock-dispense-mode" value="moles" checked> Moles</label>
          <label class="radio-opt"><input type="radio" name="stock-dispense-mode" value="mass"> Mass</label>
        </div>
      </div>
      <div class="grid">
        <div class="field" id="stock-dispense-moles-field">
          <label>Target amount (mmol)</label>
          <input type="number" id="stock-dispense-moles" value="0.5" step="any" min="0">
        </div>
        <div class="field" id="stock-dispense-mass-field" style="display:none;">
          <label>Target mass (mg)</label>
          <input type="number" id="stock-dispense-mass" value="50" step="any" min="0">
        </div>
        <div class="field" id="stock-dispense-mw-field" style="display:none;">
          <label>MW (g/mol)</label>
          <input type="number" id="stock-dispense-mw" value="143.45" step="any" min="0">
        </div>
      </div>
      <div class="stat-grid" id="stock-dispense-results" style="margin-top:16px;"></div>
    </div>
  `;
}

function applyStockPrepMode() {
  const mode = document.querySelector('input[name="stock-prep-mode"]:checked').value;
  $("stock-prep-mass-field").style.display = mode === "mass" ? "none" : "";
  $("stock-prep-conc-field").style.display = mode === "conc" ? "none" : "";
  $("stock-prep-vol-field").style.display = mode === "vol" ? "none" : "";
}

function applyStockDispenseMode() {
  const mode = document.querySelector('input[name="stock-dispense-mode"]:checked').value;
  $("stock-dispense-moles-field").style.display = mode === "mass" ? "none" : "";
  $("stock-dispense-mass-field").style.display = mode === "moles" ? "none" : "";
  $("stock-dispense-mw-field").style.display = mode === "moles" ? "none" : "";
}

// The inputs an error names get aria-invalid (red border); each recalc clears its own section first.
// A marked field is described by the message that explains it, so a screen reader
// says why on focus: the message in the field's own card (the stock calculators),
// else the one in its tab (Results). Runs after each render, once both exist.
let errorMsgSeq = 0;
function describeInvalidFields(root) {
  root.querySelectorAll("[aria-describedby^='calc-error-']").forEach((f) => {
    if (f.getAttribute("aria-invalid") !== "true") f.removeAttribute("aria-describedby");
  });
  root.querySelectorAll('[aria-invalid="true"]').forEach((f) => {
    const card = f.closest(".card"), panel = f.closest(".panel");
    const msg = (card && card.querySelector(".error-msg")) || (panel && panel.querySelector(".error-msg"));
    if (!msg) return;
    if (!msg.id) msg.id = "calc-error-" + (++errorMsgSeq);
    f.setAttribute("aria-describedby", msg.id);
  });
}

function markInvalid(scope, checks) {
  scope.querySelectorAll("[aria-invalid]").forEach((e) => e.removeAttribute("aria-invalid"));
  checks.forEach(([id, ok]) => { const input = typeof id === "string" ? $(id) : id; if (!ok && input) input.setAttribute("aria-invalid", "true"); });
}

function recalcStockPrepare() {
  const out = $("stock-prep-results");
  const card = out.closest(".card");
  markInvalid(card, []);
  const mw = parseFloat($("stock-prep-mw").value);
  const mode = document.querySelector('input[name="stock-prep-mode"]:checked').value;
  const name = ($("stock-prep-name").value || "Solute").trim();

  if (!(mw > 0)) { markInvalid(card, [["stock-prep-mw", false]]); out.innerHTML = '<div class="error-msg">Enter a valid MW.</div>'; return; }

  let massG, concM, volL;
  if (mode === "mass") {
    concM = parseFloat($("stock-prep-conc").value);
    volL = parseFloat($("stock-prep-vol").value) / 1000;
    if (!(concM >= 0) || !(volL >= 0)) { markInvalid(card, [["stock-prep-conc", concM >= 0], ["stock-prep-vol", volL >= 0]]); out.innerHTML = '<div class="error-msg">Enter a valid concentration and volume.</div>'; return; }
    massG = concM * volL * mw;
  } else if (mode === "conc") {
    massG = parseFloat($("stock-prep-mass").value);
    volL = parseFloat($("stock-prep-vol").value) / 1000;
    if (!(massG >= 0) || !(volL > 0)) { markInvalid(card, [["stock-prep-mass", massG >= 0], ["stock-prep-vol", volL > 0]]); out.innerHTML = '<div class="error-msg">Enter a valid mass and volume.</div>'; return; }
    concM = (massG / mw) / volL;
  } else {
    massG = parseFloat($("stock-prep-mass").value);
    concM = parseFloat($("stock-prep-conc").value);
    if (!(massG >= 0) || !(concM > 0)) { markInvalid(card, [["stock-prep-mass", massG >= 0], ["stock-prep-conc", concM > 0]]); out.innerHTML = '<div class="error-msg">Enter a valid mass and concentration.</div>'; return; }
    volL = (massG / mw) / concM;
  }

  out.innerHTML = `
    <div class="stat-grid">
    <div class="stat stat--primary"><div class="label">${escapeHtml(name)} mass</div><div class="value">${fmtMass(massG)}</div></div>
    <div class="stat"><div class="label">Concentration</div><div class="value">${fmtNum(concM)} mol/L</div></div>
    <div class="stat"><div class="label">Volume</div><div class="value">${fmtVol(volL * 1000)}</div></div>
    <div class="stat"><div class="label">Moles</div><div class="value">${fmtMol(massG / mw)}</div></div>
    </div>
    ${procedureBlock(null, [
      `Tare a weighing vessel and weigh out ${fmtMass(massG)} of ${escapeHtml(name)}.`,
      `Dissolve in about half the final solvent volume, stirring until fully dissolved; that leaves room for the rinses in the next step.`,
      flaskStep(volL * 1000, massG, name),
      `Make up to ${fmtVol(volL * 1000)} with solvent (to the mark, in a flask), cap, and invert several times to mix.`,
      `Label with contents, concentration (${fmtNum(concM)} mol/L), solvent, date, and your initials.`,
    ], true)}
  `;
}

// Volumetric flasks come in set sizes. "Volume needed" mode can ask for 6.97 mL,
// which no flask holds, so say so and offer the next size up instead.
const FLASK_ML = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000];
function flaskStep(mL, massG, name) {
  const rinse = "rinsing the weighing vessel into it.";
  if (FLASK_ML.some((f) => Math.abs(f - mL) / f < 0.001)) return `Transfer quantitatively to a ${fmtVol(mL)} volumetric flask, ${rinse}`;
  const up = FLASK_ML.find((f) => f > mL);
  if (!up || !(mL > 0)) return `Transfer quantitatively to a graduated vessel, ${rinse}`;
  return `There is no ${fmtVol(mL)} volumetric flask: transfer to a graduated vessel, ${rinse} For volumetric accuracy, make ${fmtVol(up)} instead (${fmtMass(massG * up / mL)} of ${escapeHtml(name)}) and take ${fmtVol(mL)} of it.`;
}

function recalcStockDilute() {
  const out = $("stock-dilute-results");
  const c1 = parseFloat($("stock-dilute-c1").value);
  const c2 = parseFloat($("stock-dilute-c2").value);
  const v2 = parseFloat($("stock-dilute-v2").value);
  const card = out.closest(".card");
  markInvalid(card, []);

  if (!(c1 > 0) || !(c2 >= 0) || !(v2 >= 0)) { markInvalid(card, [["stock-dilute-c1", c1 > 0], ["stock-dilute-c2", c2 >= 0], ["stock-dilute-v2", v2 >= 0]]); out.innerHTML = '<div class="error-msg">Enter valid concentrations and a target volume.</div>'; return; }
  if (c2 > c1) { markInvalid(card, [["stock-dilute-c2", false]]); out.innerHTML = '<div class="error-msg">Target concentration can\'t exceed the stock concentration. You can only dilute down.</div>'; return; }

  const v1 = (c2 * v2) / c1;
  const diluent = v2 - v1;
  out.innerHTML = `
    <div class="stat-grid">
    <div class="stat stat--primary"><div class="label">Stock volume to use</div><div class="value">${fmtUL(v1 * 1000)}</div>${v1 > 0 && v1 * 1000 < 20 ? `<div class="sub">below what a pipette delivers reliably (about 20&nbsp;µL); dilute in two steps, or make ${Math.pow(10, Math.ceil(Math.log10(20 / (v1 * 1000))))}&times; the final volume</div>` : ""}</div>
    <div class="stat"><div class="label">Diluent to add</div><div class="value">${fmtVol(diluent)}</div></div>
    <div class="stat"><div class="label">Final volume</div><div class="value">${fmtVol(v2)}</div></div>
    </div>
    ${procedureBlock(null, [
      `Measure ${fmtUL(v1 * 1000)} of the stock solution accurately (volumetric pipette or syringe, per the precision you need).`,
      `Add diluent up to a final volume of ${fmtVol(v2)}. In a volumetric flask, fill to the mark, then cap and invert to mix.`,
      `Label the new solution with contents, concentration, solvent, date, and your initials.`,
    ], true)}
  `;
}

function recalcStockDispense() {
  const out = $("stock-dispense-results");
  const conc = parseFloat($("stock-dispense-conc").value);
  const card = out.closest(".card");
  markInvalid(card, []);
  const mode = document.querySelector('input[name="stock-dispense-mode"]:checked').value;

  if (!(conc > 0)) { markInvalid(card, [["stock-dispense-conc", false]]); out.innerHTML = '<div class="error-msg">Enter a valid stock concentration.</div>'; return; }

  let molesTarget;
  if (mode === "moles") {
    const mmol = parseFloat($("stock-dispense-moles").value);
    if (!(mmol >= 0)) { markInvalid(card, [["stock-dispense-moles", false]]); out.innerHTML = '<div class="error-msg">Enter a valid target amount.</div>'; return; }
    molesTarget = mmol / 1000;
  } else {
    const massMg = parseFloat($("stock-dispense-mass").value);
    const mw = parseFloat($("stock-dispense-mw").value);
    if (!(massMg >= 0) || !(mw > 0)) { markInvalid(card, [["stock-dispense-mass", massMg >= 0], ["stock-dispense-mw", mw > 0]]); out.innerHTML = '<div class="error-msg">Enter a valid mass and MW.</div>'; return; }
    molesTarget = (massMg / 1000) / mw;
  }

  const volL = molesTarget / conc;
  out.innerHTML = `
    <div class="stat stat--primary"><div class="label">Volume to dispense</div><div class="value">${fmtUL(volL * 1e6)}</div>${volL > 0 && volL * 1e6 < 20 ? `<div class="sub">below what a pipette delivers reliably (about 20&nbsp;µL); dilute the stock ${Math.pow(10, Math.ceil(Math.log10(20 / (volL * 1e6))))}-fold first</div>` : ""}</div>
    <div class="stat"><div class="label">Moles delivered</div><div class="value">${fmtMol(molesTarget)}</div></div>
  `;
}

function recalcAllStock() {
  recalcStockPrepare();
  recalcStockDilute();
  recalcStockDispense();
}

function wireStockSolutionsPanel() {
  const prepRadios = document.querySelectorAll('input[name="stock-prep-mode"]');
  prepRadios.forEach((r) => r.addEventListener("change", () => {
    applyStockPrepMode();
    updateRadioStyles(prepRadios);
    recalcAllStock();
  }));
  updateRadioStyles(prepRadios);
  applyStockPrepMode();

  const dispRadios = document.querySelectorAll('input[name="stock-dispense-mode"]');
  dispRadios.forEach((r) => r.addEventListener("change", () => {
    applyStockDispenseMode();
    updateRadioStyles(dispRadios);
    recalcAllStock();
  }));
  updateRadioStyles(dispRadios);
  applyStockDispenseMode();

  const panelRoot = $("panel-stock");
  panelRoot.addEventListener("input", (e) => {
    if (e.target.matches("input") && !e.target.closest(".preset-bar")) recalcAllStock();
  });

  recalcAllStock();

  wirePresetBar("stock", () => collectPanelState("stock"), (state) => applyPanelState("stock", state, recalcAllStock));
}

/* ---------------------------------------------------------------------
   App init / tabs
--------------------------------------------------------------------- */

function init() {
  const tabsEl = $("tabs");
  const appEl = $("app");

  TYPES.forEach((cfg, i) => {
    const btn = document.createElement("button");
    btn.className = "tab-btn" + (i === 0 ? " active" : "");
    btn.textContent = cfg.label;
    btn.dataset.target = cfg.id;
    btn.addEventListener("click", () => switchTab(cfg.id));
    tabsEl.appendChild(btn);

    const panel = document.createElement("section");
    panel.className = "panel" + (i === 0 ? " active" : "");
    panel.id = `panel-${cfg.id}`;
    panel.innerHTML = panelTemplate(cfg);
    appEl.appendChild(panel);
  });

  TYPES.forEach((cfg) => wirePanel(cfg));

  const puBtn = document.createElement("button");
  puBtn.className = "tab-btn";
  puBtn.textContent = "Polyurethane";
  puBtn.dataset.target = "pu";
  puBtn.addEventListener("click", () => switchTab("pu"));
  tabsEl.appendChild(puBtn);

  const puPanel = document.createElement("section");
  puPanel.className = "panel";
  puPanel.id = "panel-pu";
  puPanel.innerHTML = polyurethaneTemplate();
  appEl.appendChild(puPanel);

  wirePolyurethanePanel();

  const emBtn = document.createElement("button");
  emBtn.className = "tab-btn";
  emBtn.textContent = "Emulsion";
  emBtn.dataset.target = "em";
  emBtn.addEventListener("click", () => switchTab("em"));
  tabsEl.appendChild(emBtn);

  const emPanel = document.createElement("section");
  emPanel.className = "panel";
  emPanel.id = "panel-em";
  emPanel.innerHTML = emulsionTemplate();
  appEl.appendChild(emPanel);

  wireEmulsionPanel();

  const bcpBtn = document.createElement("button");
  bcpBtn.className = "tab-btn";
  bcpBtn.textContent = "Block copolymer";
  bcpBtn.dataset.target = "bcp";
  bcpBtn.addEventListener("click", () => switchTab("bcp"));
  tabsEl.appendChild(bcpBtn);

  const bcpPanel = document.createElement("section");
  bcpPanel.className = "panel";
  bcpPanel.id = "panel-bcp";
  bcpPanel.innerHTML = blockCopolymerTemplate();
  appEl.appendChild(bcpPanel);

  wireBlockCopolymerPanel();

  const stockBtn = document.createElement("button");
  stockBtn.className = "tab-btn";
  stockBtn.textContent = "Stock solutions";
  stockBtn.dataset.target = "stock";
  stockBtn.addEventListener("click", () => switchTab("stock"));
  tabsEl.appendChild(stockBtn);

  const stockPanel = document.createElement("section");
  stockPanel.className = "panel";
  stockPanel.id = "panel-stock";
  stockPanel.innerHTML = stockSolutionsTemplate();
  appEl.appendChild(stockPanel);

  wireStockSolutionsPanel();

  const sgBtn = document.createElement("button");
  sgBtn.className = "tab-btn";
  sgBtn.textContent = "Step-growth";
  sgBtn.dataset.target = "sg";
  sgBtn.addEventListener("click", () => switchTab("sg"));
  tabsEl.appendChild(sgBtn);

  const sgPanel = document.createElement("section");
  sgPanel.className = "panel";
  sgPanel.id = "panel-sg";
  sgPanel.innerHTML = stepGrowthTemplate();
  appEl.appendChild(sgPanel);

  wireStepGrowthPanel();

  // The two utilities share one group so they wrap together: at mid widths the
  // toggle fitted beside the tabs and Share dropped alone onto the next row.
  const tabTools = document.createElement("span");
  tabTools.className = "tab-tools";
  tabsEl.appendChild(tabTools);

  // Molecular-weight unit toggle, rendered at the end of the tab row
  const unitBtn = document.createElement("button");
  unitBtn.className = "tab-btn mw-unit-toggle";
  unitBtn.title = "Toggle how molecular weights are displayed (calculations are unchanged)";
  // Both units on the button, the one in use set apart: "Mₙ in kg/mol" read as
  // either the current state or the action, and the page could not say which.
  const refreshUnitBtn = () => {
    const kg = mwUnitPref() === "kg";
    unitBtn.innerHTML = `Mₙ <span class="mw-opt${kg ? "" : " is-on"}">g/mol</span><span class="mw-opt${kg ? " is-on" : ""}">kg/mol</span>`;
    unitBtn.setAttribute("aria-label", `Molecular weights in ${kg ? "kg/mol" : "g/mol"}; switch to ${kg ? "g/mol" : "kg/mol"}`);
  };
  refreshUnitBtn();
  unitBtn.addEventListener("click", () => {
    try { localStorage.setItem(MW_UNIT_KEY, mwUnitPref() === "kg" ? "g" : "kg"); } catch (e) {}
    refreshUnitBtn();
    applyMwUnitDisplay();
  });
  tabTools.appendChild(unitBtn);

  const mwObserver = new MutationObserver((muts) => {
    muts.forEach((m) => m.addedNodes.forEach(glueUnits));
    describeInvalidFields(appEl);
    // Every re-render, not only renderResults(), must reach the phone bar and the announcer.
    requestAnimationFrame(mwUnitPref() === "kg" ? applyMwUnitDisplay : summaryBar.refresh);
    linkFieldLabels(appEl);
  });
  mwObserver.observe(appEl, { childList: true, subtree: true });
  // The message under Results points at a field that may be a screen away up the
  // form: clicking it scrolls to and focuses the first field marked invalid.
  appEl.addEventListener("click", (e) => {
    const msg = e.target.closest(".error-msg");
    const field = msg && msg.closest(".panel") && msg.closest(".panel").querySelector('[aria-invalid="true"]');
    if (!field) return;
    field.scrollIntoView({ block: "center", behavior: scrollMotion() });
    field.focus({ preventScroll: true });
  });
  glueUnits(appEl);
  applyMwUnitDisplay();
  linkFieldLabels(appEl);

  // Share button: encodes the active tab's inputs into a URL hash so a
  // recipe can be sent as a link. Display-only base64 of the same state
  // object the preset system uses.
  const shareBtn = document.createElement("button");
  shareBtn.className = "tab-btn share-recipe-btn";
  shareBtn.textContent = "Share";
  shareBtn.title = "Copy a link that reopens the calculator with your current inputs";
  shareBtn.addEventListener("click", () => {
    const activeBtn = document.querySelector(".tab-btn.active");
    const tab = activeBtn && activeBtn.dataset.target;
    const reg = tab && STATE_REGISTRY[tab];
    if (!reg) return;
    const payload = JSON.stringify({ t: tab, s: reg.collect() });
    const url = location.origin + location.pathname + "#r=" + btoa(unescape(encodeURIComponent(payload)));
    const flash = (msg, ms) => flashButton(shareBtn, msg, ms);
    // No clipboard (older browser, permission refused): the button used to do
    // nothing at all. Put the link in the address bar to copy from there.
    const fallback = () => { history.replaceState(null, "", url); flash("Link in address bar", 2600); };
    if (!navigator.clipboard) { fallback(); return; }
    navigator.clipboard.writeText(url).then(() => flash("Link copied ✓", 1400), fallback);
  });
  tabTools.appendChild(shareBtn);
  placeTabTools();
  // Each tab button names the panel it shows, so assistive tech can relate the two.
  tabsEl.querySelectorAll(".tab-btn[data-target]").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.classList.contains("active")));
    if ($(`panel-${b.dataset.target}`)) b.setAttribute("aria-controls", `panel-${b.dataset.target}`);
  });

  // A reload, or Back from a linked page, keeps what was typed: each tab's inputs
  // are kept for this browser session only, so a new visit still starts from the
  // defaults. Restored before a shared recipe, which then wins for its own tab.
  const DRAFT_KEY = "polytechniques_calc_drafts";
  let drafts = {};
  try { drafts = JSON.parse(sessionStorage.getItem(DRAFT_KEY)) || {}; } catch (e) { drafts = {}; }
  Object.keys(drafts).forEach((t) => {
    if (STATE_REGISTRY[t]) { try { STATE_REGISTRY[t].apply(drafts[t]); } catch (e) { /* stale draft - skip */ } }
  });
  const draftTimers = {};   // one per tab, so editing a second tab cannot cancel the first's save
  const saveDraft = (e) => {
    const panel = e.target.closest && e.target.closest(".panel");
    const t = panel && panel.id.replace("panel-", "");
    if (!t || !STATE_REGISTRY[t]) return;
    clearTimeout(draftTimers[t]);
    draftTimers[t] = setTimeout(() => {
      try { drafts[t] = STATE_REGISTRY[t].collect(); sessionStorage.setItem(DRAFT_KEY, JSON.stringify(drafts)); } catch (err) { /* storage blocked */ }
    }, 400);
  };
  document.getElementById("app").addEventListener("input", saveDraft);
  document.getElementById("app").addEventListener("change", saveDraft);

  // Restore a shared recipe from the URL hash; wins over the last-used tab
  let restoredFromHash = false;
  if (location.hash.indexOf("#r=") === 0) {
    try {
      const payload = JSON.parse(decodeURIComponent(escape(atob(location.hash.slice(3)))));
      if (payload && payload.t && STATE_REGISTRY[payload.t]) {
        switchTab(payload.t);
        STATE_REGISTRY[payload.t].apply(payload.s || {});
        restoredFromHash = true;
      }
    } catch (e) { /* malformed hash - ignore */ }
  }

  // A bare #tabid hash (e.g. calculator.html#pu) deep-links to that tab
  if (!restoredFromHash) {
    const hashTab = location.hash.replace("#", "");
    if (hashTab && document.getElementById(`panel-${hashTab}`)) {
      switchTab(hashTab);
      restoredFromHash = true;
    }
  }

  // Otherwise reopen on the technique the user was last working in
  if (!restoredFromHash) {
    let lastTab = null;
    try { lastTab = localStorage.getItem(LAST_TAB_KEY); } catch (e) {}
    if (lastTab && document.getElementById(`panel-${lastTab}`)) switchTab(lastTab);
  }
  // The sidebar links here as calculator.html#sg; on this page that is only a
  // hash change, which the load-time check above never sees.
  window.addEventListener("hashchange", () => {
    const id = location.hash.slice(1);
    if (document.getElementById(`panel-${id}`)) switchTab(id);
  });
  syncWideLayout();
}

const LAST_TAB_KEY = "polytechniques_last_calc_tab";

// ---------------------------------------------------------------------------
// Step-growth panel
//
// Moved here from step-growth.html, which is now a redirect stub, on the same
// reasoning as the polyurethane calculator before it: this is a recipe-design
// calculation and belongs beside the other recipe-design calculations rather
// than on a page of its own.
//
// Two calculations sharing one mental model - functionality, conversion and
// stoichiometry. Xn says how long the chains get; the gel point says when they
// stop being chains at all.
// ---------------------------------------------------------------------------

function stepGrowthTemplate() {
  return `
    <div class="panel-head">
      <div>
        <h2>Step-growth &amp; gel point</h2>
        <p>Degree of polymerization from conversion and stoichiometric imbalance, and the conversion at which a multifunctional mixture gels.</p>
      </div>
      <button type="button" class="copy-btn print-btn" onclick="window.print()">Print</button>
    </div>

    ${presetBarHTML("sg")}

    <div class="card">
      <h3>The tyranny of the last percent</h3>
      <p class="guide-note">
        Step-growth is unforgiving in a way chain-growth is not. Any two species can react with each other, so chain length is set entirely by how far the reaction has gone: at 90% conversion the average chain is ten units long, at 99% a hundred, at 99.9% a thousand. Nothing is a polymer until the very end, which is why a polyester or polyamide has to be driven to conversions that would be considered excellent in any other chemistry and are merely adequate here.
      </p>
      <div class="guide-formula">
        <span class="eq">X<sub>n</sub> = (1 + r) &divide; (1 + r &minus; 2rp)</span> <span class="eq">r = N<sub>A</sub> &divide; N<sub>B</sub> &le; 1</span>
      </div>
      <p class="guide-note">
        Stoichiometry is the second trap. An excess of one monomer eventually caps every chain end with the group in surplus, and nothing grows further however long the reaction runs. A monofunctional impurity or a deliberate endcapper counts <strong>twice</strong> in that ratio, because it consumes a group and terminates a chain rather than extending it: r = N<sub>A</sub> &divide; (N<sub>B</sub> + 2N<sub>B'</sub>). That is why a 1% monofunctional contaminant is far more damaging than a 1% weighing error.
      </p>
    </div>

    <div class="card">
      <h3>Degree of polymerization</h3>
      <div class="calc-grid">
        <label>Conversion p (0&ndash;1)
          <input type="number" id="sg-p" step="any" min="0" max="1" value="0.99">
        </label>
        <label>Equivalents of group A
          <input type="number" id="sg-na" step="any" min="0" value="1">
        </label>
        <label>Equivalents of group B
          <input type="number" id="sg-nb" step="any" min="0" value="1">
        </label>
        <label>Monofunctional endcapper (mol)
          <input type="number" id="sg-mono" step="any" min="0" value="0">
        </label>
        <label>Mass per structural unit (g/mol)
          <input type="number" id="sg-m0" step="any" min="0" placeholder="optional">
        </label>
      </div>
      <p class="guide-note" style="margin-top:8px;">
        The endcapper is taken to carry the group in excess, or group B if the two are balanced. Leave the unit mass blank for X<sub>n</sub> alone.
        For a diacid with a diol or diamine (water lost), the unit mass is the mean of the two residues, (M<sub>AA</sub>&nbsp;+&nbsp;M<sub>BB</sub>&nbsp;&minus;&nbsp;2&nbsp;&times;&nbsp;18.02)&nbsp;&divide;&nbsp;2: 113.16 for nylon-6,6, 96.08 for PET.
      </p>
      <div class="stat-grid" id="sg-stats" style="margin-top:16px;"></div>
      <svg id="sg-curve" class="sg-curve" viewBox="0 0 720 320" preserveAspectRatio="xMidYMid meet"
           role="img" aria-label="Degree of polymerization against conversion on a logarithmic scale"></svg>

      <div class="table-scroll" id="sg-table-wrap" style="margin-top:12px;">
        <table class="recipe" id="sg-table">
          <thead><tr><th>Conversion p</th><th>Xₙ</th><th>Mₙ (g/mol)</th></tr></thead>
          <tbody></tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h3>Working backwards from a target</h3>
      <p class="guide-note">
        The question above is asked the wrong way round for planning a batch. What you actually know is the molar mass you need; what you want to be told is how far you must drive the reaction, and how accurately you must weigh. Both invert in closed form.
      </p>
      <div class="calc-grid">
        <label>Target
          <select id="sg-t-mode">
            <option value="xn">Degree of polymerization Xₙ</option>
            <option value="mn">Number-average molar mass Mₙ</option>
          </select>
        </label>
        <label>Target value
          <input type="number" id="sg-t-val" step="any" min="0" value="100">
        </label>
      </div>
      <p class="guide-note" style="margin-top:8px;">
        Uses the stoichiometry and unit mass entered above. Targeting M<sub>n</sub> needs a mass per structural unit.
      </p>
      <div class="stat-grid" id="sg-target-stats" style="margin-top:16px;"></div>
      <div id="sg-target-detail" class="guide-note" style="margin-top:10px;"></div>
    </div>

    <div class="card">
      <h3>Gel point</h3>
      <p class="guide-note">
        Add a monomer with three or more reactive groups, or a polyol whose average functionality is above two (HTPB at about 2.4), and the chains stop being chains. Branches join branches, and at a well-defined conversion one molecule spans the whole vessel: the mixture stops flowing and cannot be recovered.
      </p>
      <p class="guide-note">
        Two models, and the disagreement is the lesson. <strong>Carothers</strong> asks when the number-average chain length becomes infinite, which is necessarily <em>after</em> the first infinite molecule appears, so it predicts gelation <strong>late</strong>. <strong>Flory&ndash;Stockmayer</strong> asks when the first infinite network appears but assumes every reaction is intermolecular; real systems waste conversion on intramolecular loops that build no network, and some groups react more slowly than others, so it predicts gelation <strong>early</strong>. The true gel point sits between them, a little under halfway up from Flory&ndash;Stockmayer: Flory&rsquo;s own measurements land 44&ndash;57% of the way (Odian, <i>Principles of Polymerization</i>, Table 2-9).
      </p>
      <div class="guide-formula">
        <span class="eq">Carothers: p<sub>gel</sub> = 2 &divide; f<sub>avg</sub></span> <span class="eq">Flory&ndash;Stockmayer: p<sub>gel</sub> = 1 &divide; &radic;[r (f<sub>w,A</sub> &minus; 1)(f<sub>w,B</sub> &minus; 1)]</span>
      </div>
      <div class="dyn-row-labels" aria-hidden="true">
        <span>Component</span>
        <span>Moles</span>
        <span>Functionality f</span>
        <span>Group</span>
        <span class="dyn-label-spacer"></span>
      </div>
      <div id="sg-gel-rows" class="dyn-rows"></div>
      <div class="actions" style="justify-content:flex-start; margin-top:6px; gap:8px;">
        <button type="button" class="copy-btn" id="sg-gel-add">+ Add component</button>
        <button type="button" class="copy-btn" id="sg-gel-demo">Load A&#8323; + B&#8322; example</button>
      </div>
      <div class="stat-grid" id="sg-gel-stats" style="margin-top:16px;"></div>
      <div id="sg-gel-detail" class="guide-note" style="margin-top:10px;"></div>
    </div>

    <div class="card">
      <h3>What these leave out</h3>
      <p class="guide-note">
        Both models assume every group of a kind is equally reactive and stays that way &mdash; Flory's equal-reactivity principle, which holds better than it has any right to for small monomers in a well-stirred melt. It fails when the second group on a monomer is deactivated by the first reacting, when viscosity climbs far enough that diffusion rather than chemistry sets the rate (which always happens near the gel point), and when chains are long enough that an end group struggles to find a partner.
      </p>
      <p class="guide-note">
        Neither knows anything about side reactions. A polyester that transesterifies, or a urethane forming allophanate above 120&nbsp;&deg;C, is building network by a route the functionality count never saw. For mixed functionalities, off-stoichiometry and the sol fraction past gelation, <a href="network-formation.html">Network Formation</a> runs the full recursive calculation. Past the gel point, <a href="crosslink-density.html">Crosslink Density</a> measures what the network became.
      </p>
      <p class="guide-note">
        <strong>On the dispersity.</strong> &#272; = 1 + p is exact for the most probable distribution at balanced stoichiometry, so a step-growth polymer taken to high conversion is always close to 2 &mdash; that is a property of the mechanism, not of your technique. With the groups deliberately unbalanced there is no equally tidy closed form, and the obvious-looking extension of this one is wrong: simulating the polymerization directly shows &#272; stays near 2 rather than narrowing as that extension predicts. The figure quoted here held to within about 1.5% of the simulation down to r = 0.8, which is well inside the uncertainty of any GPC that would measure it.
      </p>
    </div>
  `;
}

function wireStepGrowthPanel() {
  const $ = (id) => document.getElementById(id);
  const num = (id) => { const v = parseFloat($(id).value); return isFinite(v) ? v : NaN; };

  // A monofunctional species counts twice: it consumes a group AND stops a
  // chain, which is why trace monofunctional impurity is so much worse than
  // the same percentage of stoichiometric error.
  function ratio(nA, nB, mono) {
    const lo = Math.min(nA, nB), hi = Math.max(nA, nB);
    return lo / (hi + 2 * mono);
  }
  function carothersXn(r, p) {
    const d = 1 + r - 2 * r * p;
    return d <= 0 ? Infinity : (1 + r) / d;
  }

  function recalcDP() {
    const p = num("sg-p"), nA = num("sg-na"), nB = num("sg-nb"),
          mono = num("sg-mono") || 0, m0 = num("sg-m0") || 0;
    const stats = $("sg-stats"), wrap = $("sg-table-wrap"),
          body = document.querySelector("#sg-table tbody");
    if (!stats) return;

    const bad = [["sg-p", isFinite(p) && p >= 0 && p <= 1], ["sg-na", nA > 0], ["sg-nb", nB > 0]];
    markInvalid(stats.closest(".card"), bad);
    if (bad.some(([, ok]) => !ok)) {
      stats.innerHTML = '<div class="error-msg">Enter a conversion between 0 and 1 and a positive number of equivalents for both groups.</div>';
      wrap.style.display = "none";
      return;
    }

    const r = ratio(nA, nB, mono);
    const xn = carothersXn(r, p);
    const xnMax = carothersXn(r, 1);
    const mn = m0 > 0 ? xn * m0 : null;
    const imbalance = Math.abs(nA - nB) / Math.max(nA, nB) * 100;
    const note = mono > 0
      ? "monofunctional counted twice, as it caps a chain"
      : (imbalance < 1e-9 ? "groups balanced" : imbalance.toFixed(2) + "% excess of one group");

    stats.innerHTML =
      '<div class="stat stat--primary" data-bar="Xₙ"><div class="label">X<sub>n</sub> at p = ' + p + '</div><div class="value">' +
        (isFinite(xn) ? xn.toFixed(1) : "&infin;") + '</div><div class="sub">' +
        (mn ? "M<sub>n</sub> &asymp; <span data-mn=\"" + mn + "\" data-mn-unit>" + fmtNum(Math.round(mn)) + " g/mol</span>" :"enter a unit mass for M<sub>n</sub>") + '</div></div>' +
      '<div class="stat"><div class="label">Stoichiometric ratio r</div><div class="value">' + r.toFixed(4) +
        '</div><div class="sub">' + note + '</div></div>' +
      '<div class="stat"><div class="label">Ceiling at p = 1</div><div class="value">' +
        (isFinite(xnMax) ? xnMax.toFixed(1) : "&infin;") + '</div><div class="sub">' +
        (isFinite(xnMax) ? "the best this stoichiometry can reach" : "unbounded: groups exactly balanced") + '</div></div>' +
      // The most-probable (Flory) distribution: Xw/Xn = 1 + p exactly, at
      // balanced stoichiometry (Odian eq 2-97). A Monte Carlo of the actual
      // polymerisation held this to within 1.5% down to r = 0.8, so it is
      // quoted with imbalance too rather than withheld - but see the note
      // below, since a closed form for the imbalanced case is NOT 1 + p and
      // an obvious-looking derivation of one is wrong.
      '<div class="stat"><div class="label">Dispersity &#272;</div><div class="value">' +
        (1 + p).toFixed(3) + '</div><div class="sub">' +
        (mn ? "M<sub>w</sub> &asymp; <span data-mn=\"" + mn * (1 + p) + "\" data-mn-unit>" + fmtNum(Math.round(mn * (1 + p))) + " g/mol</span>" : "most probable distribution") +
        '</div></div>';

    // The ladder is the point: the last fraction of a percent does the work.
    const ladder = [0.90, 0.95, 0.98, 0.99, 0.995, 0.999, 0.9999];
    wrap.style.display = "";
    // No unit mass, no Mₙ: drop the column rather than show seven dashes.
    $("sg-table").classList.toggle("sg-no-mn", !(m0 > 0));
    body.innerHTML = ladder.map((pp) => {
      const x = carothersXn(r, pp);
      const cls = Math.abs(pp - p) < 1e-9 ? ' class="sg-current"' : "";
      return "<tr" + cls + "><td class=\"num\">" + pp + "</td><td class=\"num\">" +
        (isFinite(x) ? x.toFixed(1) : "&infin;") + "</td>" +
        (m0 > 0 && isFinite(x) ? "<td class=\"num\" data-mn=\"" + x * m0 + "\">" + fmtNum(Math.round(x * m0)) : "<td class=\"num\">&mdash;") + "</td></tr>";
    }).join("");
  }

  // Stockmayer's general gel condition: r p^2 (fwA - 1)(fwB - 1) = 1, with p
  // the limiting group's conversion and fw each group's weight-average
  // functionality, sum(n f^2) / sum(n f). A branch unit on EITHER side counts,
  // so glycerol in excess OH against a diacid still gels.
  function gelPoint(comps) {
    const eq = (t) => comps.filter((c) => c.type === t).reduce((s, c) => s + c.mol * c.f, 0);
    const fw = (t) => comps.filter((c) => c.type === t).reduce((s, c) => s + c.mol * c.f * c.f, 0) / eq(t);
    const eqA = eq("A"), eqB = eq("B");
    const fwA = fw("A"), fwB = fw("B");
    const r = Math.min(eqA, eqB) / Math.max(eqA, eqB);
    const prod = (fwA - 1) * (fwB - 1);
    // f > 2, not f >= 3: a commercial polyol's average functionality (HTPB at
    // 2.4) branches too, and Stockmayer's weight averages take it as it is.
    const branched = comps.some((c) => c.f > 2);
    const p = branched && prod > 0 ? 1 / Math.sqrt(r * prod) : Infinity;
    return { eqA, eqB, fwA, fwB, r, branched, limitType: eqA <= eqB ? "A" : "B", pFS: p <= 1 ? p : null };
  }

  function makeGelRow(name, mol, f, group) {
    const row = document.createElement("div");
    row.className = "dyn-row sg-gel-row";
    row.innerHTML =
      '<input type="text" class="sg-g-name" placeholder="Component" aria-label="Component name" value="' + (name || "") + '">' +
      '<input type="number" class="sg-g-mol" placeholder="Moles" aria-label="Moles" step="any" min="0" value="' + (mol != null ? mol : "") + '">' +
      '<input type="number" class="sg-g-f" placeholder="f" aria-label="Functionality, reactive groups per molecule" step="any" min="1" value="' + (f != null ? f : "") + '">' +
      '<select class="sg-g-type" aria-label="Functional group type"><option value="A">A</option><option value="B">B</option></select>' +
      '<button type="button" class="dyn-row-remove" aria-label="Remove component">&times;</button>';
    row.querySelector(".sg-g-type").value = group || "A";
    // Name the button after its row ("Remove Triol (A₃)"): several identical "Remove component" buttons read the same.
    const rm = row.querySelector(".dyn-row-remove"), nameIn = row.querySelector(".sg-g-name");
    const nameRm = () => {
      const n = nameIn.value.trim();
      rm.setAttribute("aria-label", "Remove " + (n || "component"));
      // The row inputs share one visual header; say whose value each one is.
      row.querySelector(".sg-g-mol").setAttribute("aria-label", n ? "Moles of " + n : "Moles");
      row.querySelector(".sg-g-f").setAttribute("aria-label", "Functionality, reactive groups per molecule" + (n ? ", of " + n : ""));
      row.querySelector(".sg-g-type").setAttribute("aria-label", "Functional group type" + (n ? " of " + n : ""));
    };
    nameRm();
    nameIn.addEventListener("input", nameRm);
    rm.addEventListener("click", () => { row.remove(); recalcGel(); $("sg-gel-add").focus(); });
    row.addEventListener("input", recalcGel);
    row.addEventListener("change", recalcGel);
    return row;
  }
  function addGelRow(name, mol, f, group) {
    $("sg-gel-rows").appendChild(makeGelRow(name, mol, f, group));
  }

  function recalcGel() {
    const stats = $("sg-gel-stats"), detail = $("sg-gel-detail");
    if (!stats) return;
    const comps = [];
    // A row with a bad value is left out of the sum, so the value is marked
    // rather than dropped silently; a still-empty field is not an error.
    const checks = [];
    document.querySelectorAll(".sg-gel-row").forEach((row) => {
      const molEl = row.querySelector(".sg-g-mol"), fEl = row.querySelector(".sg-g-f");
      const mol = parseFloat(molEl.value);
      const f = parseFloat(fEl.value);
      checks.push([molEl, molEl.value === "" || mol > 0], [fEl, fEl.value === "" || f >= 1]);
      if (!isFinite(mol) || !isFinite(f) || mol <= 0 || f < 1) return;
      comps.push({
        name: row.querySelector(".sg-g-name").value || "component",
        mol: mol, f: f,
        type: row.querySelector(".sg-g-type").value
      });
    });

    const noPair = comps.length >= 2 && (!comps.some((c) => c.type === "A") || !comps.some((c) => c.type === "B"));
    if (noPair) document.querySelectorAll(".sg-gel-row .sg-g-type").forEach((t) => checks.push([t, false]));
    markInvalid(stats.closest(".card"), checks);
    if (comps.length < 2) {
      stats.innerHTML = '<div class="error-msg">Add at least two components with moles and a functionality.</div>';
      detail.innerHTML = ""; return;
    }
    if (!comps.some((c) => c.type === "A") || !comps.some((c) => c.type === "B")) {
      stats.innerHTML = '<div class="error-msg">A gelling system needs both an A group and a B group. Mark which monomer carries which.</div>';
      detail.innerHTML = ""; return;
    }

    const g = gelPoint(comps);
    const { eqA, eqB, r, limitType, pFS } = g;
    const nMol = comps.reduce((s, c) => s + c.mol, 0), eqTotal = eqA + eqB;

    // Both models run on the LIMITING group: an excess that can never find a
    // partner would otherwise flatter the average functionality.
    const limiting = Math.min(eqA, eqB);
    const fAvgAll = eqTotal / nMol;
    const fAvg = 2 * limiting / nMol;
    const pC = fAvg > 0 ? 2 / fAvg : Infinity;

    const fsNote = !g.branched
      ? "no component carries more than two groups, so no gel forms &mdash; this is a linear system"
      : (pFS == null ? "the Flory&ndash;Stockmayer conversion exceeds 1, so this mixture cannot gel at any conversion" : "");

    stats.innerHTML =
      '<div class="stat"><div class="label">Flory&ndash;Stockmayer p<sub>gel</sub></div><div class="value">' +
        (pFS != null ? pFS.toFixed(4) : "&mdash;") + '</div><div class="sub">first infinite network; gels early</div></div>' +
      '<div class="stat"><div class="label">Carothers p<sub>gel</sub></div><div class="value">' +
        (!g.branched ? "&mdash;" : isFinite(pC) && pC <= 1 ? pC.toFixed(4) : (pC > 1 ? "&gt; 1" : "&mdash;")) +
        '</div><div class="sub">infinite X<sub>n</sub>; gels late</div></div>' +
      '<div class="stat"><div class="label">Average functionality</div><div class="value">' + fAvg.toFixed(3) +
        '</div><div class="sub">on the limiting group (' + limitType + ')</div></div>';

    const lines = [];
    lines.push("<strong>Groups:</strong> " + eqA.toFixed(3) + " equivalents of A against " + eqB.toFixed(3) +
      " of B, so " + limitType + " is limiting and r = " + r.toFixed(4) + ".");
    if (fAvgAll !== fAvg) {
      lines.push("<strong>Note:</strong> counting every group regardless of partner would give f<sub>avg</sub> = " +
        fAvgAll.toFixed(3) + "; the value above discounts the " + Math.abs(eqA - eqB).toFixed(3) +
        " equivalents in excess, which can never react.");
    }
    if (g.branched) {
      lines.push("<strong>Branching:</strong> weight-average functionality f<sub>w</sub> = " + g.fwA.toFixed(3) + " for A and " +
        g.fwB.toFixed(3) + " for B (&Sigma;nf&sup2; &divide; &Sigma;nf), the average that sets how fast branches meet. p<sub>gel</sub> is the conversion of the limiting group, " + limitType + ".");
      if (pFS != null && isFinite(pC) && pC <= 1) {
        lines.push("<strong>Expect the real gel point between " + pFS.toFixed(3) + " and " + pC.toFixed(3) +
          "</strong>, typically a little under halfway up from the lower figure. Intramolecular loops consume conversion without building network, and unequal group reactivity delays it further, which pushes the measured value up from Flory&ndash;Stockmayer.");
      }
    }
    if (fsNote) lines.push("<strong>No gel:</strong> " + fsNote + ".");
    detail.innerHTML = lines.join("<br>");
  }

  // ---- the hockey stick, drawn ----
  //
  // Xn against p with a LOG y axis, which is the only way the shape reads:
  // on a linear axis the whole curve is flat until it disappears vertically
  // off the top, and the interesting part - that each further decade of Xn
  // costs another factor of ten in unreacted groups - is invisible.
  //
  // SVG rather than canvas, following the chain-dimensions figure: it stays
  // crisp at any size and picks up the theme through CSS variables, so it
  // needs no redraw when the theme is switched.
  const SGV = { w: 720, h: 320, l: 62, r: 18, t: 16, b: 42, decades: 4 };

  function sgX(p) { return SGV.l + p * (SGV.w - SGV.l - SGV.r); }
  function sgY(xn) {
    const lo = 0, hi = SGV.decades;                       // log10(1) .. log10(10^4)
    const v = Math.min(Math.max(Math.log10(Math.max(xn, 1)), lo), hi);
    return SGV.h - SGV.b - (v - lo) / (hi - lo) * (SGV.h - SGV.t - SGV.b);
  }

  function drawCurve() {
    const svg = $("sg-curve");
    if (!svg) return;
    const p = num("sg-p"), nA = num("sg-na"), nB = num("sg-nb"), mono = num("sg-mono") || 0;
    if (!isFinite(nA) || !isFinite(nB) || nA <= 0 || nB <= 0) { svg.innerHTML = ""; return; }
    const r = ratio(nA, nB, mono);
    const ceiling = carothersXn(r, 1);

    const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const parts = [];
    const plotW = SGV.w - SGV.l - SGV.r, plotH = SGV.h - SGV.t - SGV.b;

    parts.push('<rect x="' + SGV.l + '" y="' + SGV.t + '" width="' + plotW + '" height="' + plotH +
      '" fill="none" stroke="var(--border)" stroke-width="1"/>');

    // y gridlines, one per decade
    for (let d = 0; d <= SGV.decades; d++) {
      const y = sgY(Math.pow(10, d));
      parts.push('<line x1="' + SGV.l + '" y1="' + y + '" x2="' + (SGV.w - SGV.r) + '" y2="' + y +
        '" stroke="var(--border)" stroke-width="1" opacity="0.7"/>');
      // plain values rather than exponent notation: at four decades the
      // numbers are short enough to read directly, and 10000 says more to
      // someone sizing a polyester than 10^4 does
      parts.push('<text x="' + (SGV.l - 8) + '" y="' + (y + 4) +
        '" text-anchor="end" font-size="12" fill="var(--text-dim)">' +
        String(Math.pow(10, d)) + "</text>");
    }
    // x ticks
    [0, 0.2, 0.4, 0.6, 0.8, 1].forEach((tp) => {
      const x = sgX(tp);
      parts.push('<line x1="' + x + '" y1="' + (SGV.h - SGV.b) + '" x2="' + x + '" y2="' + (SGV.h - SGV.b + 5) +
        '" stroke="var(--text-dim)" stroke-width="1"/>');
      parts.push('<text x="' + x + '" y="' + (SGV.h - SGV.b + 19) +
        '" text-anchor="middle" font-size="12" fill="var(--text-dim)">' + tp.toFixed(1) + "</text>");
    });
    parts.push('<text x="' + (SGV.l + plotW / 2) + '" y="' + (SGV.h - 6) +
      '" text-anchor="middle" font-size="12" fill="var(--text-dim)">Conversion p</text>');
    parts.push('<text x="14" y="' + (SGV.t + plotH / 2) + '" text-anchor="middle" font-size="12" ' +
      'fill="var(--text-dim)" transform="rotate(-90 14 ' + (SGV.t + plotH / 2) + ')">Degree of polymerization</text>');

    // the balanced case as a faint reference whenever the charge is not balanced
    const path = (rr) => {
      const pts = [];
      for (let i = 0; i <= 600; i++) {
        const pp = i / 600;
        const x = carothersXn(rr, pp);
        if (!isFinite(x) || x > Math.pow(10, SGV.decades)) {
          // runs off the top: stop cleanly at the ceiling of the axis
          pts.push([sgX(pp), sgY(Math.pow(10, SGV.decades))]);
          break;
        }
        pts.push([sgX(pp), sgY(x)]);
      }
      return pts.map((q, i) => (i ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1)).join(" ");
    };

    if (Math.abs(r - 1) > 1e-9) {
      parts.push('<path d="' + path(1) + '" fill="none" stroke="var(--text-dim)" stroke-width="1.5" ' +
        'stroke-dasharray="4 4" opacity="0.55"/>');
      // the ceiling this stoichiometry imposes, as a hard horizontal limit
      if (isFinite(ceiling) && ceiling <= Math.pow(10, SGV.decades)) {
        const yc = sgY(ceiling);
        parts.push('<line x1="' + SGV.l + '" y1="' + yc + '" x2="' + (SGV.w - SGV.r) + '" y2="' + yc +
          '" stroke="var(--danger)" stroke-width="1.5" stroke-dasharray="6 4" opacity="0.9"/>');
        // Label at the LEFT end of the ceiling line. On the right it collided
        // with the operating-point label, which for any interesting
        // stoichiometry sits high and far right - exactly where this line is.
        parts.push('<text x="' + (SGV.l + 6) + '" y="' + (yc - 6) +
          '" text-anchor="start" font-size="12" fill="var(--danger)">ceiling ' + ceiling.toFixed(0) + '</text>');
      }
    }

    parts.push('<path d="' + path(r) + '" fill="none" stroke="var(--primary)" stroke-width="2.5"/>');

    // where you actually are
    if (isFinite(p) && p >= 0 && p <= 1) {
      const xn = carothersXn(r, p);
      if (isFinite(xn) && xn >= 1) {
        const cx = sgX(p), cy = sgY(xn);
        parts.push('<line x1="' + cx + '" y1="' + (SGV.h - SGV.b) + '" x2="' + cx + '" y2="' + cy +
          '" stroke="var(--primary)" stroke-width="1" stroke-dasharray="3 3" opacity="0.6"/>');
        parts.push('<circle cx="' + cx + '" cy="' + cy + '" r="5" fill="var(--primary)"/>');
        const anchor = p > 0.72 ? "end" : "start";
        const dx = p > 0.72 ? -10 : 10;
        parts.push('<text x="' + (cx + dx) + '" y="' + (cy - 10) + '" text-anchor="' + anchor +
          '" font-size="13" font-weight="600" fill="var(--primary)">p ' + esc(p) + ' &#8594; X&#8345; ' +
          (xn > 9999 ? "&#8805;10&#8308;" : xn.toFixed(0)) + '</text>');
      }
    }

    svg.innerHTML = parts.join("");
  }

  // ---- working backwards from a target ----
  // Xn = (1+r)/(1+r-2rp) inverts to p = (1+r)(1 - 1/Xn) / 2r, and at p = 1 the
  // ceiling Xn = (1+r)/(1-r) inverts to r = (Xn-1)/(Xn+1). The second is the
  // one worth having: it says how accurately the two monomers must be weighed
  // before conversion is even discussed.
  function pForTarget(r, xn) { return (1 + r) * (1 - 1 / xn) / (2 * r); }
  function rForTarget(xn) { return (xn - 1) / (xn + 1); }

  function recalcTarget() {
    const stats = $("sg-target-stats"), detail = $("sg-target-detail");
    if (!stats) return;
    const mode = $("sg-t-mode").value;
    const val = num("sg-t-val");
    const nA = num("sg-na"), nB = num("sg-nb"), mono = num("sg-mono") || 0, m0 = num("sg-m0") || 0;

    if (!isFinite(val) || val <= 0 || !isFinite(nA) || !isFinite(nB) || nA <= 0 || nB <= 0) {
      stats.innerHTML = '<div class="error-msg">Enter a positive target and a valid stoichiometry above.</div>';
      detail.innerHTML = ""; return;
    }
    if (mode === "mn" && m0 <= 0) {
      stats.innerHTML = '<div class="error-msg">Enter the mass per structural unit in the Degree of polymerization card to target M<sub>n</sub>.</div>';
      detail.innerHTML = ""; return;
    }
    const xnTarget = mode === "mn" ? val / m0 : val;
    if (xnTarget <= 1) {
      stats.innerHTML = '<div class="error-msg">That target is below one structural unit.</div>';
      detail.innerHTML = ""; return;
    }

    const r = ratio(nA, nB, mono);
    const pNeed = pForTarget(r, xnTarget);
    const rNeed = rForTarget(xnTarget);
    const ceiling = carothersXn(r, 1);
    const reachable = pNeed <= 1;

    stats.innerHTML =
      '<div class="stat"><div class="label">Conversion needed</div><div class="value">' +
        (reachable ? pNeed.toFixed(5) : "unreachable") + '</div><div class="sub">' +
        (reachable ? "at the stoichiometry entered above" : "this stoichiometry caps X<sub>n</sub> at " +
          (isFinite(ceiling) ? ceiling.toFixed(1) : "&infin;")) + '</div></div>' +
      '<div class="stat"><div class="label">Stoichiometry needed</div><div class="value">r &ge; ' +
        rNeed.toFixed(5) + '</div><div class="sub">within ' + ((1 - rNeed) * 100).toFixed(2) +
        '% of exact, even at complete conversion</div></div>' +
      '<div class="stat"><div class="label">Target X<sub>n</sub></div><div class="value">' +
        xnTarget.toFixed(1) + '</div><div class="sub">' +
        (mode === "mn" ? "from M<sub>n</sub> <span data-mn=\"" + val + "\" data-mn-unit>" + fmtNum(Math.round(val)) + " g/mol</span>"
                       : (m0 > 0 ? "M<sub>n</sub> <span data-mn=\"" + xnTarget * m0 + "\" data-mn-unit>" + fmtNum(Math.round(xnTarget * m0)) + " g/mol</span>" : "as entered")) +
        '</div></div>';

    const lines = [];
    lines.push("<strong>Weighing first, conversion second.</strong> Reaching X<sub>n</sub> = " + xnTarget.toFixed(0) +
      " demands the two functional groups be matched to within " + ((1 - rNeed) * 100).toFixed(2) +
      "% <em>however far the reaction is driven</em>. Miss that and no amount of time, vacuum or catalyst recovers it.");
    if (reachable) {
      lines.push("At the r = " + r.toFixed(4) + " entered above, the conversion required is <strong>" +
        pNeed.toFixed(5) + "</strong>, leaving " + ((1 - pNeed) * 100).toPrecision(3) + "% of groups unreacted.");
      // Melt polycondensations rarely get much past 99.5%: the last fraction is
      // an equilibrium fight against the by-product, not a matter of time.
      if (pNeed > 0.995) lines.push("<strong>Hard to reach:</strong> beyond about 99.5% conversion an equilibrium polycondensation is limited by removing the small-molecule by-product (high vacuum, thin melt films, long times), and a target this high is often met instead by chain extension or solid-state post-condensation.");
    } else {
      lines.push("<strong>Not reachable as charged.</strong> r = " + r.toFixed(4) + " caps X<sub>n</sub> at " +
        (isFinite(ceiling) ? ceiling.toFixed(1) : "&infin;") + ", below the target. Correct the stoichiometry before worrying about conversion.");
    }
    detail.innerHTML = lines.join("<br>");
  }

  ["sg-p", "sg-na", "sg-nb", "sg-mono", "sg-m0"].forEach((id) => {
    const el = $(id);
    if (el) el.addEventListener("input", () => { recalcDP(); recalcTarget(); drawCurve(); });
  });
  ["sg-t-val"].forEach((id) => { const el = $(id); if (el) el.addEventListener("input", recalcTarget); });
  $("sg-t-mode").addEventListener("change", () => {
    // Carry the target across units, so switching to Mₙ does not leave "100 g/mol".
    const v = num("sg-t-val"), m0 = num("sg-m0");
    if (v > 0 && m0 > 0) $("sg-t-val").value = +($("sg-t-mode").value === "mn" ? v * m0 : v / m0).toPrecision(4);
    recalcTarget();
  });
  $("sg-gel-add").addEventListener("click", () => addGelRow("", null, null, "A"));
  $("sg-gel-demo").addEventListener("click", () => {
    $("sg-gel-rows").innerHTML = "";
    addGelRow("Triol (A₃)", 1, 3, "A");
    addGelRow("Diacid (B₂)", 1.5, 2, "B");
    recalcGel();
  });

  addGelRow("Triol (A₃)", 1, 3, "A");
  addGelRow("Diacid (B₂)", 1.5, 2, "B");
  recalcDP();
  recalcTarget();
  drawCurve();
  recalcGel();

  // Registers this tab with STATE_REGISTRY, which is what the preset bar AND
  // the Share button both read. Without it the Share button silently did
  // nothing here - `if (!reg) return;` - while working on every other tab.
  wirePresetBar("sg",
    function collect() {
      return {
        p: $("sg-p").value, na: $("sg-na").value, nb: $("sg-nb").value,
        mono: $("sg-mono").value, m0: $("sg-m0").value,
        tMode: $("sg-t-mode").value, tVal: $("sg-t-val").value,
        gel: Array.prototype.map.call(document.querySelectorAll(".sg-gel-row"), function (row) {
          return {
            n: row.querySelector(".sg-g-name").value,
            m: row.querySelector(".sg-g-mol").value,
            f: row.querySelector(".sg-g-f").value,
            t: row.querySelector(".sg-g-type").value
          };
        })
      };
    },
    function apply(s) {
      if (!s) return;
      const set = (id, v) => { if (v !== undefined && $(id)) $(id).value = v; };
      set("sg-p", s.p); set("sg-na", s.na); set("sg-nb", s.nb);
      set("sg-mono", s.mono); set("sg-m0", s.m0);
      set("sg-t-mode", s.tMode); set("sg-t-val", s.tVal);
      if (Array.isArray(s.gel)) {
        $("sg-gel-rows").innerHTML = "";
        s.gel.forEach(function (g) { addGelRow(g.n, g.m, g.f, g.t); });
      }
      recalcDP(); recalcTarget(); drawCurve(); recalcGel();
    });
}

// The unit toggle and Share act on the open tab, so they sit in its heading
// beside Print recipe rather than on a row of their own under the tabs (and
// off-screen at the end of the scrolling tab row on a phone).
function placeTabTools() {
  const tools = document.querySelector(".tab-tools");
  const print = document.querySelector(".panel.active > .panel-head > .print-btn");
  if (tools && print && tools.nextElementSibling !== print) print.before(tools);
}
function switchTab(targetId) {
  // aria-pressed says which mechanism is showing; it was colour only. (The row
  // is a set of view buttons, not an ARIA tablist: no arrow keys, no panels
  // wired with aria-controls, so it no longer claims to be one.)
  document.querySelectorAll(".tab-btn[data-target]").forEach((b) => {
    b.classList.toggle("active", b.dataset.target === targetId);
    b.setAttribute("aria-pressed", String(b.dataset.target === targetId));
  });
  document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === `panel-${targetId}`));
  placeTabTools();
  try { localStorage.setItem(LAST_TAB_KEY, targetId); } catch (e) {}
  // The address names the open tab, so it can be bookmarked or copied; a #r=
  // share link is left alone.
  if (location.hash.indexOf("#r=") !== 0 && location.hash !== "#" + targetId) history.replaceState(null, "", "#" + targetId);
  // Keep the sidebar's current-page mark on the entry for this tab (Step-growth
  // has its own), else on the plain Calculator link.
  const sideLinks = [...document.querySelectorAll('.side-nav a[href^="calculator.html"]')];
  const mark = sideLinks.find((l) => l.hash === "#" + targetId) || sideLinks.find((l) => !l.hash);
  sideLinks.forEach((l) => { if (l === mark) l.setAttribute("aria-current", "page"); else l.removeAttribute("aria-current"); });
  syncWideLayout();
  summaryBar.refresh();
  revealActiveTab();
}

// On a phone the tab strip is one scrolling row, so the tab you are on can sit
// off-screen - most obviously on load, when the last tab you used is restored
// from localStorage and might be the eleventh. Bring it into view. inline:
// "nearest" so it does not yank a tab that is already visible to the centre.
function revealActiveTab() {
  const active = document.querySelector(".tab-btn.active");
  const bar = document.getElementById("tabs");
  if (!active || !bar || bar.scrollWidth <= bar.clientWidth) return;
  active.scrollIntoView({ inline: "nearest", block: "nearest" });
}

// Only panels split into .calc-inputs / .calc-output can use the two-column
// layout; the rest are a single sequence of cards and must stay one column.
function syncWideLayout() {
  const panel = document.querySelector(".panel.active");
  const wide = !!(panel && panel.querySelector(":scope > .calc-output"));
  document.body.classList.toggle("calc-wide", wide);
}

// Crossing the 1000px breakpoint swaps between the sticky two-column layout
// (where the bar is redundant) and the stacked one (where it is the point).
if (window.matchMedia) {
  const wide = window.matchMedia("(min-width: 1000px)");
  const onChange = () => summaryBar.refresh();
  if (wide.addEventListener) wide.addEventListener("change", onChange);
  else if (wide.addListener) wide.addListener(onChange);
}

document.addEventListener("DOMContentLoaded", init);
