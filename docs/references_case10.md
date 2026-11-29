# References for the Case 10 report (diffusion layer, Stokes layer, sound at the wafer)

Each entry says what it is used for in the report. Status: **[read]** = the PDF is in hand and the quoted point was
checked (Downloads); **[std]** = standard reference cited from the literature, volume/page to be checked against the
original before the report is shared; **[verify]** = details (authors or pages) less certain, check first.

## A. Diffusion layer on a spinning wafer (Levich film, δ_N = 54 µm)

| # | Reference | Used for | Status |
|---|---|---|---|
| A1 | V. G. Levich, "The theory of concentration polarization", *Acta Physicochim. URSS* 17, 257 (1942) | original rotating-disk mass-transfer result, k_m = 0.620 D^(2/3) ν^(−1/6) Ω^(1/2) | std |
| A2 | V. G. Levich, *Physicochemical Hydrodynamics*, Prentice-Hall (1962), ch. 2 | same formula, derivation; δ_N = D/k_m = 1.61 D^(1/3) ν^(1/6) Ω^(−1/2); δ_N/δ_v = 1.61 Sc^(−1/3) | std |
| A3 | A. J. Bard and L. R. Faulkner, *Electrochemical Methods*, 2nd ed., Wiley (2001), §9.3 | textbook form of the Levich equation and the diffusion-layer thickness | std |
| A4 | D. P. Gregory and A. C. Riddiford, "Transport to the surface of a rotating disc", *J. Chem. Soc.* 3756 (1956) | correction of 0.620 for finite Schmidt number (small at Sc = 49) | verify |
| A5 | J. Newman, "Schmidt number correction for the rotating disk", *J. Phys. Chem.* 70, 1327 (1966) | same correction; justifies using 0.620 at Sc ≈ 49 | std |
| A6 | A. C. Riddiford, "The rotating disk system", *Adv. Electrochem. Electrochem. Eng.* 4, 47 (1966) | review: validity range of the Levich film, uniform accessibility of the disk | std |
| A7 | M. A. Lévêque, "Les lois de la transmission de chaleur par convection", *Ann. Mines* 13, 201 (1928) | near-wall (high-Sc) form k = D^(2/3) C^(1/3)/(3^(1/3) Γ(4/3)) used to re-derive 0.620 (docs/case_formulas.md) | std |
| A8 | J. Newman and K. E. Thomas-Alyea, *Electrochemical Systems*, 3rd ed., Wiley (2004), ch. 17 | rotating disk, Nernst diffusion layer, Nernst–Planck transport | std |

## B. Flow on a spinning wafer (von Kármán pump, δ_v = 123 µm, v_down = 3.4 mm/s)

| # | Reference | Used for | Status |
|---|---|---|---|
| B1 | T. von Kármán, "Über laminare und turbulente Reibung", *Z. Angew. Math. Mech.* 1, 233 (1921) | rotating-disk flow, velocity layer √(ν/Ω) | std |
| B2 | W. G. Cochran, "The flow due to a rotating disc", *Proc. Camb. Phil. Soc.* 30, 365 (1934) | accurate solution: axial inflow 0.886 √(νΩ), wall coefficient 0.51023 | std |
| B3 | A. G. Emslie, F. T. Bonner and L. G. Peck, "Flow of a viscous liquid on a rotating disk", *J. Appl. Phys.* 29, 858 (1958) | spin-off film thickness on the wafer (spin_film in etchsim/props.py) | std |
| B4 | H. Schlichting and K. Gersten, *Boundary-Layer Theory*, 9th ed., Springer (2017) | rotating disk (ch. on 3D boundary layers), Stokes second problem, Schlichting streaming | std |
| B5 | F. Homann, "Der Einfluss grosser Zähigkeit bei der Strömung um den Zylinder und um die Kugel", *Z. Angew. Math. Mech.* 16, 153 (1936) | axisymmetric stagnation flow (Homann), used for the jet-impingement comparison 0.850 | std |

## C. Stokes layer (δ = √(2ν/ω) = 0.39 µm; u_x profile)

