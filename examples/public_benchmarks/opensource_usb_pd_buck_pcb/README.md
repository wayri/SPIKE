# Open-Source USB-PD 20 V -> 5 V / 5 A Buck Power-Delivery PCB

Clean-room Apache-2.0 power-delivery and signal-integrity PCB benchmark (`60 mm x 40 mm`, 2-layer FR-4, 1 oz copper):
- `VOUT_5V` high-current bus (`3.0 mm` wide, `42 mm` length, `5 A` load -> analytical resistance `R ≈ 6.9 mOhm`, `ΔV ≈ 34.4 mV` at 20°C Cu)
- `USB_DP` / `USB_DN` coupled signal pair (`0.25 mm` width, `42 mm` length)
- Thermal budget: `U1` buck converter `1.2 W` + `L1` inductor `0.6 W`
- Exercises SPIKE headless CLI DC PI, SI channel, compact thermal, live **Gmsh 5.0.0** PCB volumetric mesh, and live **Elmer FEM 26.2** 3D steady thermal solve!