| # | Reference | Used for | Status |
|---|---|---|---|
| C1 | G. G. Stokes, "On the effect of the internal friction of fluids on the motion of pendulums", *Trans. Camb. Phil. Soc.* 9, 8 (1851) | oscillating-wall solution, δ = √(2ν/ω), decay e^(−z/δ) | std |
| C2 | Schlichting & Gersten (B4), "Stokes' second problem" | u_x(z,t) = u_t[cos ωt − e^(−z/δ) cos(ωt − z/δ)] with the wall held still | std |
| C3 | P. A. Deymier et al., "Streaming and removal forces due to second-order sound field during megasonic cleaning of silicon wafers", *J. Appl. Phys.* 88, 6821 (2000) | acoustic boundary layer scales as √(μ/ωρ); "extends only over a very few micrometers"; "does not exceed 3 µm" (700 kHz) — our check gives 0.64 µm, 1 % at 2.9 µm; streaming force reaches hundreds of µm at the Rayleigh angle | **read** |
| C4 | P. A. Deymier et al., "Theoretical calculation of the acoustic force on a patterned silicon wafer during megasonic cleaning", *J. Appl. Phys.* 88, 2423 (2000) | first-order (non-viscous) pressure field and force on wafer patterns; fluid treated as non-viscous there | **read** |
| C5 | L. D. Landau and E. M. Lifshitz, *Fluid Mechanics*, 2nd ed., Pergamon (1987), §24 | oscillatory motion in a viscous fluid; penetration depth √(2ν/ω) | std |

## D. Oscillatory mixing (D_osc = u_t²/2ω, Taylor–Aris)

| # | Reference | Used for | Status |
|---|---|---|---|
| D1 | G. I. Taylor, "Dispersion of soluble matter in solvent flowing slowly through a tube", *Proc. R. Soc. A* 219, 186 (1953) | shear-enhanced (Taylor) dispersion | std |
| D2 | R. Aris, "On the dispersion of a solute in a fluid flowing through a tube", *Proc. R. Soc. A* 235, 67 (1956) | general moment method for Taylor dispersion | std |
| D3 | P. C. Chatwin, "On the longitudinal dispersion of passive contaminant in oscillatory flows in tubes", *J. Fluid Mech.* 71, 513 (1975) | dispersion in oscillating (zero-mean) flow | std |
| D4 | E. J. Watson, "Diffusion in oscillatory pipe flow", *J. Fluid Mech.* 133, 233 (1983) | method used for the in-slit pumping dispersion (docs/formulation.md) | std |
| D5 | U. H. Kurzweg, "Enhanced heat conduction in oscillating viscous flows within parallel-plate channels", *J. Fluid Mech.* 156, 291 (1985) | oscillatory enhanced transport scaling with the Stokes layer | verify |

## E. Acoustic streaming (kept for the streaming set; Schlichting ≠ D_osc)

| # | Reference | Used for | Status |
|---|---|---|---|
| E1 | Lord Rayleigh, "On the circulation of air observed in Kundt's tubes", *Phil. Trans. R. Soc.* 175, 1 (1884) | outer (Rayleigh) streaming, 3u²/(4c) estimate (≈ 46 µm/s at 15°) | std |
| E2 | H. Schlichting, "Berechnung ebener periodischer Grenzschichtströmungen", *Phys. Z.* 33, 327 (1932) | inner (Schlichting) streaming in the Stokes layer | std |
| E3 | C. Eckart, "Vortices and streams caused by sound waves", *Phys. Rev.* 73, 68 (1948) | bulk (Eckart) streaming, F = 2αI/c | std |
| E4 | W. L. Nyborg, "Acoustic streaming", in *Physical Acoustics* vol. IIB, ed. W. P. Mason, Academic Press (1965) | streaming theory used by Deymier (C3) | std |
| E5 | J. Lighthill, "Acoustic streaming", *J. Sound Vib.* 61, 391 (1978) | review, streaming scales | std |
| E6 | J. M. M. Pinkerton, "The absorption of ultrasonic waves in liquids and its relation to molecular constitution", *Proc. Phys. Soc. B* 62, 129 (1949) | water absorption α ≈ 25×10⁻¹⁵ f² (25 °C) behind α = 10.5×10⁻¹⁵ f² at 60 °C (ASSUMED) | verify |

## F. Sound at the wafer (reflection, in phase / not in phase)

| # | Reference | Used for | Status |
|---|---|---|---|
| F1 | L. M. Brekhovskikh, *Waves in Layered Media*, 2nd ed., Academic Press (1980) | reflection of a liquid wave from an elastic solid: R(θ), \|1+R\|, \|1−R\|, critical angles | std |
| F2 | L. E. Kinsler, A. R. Frey, A. B. Coppens and J. V. Sanders, *Fundamentals of Acoustics*, 4th ed., Wiley (2000) | plane waves, p₀ = √(2ρcI), U₀ = p₀/(ρc), phase k_x x − ωt, trace wavelength | std |
| F3 | I. A. Viktorov, *Rayleigh and Lamb Waves*, Plenum (1967) | Rayleigh wave and Rayleigh angle of silicon (~72° from the surface) | std |
| F4 | M. A. Hopcroft, W. D. Nix and T. W. Kenny, "What is the Young's modulus of silicon?", *J. Microelectromech. Syst.* 19, 229 (2010) | silicon elastic constants behind c_L = 8433, c_S = 5843 m/s | std |

## G. Megasonic processing of wafers and trenches (context)

| # | Reference | Used for | Status |
|---|---|---|---|
| G1 | Deymier et al. 2000 (C3, C4) | boundary layer only matters for particles at the surface; streaming is the far-reaching effect | read |
| G2 | P. A. Deymier et al., "Second-order sound field during megasonic cleaning of patterned silicon wafers: Application to ridges and trenches", *J. Appl. Phys.* (Oct 2001) | follow-up on trenches (listed in the C3 PDF header) | verify (volume/pages) |
| G3 | "Megasonic-assisted development of nanostructures", *J. Vac. Sci. Technol. B* (June 2006) and "... Investigations on high aspect ratio nanoholes", *Appl. Phys. Lett.* (Nov 2004) | megasonics in high-aspect-ratio features (listed in the PDF headers) | verify (authors, pages) |
| G4 | Lin, Busnaina and Suni, "Cleaning of high aspect ratio submicron trenches", IEEE/SEMI ASMC (2002) | trench cleaning reproduced in 3d_nand (Paper A) | read (repo) |

## H. Liquid properties and diffusivities

| # | Reference | Used for | Status |
|---|---|---|---|
| H1 | W. Wagner and A. Pruss, "The IAPWS formulation 1995 ...", *J. Phys. Chem. Ref. Data* 31, 387 (2002) | water density 983.2 kg/m³ at 60 °C | std |
| H2 | M. L. Huber et al., "New international formulation for the viscosity of H₂O", *J. Phys. Chem. Ref. Data* 38, 101 (2009) | μ = 0.4665 mPa·s (60 °C), 0.890 (25 °C) → ν = 4.74×10⁻⁷ m²/s | std |
| H3 | V. A. Del Grosso and C. W. Mader, "Speed of sound in pure water", *J. Acoust. Soc. Am.* 52, 1442 (1972) | c = 1551 m/s at 60 °C | std |
| H4 | E. L. Cussler, *Diffusion: Mass Transfer in Fluid Systems*, 3rd ed., Cambridge (2009), table 5.2-2 | D_H₂ = 4.5×10⁻⁹ m²/s at 25 °C | std |
| H5 | C. R. Wilke and P. Chang, "Correlation of diffusion coefficients in dilute solutions", *AIChE J.* 1, 264 (1955) | supports the D ∝ T/μ (Stokes–Einstein) scaling to 60 °C | std |
| H6 | R. B. Bird, W. E. Stewart and E. N. Lightfoot, *Transport Phenomena*, 2nd ed., Wiley (2002) | convection–diffusion equation; "a block moving as one does not mix" (moving-frame argument) | std |

## I. Etch chemistry and in-slit flow

| # | Reference | Used for | Status |
|---|---|---|---|
| I1 | H. Seidel et al., "Anisotropic etching of crystalline silicon in alkaline solutions", *J. Electrochem. Soc.* 137, 3612 (1990) | Si + 2OH⁻ + 2H₂O → SiO₂(OH)₂²⁻ + 2H₂; rate ∝ [H₂O]⁴[OH⁻]^¼ (ASSUMED for TMAH) | std |
| I2 | J. R. Womersley, "Method for the calculation of velocity, rate of flow and viscous drag in arteries when the pressure gradient is known", *J. Physiol.* 127, 553 (1955) | Womersley number in the slit (0.18) | std |
| I3 | H. K. Moffatt, "Viscous and resistive eddies near a sharp corner", *J. Fluid Mech.* 18, 1 (1964) | in-slit decay e^(−4.21 z/W) | std |

## Gaps (no paper found yet — say so in the report)

- No paper combines the **Levich diffusion layer** on a spin tool with the **megasonic Stokes layer** to ask how much of
  the film the sound mixes. That comparison (0.72 % / 3.3 % reach; ×1.003–1.015) is this project's own result.
- Mass transfer on a single-wafer spin tool *with* megasonics (measured k_m vs rpm and power) would be the ideal
  experimental check; a literature search is still to be done.
