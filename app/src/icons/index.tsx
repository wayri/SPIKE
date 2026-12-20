// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import { createElement, forwardRef, type SVGProps } from "react";
import type { LucideIcon, LucideProps } from "lucide-react";

export * from "lucide-react";
export type { LucideIcon, LucideProps } from "lucide-react";

type IconTag = "path" | "circle" | "rect" | "line" | "polyline" | "polygon" | "ellipse";
type IconNode = readonly [IconTag, Readonly<Record<string, string | number>>];
export type WorkbenchIconCategory = "Electrical" | "RF / SI" | "Thermal" | "Geometry" | "Results" | "Application" | "Viewport" | "Navigation" | "Status";
export type WorkbenchIconMeta = { name: string; description: string; category: WorkbenchIconCategory; icon: LucideIcon };
const inventory: WorkbenchIconMeta[] = [];

function defineIcon(name: string, description: string, category: WorkbenchIconCategory, nodes: readonly IconNode[]): LucideIcon {
  const Icon = forwardRef<SVGSVGElement, LucideProps>(({ color = "currentColor", size = 24, strokeWidth = 1.8, absoluteStrokeWidth, children, ...props }, ref) => {
    const label = props["aria-label"];
    const resolvedStroke = absoluteStrokeWidth && typeof size === "number" ? Number(strokeWidth) * 24 / size : strokeWidth;
    const accessibility: SVGProps<SVGSVGElement> = label || props["aria-labelledby"] ? { role: "img" } : { "aria-hidden": true };
    return <svg ref={ref} xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={resolvedStroke} strokeLinecap="round" strokeLinejoin="round" {...accessibility} {...props}>
      {label ? <title>{String(label)}</title> : null}
      {nodes.map(([tag, attributes], index) => createElement(tag, { ...attributes, key: `${name}-${index}` }))}
      {children}
    </svg>;
  }) as LucideIcon;
  Icon.displayName = name;
  inventory.push({ name, description, category, icon: Icon });
  return Icon;
}

const p = (d: string): IconNode => ["path", { d }];
const c = (cx: number, cy: number, r: number): IconNode => ["circle", { cx, cy, r }];
const r = (x: number, y: number, width: number, height: number, rx = 1): IconNode => ["rect", { x, y, width, height, rx }];

export const Activity = defineIcon("Activity", "Measured waveform and live engineering activity", "Results", [p("M3 13h3l2-6 4 11 3-8 2 3h4")]);
export const CircuitBoard = defineIcon("CircuitBoard", "PCB outline with routed pads and vias", "Geometry", [r(3, 4, 18, 16, 2), c(7, 8, 1), c(17, 16, 1), p("M8 8h4v4h4v4M7 16h4M17 8h-2")]);
export const Grid3X3 = defineIcon("Grid3X3", "Structured engineering mesh cells", "Geometry", [p("M4 4h16v16H4zM9 4v16M15 4v16M4 9h16M4 15h16"), c(15, 9, 1)]);
export const Crosshair = defineIcon("Crosshair", "Field or voltage probe target", "Results", [c(12, 12, 6), c(12, 12, 1.5), p("M12 2v4M12 18v4M2 12h4M18 12h4")]);
export const Omega = defineIcon("Omega", "Impedance and resistance quantity", "Electrical", [p("M7 19h-3v-3h4c-2-1.4-3-3.4-3-5.7A7 7 0 0 1 19 10.3c0 2.3-1 4.3-3 5.7h4v3h-3M9 19h6")]);
export const ThermometerSun = defineIcon("ThermometerSun", "Thermal state and heat exposure", "Thermal", [p("M8 5a2 2 0 0 1 4 0v8.5a4 4 0 1 1-4 0zM10 9v7"), c(18, 6, 2), p("M18 1v1M18 10v1M13 6h1M22 6h1M15 3l-.8-.8M21.8 9.8 21 9")]);
export const Cpu = defineIcon("Cpu", "Solver compute engine", "Application", [r(6, 6, 12, 12, 2), r(9, 9, 6, 6, 1), p("M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4")]);
export const Microchip = defineIcon("Microchip", "Circuit and SPICE model", "Electrical", [r(7, 5, 10, 14, 2), p("M10 9h4v6h-4zM3 8h4M3 12h4M3 16h4M17 8h4M17 12h4M17 16h4")]);
export const Plug = defineIcon("Plug", "RF or electrical port", "Electrical", [p("M8 4v6M16 4v6M6 10h12v2a6 6 0 0 1-6 6v3M9 7h6")]);
export const PlugZap = defineIcon("PlugZap", "Driven source terminal", "Electrical", [p("M7 3v6M15 3v6M5 9h12v2a6 6 0 0 1-6 6v4M14 12l-3 4h3l-2 3")]);
export const ChartSpline = defineIcon("ChartSpline", "Frequency response curve", "Results", [p("M4 4v16h17M6 16c3-7 5 2 8-5s4-4 7-1"), c(14, 11, 1)]);
// Visibility controls stay distinct from the electrical signal-eye symbol.
export const Visibility = defineIcon("Visibility", "Show a hidden tool or control", "Application", [p("M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12"), c(12,12,3)]);
export const VisibilityOff = defineIcon("VisibilityOff", "Hide a tool and retain its state", "Application", [p("m3 3 18 18M9.5 6.3A13 13 0 0 1 12 6c6.5 0 10 6 10 6a19 19 0 0 1-3.1 3.5M6.2 6.8A19 19 0 0 0 2 12s3.5 6 10 6c1.9 0 3.6-.5 5-1.2M10 10a3 3 0 0 0 4 4")]);
export const SignalEye = defineIcon("SignalEye", "Signal integrity eye diagram", "RF / SI", [p("M2.5 12s3.5-5 9.5-5 9.5 5 9.5 5-3.5 5-9.5 5-9.5-5-9.5-5z"), c(12, 12, 2.3), p("M8 8l8 8M16 8l-8 8")]);
export const Layers3 = defineIcon("Layers3", "PCB stackup and material layers", "Geometry", [p("M3 8l9-5 9 5-9 5zM5 12l7 4 7-4M5 16l7 4 7-4")]);
// The generic visibility name always uses the conventional eye glyph.
export const Eye = Visibility;
export const Boxes = defineIcon("Boxes", "MCAD assembly solids", "Geometry", [p("M4 7l5-3 5 3-5 3zM4 7v6l5 3 5-3V7M14 10l3-2 4 2-4 2zM14 10v6l3 2 4-2v-6")]);
export const Cable = defineIcon("Cable", "Harness or bond connection", "Electrical", [p("M5 5h4v4H7v4a5 5 0 0 0 10 0V9h-2V5h4M3 3h2v4H3zM19 3h2v4h-2z")]);
export const Network = defineIcon("Network", "Connected electrical topology", "Electrical", [c(5, 6, 2), c(19, 6, 2), c(12, 18, 2), p("M7 7l4 9M17 7l-4 9M7 6h10")]);
export const Radar = defineIcon("Radar", "EMI risk screening", "RF / SI", [p("M12 12l7-3M12 4a8 8 0 1 0 8 8M12 8a4 4 0 1 0 4 4"), c(12, 12, 1)]);
export const RadioTower = defineIcon("RadioTower", "RF radiation source", "RF / SI", [p("M12 5v14M9 21h6M10 19l2-7 2 7M7 8a7 7 0 0 0 0 8M17 8a7 7 0 0 1 0 8M4 5a11 11 0 0 0 0 14M20 5a11 11 0 0 1 0 14")]);
export const SatelliteDish = defineIcon("SatelliteDish", "Far-field radiation pattern", "RF / SI", [p("M5 4a11 11 0 0 0 15 15M5 4v7a8 8 0 0 0 8 8h7M12 12l7-7M15 5h4v4"), c(11, 13, 1)]);
export const ScanLine = defineIcon("ScanLine", "Near-field scan plane", "RF / SI", [p("M4 5h16v14H4zM4 10h16M9 5v14M15 5v14M6 16c3-5 8-5 12 0")]);
export const MapPinPlus = defineIcon("MapPinPlus", "Place a measurement probe", "Results", [p("M12 21s6-6 6-12a6 6 0 1 0-12 0c0 6 6 12 6 12zM12 6v6M9 9h6")]);
export const TableProperties = defineIcon("TableProperties", "Engineering data table", "Results", [r(3, 4, 18, 16, 1), p("M3 9h18M9 9v11M9 14h12"), c(6, 14, 1)]);
export const FileChartColumn = defineIcon("FileChartColumn", "Engineering report", "Results", [p("M6 3h8l4 4v14H6zM14 3v5h4M9 17v-3M12 17v-6M15 17v-4")]);
export const SquareTerminal = defineIcon("SquareTerminal", "Python or solver console", "Application", [r(3, 4, 18, 16, 2), p("M7 9l3 3-3 3M12 16h5")]);
export const BatteryCharging = defineIcon("BatteryCharging", "Power integrity and DC delivery", "Electrical", [r(3, 7, 16, 10, 2), p("M19 10h2v4h-2M8 9l-2 4h4l-2 3M13 10h3M13 14h3")]);
export const Waypoints = defineIcon("Waypoints", "Bulk net routes", "Electrical", [c(5, 5, 2), c(19, 7, 2), c(7, 19, 2), p("M7 5h4a4 4 0 0 1 4 4v3a4 4 0 0 1-4 4H9M17 8l-3 3")]);
export const AudioWaveform = defineIcon("AudioWaveform", "Transient waveform", "Results", [p("M3 12h2l2-7 3 14 3-10 3 6 2-3h3")]);
export const Workflow = defineIcon("Workflow", "Power-tree workflow", "Electrical", [r(3, 3, 6, 5, 1), r(15, 16, 6, 5, 1), r(3, 16, 6, 5, 1), p("M9 5.5h4a4 4 0 0 1 4 4V16M6 8v8")]);
export const Magnet = defineIcon("Magnet", "Magnetic coupling risk", "RF / SI", [p("M5 4h5v8a2 2 0 0 0 4 0V4h5v8a7 7 0 0 1-14 0zM5 8h5M14 8h5")]);
export const Split = defineIcon("Split", "Near-end and far-end crosstalk", "RF / SI", [p("M4 6h5a3 3 0 0 1 3 3v6a3 3 0 0 0 3 3h5M4 18h5a3 3 0 0 0 3-3M17 3l3 3-3 3M17 15l3 3-3 3")]);
export const Binary = defineIcon("Binary", "PAM and digital signaling", "RF / SI", [p("M5 5v6M3 5h4M3 11h4M12 5h4v6h-4zM5 16v3M3 16h4M3 19h4M13 16v3M11 16h4M11 19h4M19 5v6M17 5h4M17 11h4")]);
export const GalleryVertical = defineIcon("GalleryVertical", "Layer visibility gallery", "Geometry", [r(4, 3, 16, 5, 1), r(4, 10, 16, 5, 1), r(4, 17, 16, 4, 1), c(7, 5.5, .7)]);
export const Route = defineIcon("Route", "Selected net domain", "Electrical", [c(5, 5, 2), c(19, 19, 2), p("M7 5h5v5h5v7M9 19H7a2 2 0 0 1-2-2V9")]);
export const ClipboardCheck = defineIcon("ClipboardCheck", "Analysis preflight", "Application", [r(5, 4, 14, 17, 2), p("M9 4V2h6v2M8 13l3 3 5-6")]);
export const FileCog = defineIcon("FileCog", "Prepared solver case", "Application", [p("M5 3h9l5 5v13H5zM14 3v6h5"), c(12, 15, 2.5), p("M12 11v1M12 18v1M8 15h1M15 15h1")]);
export const ServerCog = defineIcon("ServerCog", "Solver runtime manager", "Application", [r(3, 4, 18, 6, 2), r(3, 14, 10, 6, 2), c(7, 7, .8), c(7, 17, .8), c(18, 17, 2.5), p("M18 13v1M18 20v1M14 17h1M21 17h1")]);
export const LayoutDashboard = defineIcon("LayoutDashboard", "Analysis dashboard", "Results", [r(3, 3, 8, 8, 1), r(13, 3, 8, 5, 1), r(13, 10, 8, 11, 1), r(3, 13, 8, 8, 1), p("M15 18l2-4 2 2")]);
export const Flame = defineIcon("Flame", "Heat source", "Thermal", [p("M12 3c1 5-4 5-4 10a4 4 0 0 0 8 0c0-2-1-3-2-4 0 3-4 3-2-6zM12 14c1 1 1 3 0 4")]);
export const Wind = defineIcon("Wind", "Airflow channel", "Thermal", [p("M3 7h11c3 0 3-4 0-4M3 12h15c4 0 4 5 0 5M3 17h8c3 0 3 4 0 4")]);
export const Fan = defineIcon("Fan", "Cooling fan placement", "Thermal", [c(12, 12, 2), c(12, 12, 9), p("M12 10c-1-4 1-6 4-5 3 2 1 5-2 7M14 12c4-1 6 1 5 4-2 3-5 1-7-2M12 14c1 4-1 6-4 5-3-2-1-5 2-7M10 12c-4 1-6-1-5-4 2-3 5-1 7 2")]);
export const CloudSun = defineIcon("CloudSun", "Ambient thermal environment", "Thermal", [c(17, 7, 3), p("M17 2v1M22 7h1M20.5 3.5l.7-.7M5 18h13a3 3 0 0 0 0-6 6 6 0 0 0-11-2 4 4 0 0 0-2 8z")]);
export const ListTree = defineIcon("ListTree", "Scenario hierarchy", "Application", [p("M5 4v15M5 8h5M5 15h5M10 8v4h4"), r(14, 10, 7, 5, 1), r(10, 3, 8, 4, 1), r(10, 17, 8, 4, 1)]);
export const ScanSearch = defineIcon("ScanSearch", "Hover inspection probe", "Results", [p("M4 8V4h4M16 4h4v4M4 16v4h4M20 16v4h-4"), c(11, 11, 4), p("M14 14l4 4")]);
export const Zap = defineIcon("Zap", "Voltage quantity", "Electrical", [p("M13 2 5 13h6l-1 9 9-12h-6z"), p("M4 18h3M17 5h3")]);
export const ArrowRightLeft = defineIcon("ArrowRightLeft", "Current flow quantity", "Electrical", [p("M4 8h14l-3-3M18 8l-3 3M20 16H6l3-3M6 16l3 3"), c(12, 12, 1)]);
export const GitCompareArrows = defineIcon("GitCompareArrows", "Compare result cases", "Results", [p("M7 4v13a3 3 0 0 0 3 3h5M4 7l3-3 3 3M17 20V7a3 3 0 0 0-3-3h-3M20 17l-3 3-3-3")]);
export const Layers2 = defineIcon("Layers2", "Cross-layer relation", "Geometry", [p("M3 8l9-5 9 5-9 5zM5 14l7 4 7-4M12 13v8M9 18l3 3 3-3")]);
export const FileSpreadsheet = defineIcon("FileSpreadsheet", "CSV or tabular export", "Results", [p("M5 3h9l5 5v13H5zM14 3v6h5M8 12h8v6H8zM12 12v6M8 15h8")]);
export const ChartScatter = defineIcon("ChartScatter", "Sampled field results", "Results", [p("M4 3v17h17"), c(8, 15, 1), c(11, 10, 1), c(15, 13, 1), c(18, 7, 1), p("M7 17l4-7 4 3 4-7")]);
export const ChartArea = defineIcon("ChartArea", "Power-integrity result area", "Results", [p("M4 4v16h17M5 17l4-6 4 2 4-7 3 3v8z"), p("M5 17h15")]);
export const Printer = defineIcon("Printer", "Print or PDF report", "Results", [r(6, 3, 12, 6, 1), r(6, 15, 12, 6, 1), p("M6 18H4V9h16v9h-2M16 12h1")]);
export const ChartNoAxesCombined = defineIcon("ChartNoAxesCombined", "Combined analytics", "Results", [p("M4 18l5-6 4 3 7-9M5 8v10M9 6v6M13 9v6M17 4v6"), c(20, 6, 1)]);
export const Settings2 = defineIcon("Settings2", "Application settings", "Application", [p("M4 7h10M18 7h2M4 17h2M10 17h10"), c(16, 7, 2), c(8, 17, 2), p("M4 12h4M12 12h8"), c(10, 12, 2)]);
export const Search = defineIcon("Search", "Find commands and objects", "Application", [c(10, 10, 6), p("M14.5 14.5 21 21")]);
export const X = defineIcon("X", "Close the current surface", "Application", [p("M5 5l14 14M19 5 5 19")]);
export const Plus = defineIcon("Plus", "Add an item", "Application", [c(12, 12, 9), p("M12 7v10M7 12h10")]);
export const Save = defineIcon("Save", "Save the current artifact", "Application", [p("M4 3h13l3 3v15H4zM8 3v6h8V3M8 21v-7h8v7"), c(14, 6, .7)]);
export const Play = defineIcon("Play", "Run the selected workflow", "Application", [p("M8 4l13 8-13 8z")]);
export const RefreshCw = defineIcon("RefreshCw", "Refresh a bounded data source", "Application", [p("M19 8a8 8 0 0 0-14-2L3 8M3 4v4h4M5 16a8 8 0 0 0 14 2l2-2M21 20v-4h-4")]);
export const Trash2 = defineIcon("Trash2", "Remove an item", "Application", [p("M5 7h14M9 7V4h6v3M7 7l1 14h8l1-14M10 11v6M14 11v6")]);

// Original SPIKE artwork: keep distinct action semantics in this registered library.
export const BoardResultsIcon = defineIcon("BoardResultsIcon", "Board geometry and plotted results", "Geometry", [r(3,4,18,16), p("M7 8h3v3H7zM7 16h3l3-4 3 2 2-5")]);
export const PhysicalStackupIcon = defineIcon("PhysicalStackupIcon", "Physical layer thickness and material stack", "Geometry", [p("M4 5h13v3H4zM4 11h13v3H4zM4 17h13v3H4zM21 4v17M19 6l2-2 2 2M19 19l2 2 2-2")]);
export const HighlightSelectedNetIcon = defineIcon("HighlightSelectedNetIcon", "Highlight the selected electrical route", "Electrical", [c(4,18,2), c(19,5,2), p("M6 18h6V5h5M3 4v4M1 6h4M17 15v6M14 18h6")]);
export const HighlightAnalyzedNetsIcon = defineIcon("HighlightAnalyzedNetsIcon", "Highlight routes included in analysis", "Electrical", [p("M3 6h7v12h10M3 18h4V6h7M15 7l2 2 4-5"), c(3,6,1), c(20,18,1)]);
export const IsolateAnalyzedNetsIcon = defineIcon("IsolateAnalyzedNetsIcon", "Isolate analyzed routes from other geometry", "Electrical", [p("M7 3H3v4M17 3h4v4M3 17v4h4M21 17v4h-4M7 16h5V8h5"), c(7,16,1.5), c(17,8,1.5)]);
export const OpaqueSurfaceIcon = defineIcon("OpaqueSurfaceIcon", "Display solid opaque surfaces", "Viewport", [p("M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4M12 11v10"), ["path",{d:"M4 7l8 4v10l-8-4z",fill:"currentColor",fillOpacity:.28}]]);
export const TransparentSurfaceIcon = defineIcon("TransparentSurfaceIcon", "Display transparent surfaces", "Viewport", [p("M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4M12 11v10"), ["path",{d:"M4 17l8-4 8 4M12 3v10",strokeDasharray:"2 2"}]]);
export const OrbitViewIcon = defineIcon("OrbitViewIcon", "Orbit the camera around geometry", "Viewport", [c(12,12,3), ["ellipse",{cx:12,cy:12,rx:10,ry:5,transform:"rotate(-35 12 12)"}], p("M17 3h4v4")]);
export const PanViewIcon = defineIcon("PanViewIcon", "Pan the camera in the view plane", "Viewport", [p("M8 13V6a1.5 1.5 0 0 1 3 0v5M11 6V4a1.5 1.5 0 0 1 3 0v7M14 7a1.5 1.5 0 0 1 3 0v5M17 10a1.5 1.5 0 0 1 3 0v5c0 4-2 6-6 6h-1c-2 0-3-1-4-2l-5-6a1.5 1.5 0 0 1 2-2l3 3")]);
export const FitViewIcon = defineIcon("FitViewIcon", "Fit all geometry inside the viewport", "Viewport", [p("M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6M3 3l5 5M21 3l-5 5M21 21l-5-5M3 21l5-5"), r(9,9,6,6)]);
export const SelectToolIcon = defineIcon("SelectToolIcon", "Select an object in the viewport", "Viewport", [p("M5 3l14 9-7 2-3 7z")]);
export const View2DIcon = defineIcon("View2DIcon", "Planar two-dimensional view", "Viewport", [p("M4 4v16h16M7 15V8h10v7zM17 5l3-2M20 3v4")]);
export const View3DIcon = defineIcon("View3DIcon", "Perspective three-dimensional view", "Viewport", [p("M12 3l9 5v9l-9 5-9-5V8zM3 8l9 5 9-5M12 13v9")]);
export const SectionPlaneIcon = defineIcon("SectionPlaneIcon", "Cut geometry with a section plane", "Viewport", [p("M4 8l8-4 8 4v10l-8 4-8-4zM2 13l10-5 10 5-10 5zM12 18v4")]);
export const MeasureDistanceIcon = defineIcon("MeasureDistanceIcon", "Measure distance between geometry points", "Viewport", [p("M4 17l13-13 4 4L8 21zM8 13l2 2M11 10l2 2M14 7l2 2M3 3v5M1 5h5")]);
export const ResetViewIcon = defineIcon("ResetViewIcon", "Restore the default camera view", "Viewport", [p("M4 9a8 8 0 1 1 0 7M4 4v5h5M9 13l3-3 3 3v4H9z")]);
export const ProjectFilesIcon = defineIcon("ProjectFilesIcon", "Project files and imported sources", "Navigation", [p("M3 7V4h7l2 3h9v13H3zM7 11h6M7 15h9")]);
export const StudiesIcon = defineIcon("StudiesIcon", "Study cases and simulation configurations", "Navigation", [r(3,3,6,5), r(15,9,6,5), r(15,17,6,4), p("M6 8v11h9M6 11h9")]);
export const MaterialsLibraryIcon = defineIcon("MaterialsLibraryIcon", "Material property library", "Navigation", [p("M4 4h5v16H4zM11 4h5v16h-5zM17 5l3-1 3 15-3 1zM5 8h3M12 8h3")]);
export const MeshWorkspaceIcon = defineIcon("MeshWorkspaceIcon", "Prepared mesh and discretization controls", "Navigation", [p("M3 17l4-12 10-2 4 13-9 5zM7 5l5 16M3 17l14-14M7 5l14 11M3 17l18-1M12 21l5-18")]);
export const BoundaryConditionsIcon = defineIcon("BoundaryConditionsIcon", "Boundary conditions and applied constraints", "Navigation", [p("M4 4v16M1 7l3-3M1 12l3-3M1 17l3-3M8 6h12v12H8M8 12h9M14 9l3 3-3 3")]);
export const ResultsWorkspaceIcon = defineIcon("ResultsWorkspaceIcon", "Simulation results and field visualization", "Navigation", [r(3,3,18,18), p("M7 17v-4M11 17V8M15 17v-6M7 6h10M18 8v9")]);
export const DiagnosticsIcon = defineIcon("DiagnosticsIcon", "Diagnostics and actionable project issues", "Navigation", [p("M8 3h8l5 9-5 9H8l-5-9zM12 7v6"), c(12,17,.7)]);
export const HelpLibraryIcon = defineIcon("HelpLibraryIcon", "Guides and engineering reference", "Navigation", [p("M12 5C9 3 5 3 2 4v15c3-1 7-1 10 1 3-2 7-2 10-1V4c-3-1-7-1-10 1zM12 5v15M5 8h4M15 8h4")]);
export const ReadyStatusIcon = defineIcon("ReadyStatusIcon", "Ready or completed successfully", "Status", [c(12,12,9), p("M7 12l3 3 7-7")]);
export const WarningStatusIcon = defineIcon("WarningStatusIcon", "Warning requiring attention", "Status", [p("M12 3l10 18H2zM12 9v5"), c(12,18,.7)]);
export const ErrorStatusIcon = defineIcon("ErrorStatusIcon", "Failure or invalid configuration", "Status", [p("M8 2h8l6 6v8l-6 6H8l-6-6V8zM8 8l8 8M16 8l-8 8")]);
export const PendingStatusIcon = defineIcon("PendingStatusIcon", "Pending or waiting for execution", "Status", [c(12,12,9), p("M12 6v6l4 3")]);
export const UnsupportedStatusIcon = defineIcon("UnsupportedStatusIcon", "Unavailable or unsupported operation", "Status", [c(12,12,9), p("M6 18L18 6")]);
export const ImportArtifactIcon = defineIcon("ImportArtifactIcon", "Import a source into the project", "Application", [p("M14 3h6v18H4v-6M4 3v9h10M10 8l4 4-4 4")]);
export const ExportArtifactIcon = defineIcon("ExportArtifactIcon", "Export an artifact from the project", "Application", [p("M10 3H4v18h16v-6M10 12h11M17 8l4 4-4 4")]);
export const DuplicateArtifactIcon = defineIcon("DuplicateArtifactIcon", "Duplicate the current artifact", "Application", [r(8,8,13,13), p("M16 5V3H3v13h2M12 14h5M14.5 11.5v5")]);
export const RunStudyIcon = defineIcon("RunStudyIcon", "Execute the selected simulation study", "Application", [p("M8 3v5l-5 10a2 2 0 0 0 2 3h14a2 2 0 0 0 2-3L16 8V3M6 3h12M9 13h6M10 16l5 2-5 2z")]);
export const StopStudyIcon = defineIcon("StopStudyIcon", "Stop an executing study", "Application", [r(3,3,18,18,3), ["rect",{x:8,y:8,width:8,height:8,fill:"currentColor",stroke:"none"}]]);

export const FolderOpen = defineIcon("FolderOpen", "Open a project or folder", "Application", [p("M3 8V4h7l3 3h8v3M3 8h18l-3 12H3z")]);
export const FilePlus = defineIcon("FilePlus", "Create a new document", "Application", [p("M14 3H5v18h14V8zM14 3v5h5M12 11v7M8.5 14.5h7")]);
export const File = defineIcon("File", "Document artifact", "Application", [p("M5 3h9l5 5v13H5zM14 3v5h5")]);
export const SaveAs = defineIcon("SaveAs", "Save a separate copy", "Application", [p("M4 3h13l3 3v8M4 3v18h8M8 3v6h8V3M8 21v-7h4M15 19l5-5 2 2-5 5h-2z")]);
export const Download = defineIcon("Download", "Export or download a file", "Application", [p("M12 3v12M7 10l5 5 5-5M4 16v5h16v-5")]);
export const Upload = defineIcon("Upload", "Import or upload a file", "Application", [p("M12 16V4M7 9l5-5 5 5M4 16v5h16v-5")]);
export const FileDown = defineIcon("FileDown", "Export document", "Application", [p("M5 3h9l5 5v13H5zM14 3v5h5M12 10v8M9 15l3 3 3-3")]);
export const FileUp = defineIcon("FileUp", "Import document", "Application", [p("M5 3h9l5 5v13H5zM14 3v5h5M12 18v-8M9 13l3-3 3 3")]);
export const Undo2 = defineIcon("Undo2", "Undo the last action", "Application", [p("M9 4L3 10l6 6M3 10h11a6 6 0 0 1 0 12")]);
export const Redo2 = defineIcon("Redo2", "Redo the last undone action", "Application", [p("M15 4l6 6-6 6M21 10H10a6 6 0 0 0 0 12")]);
export const UndoIcon = Undo2;
export const RedoIcon = Redo2;
export const Copy = defineIcon("Copy", "Copy selection", "Application", [p("M7 3H3v14h4M7 7h14v14H7zM7 3h10v4")]);
export const ClipboardPaste = defineIcon("ClipboardPaste", "Paste copied selection", "Application", [p("M9 4H5v17h14V4h-4M9 2h6v4H9zM8 11h8M8 15h6")]);
export const Clipboard = defineIcon("Clipboard", "Clipboard contents", "Application", [p("M9 4H5v17h14V4h-4M9 2h6v4H9z")]);
export const Pin = defineIcon("Pin", "Pin this panel or item", "Application", [p("M8 3h8l-1 6 4 4v2H5v-2l4-4zM12 15v7")]);
export const PinOff = defineIcon("PinOff", "Unpin this panel or item", "Application", [p("M3 3l18 18M9 4h7l-1 5 4 4v2h-3M9 9l-4 4v2h7v7")]);
export const Menu = defineIcon("Menu", "Open application menu", "Application", [p("M4 6h16M4 12h16M4 18h16")]);
export const MoreHorizontal = defineIcon("MoreHorizontal", "More actions", "Application", [p("M4 12h1M11.5 12h1M19 12h1")]);
export const MoreVertical = defineIcon("MoreVertical", "More panel actions", "Application", [p("M12 4v1M12 11.5v1M12 19v1")]);
export const PanelLeft = defineIcon("PanelLeft", "Toggle left sidebar", "Application", [p("M3 3h18v18H3zM9 3v18")]);
export const PanelRight = defineIcon("PanelRight", "Toggle right inspector", "Application", [p("M3 3h18v18H3zM15 3v18")]);
export const PanelBottom = defineIcon("PanelBottom", "Toggle bottom panel", "Application", [p("M3 3h18v18H3zM3 15h18")]);
export const PanelsTopLeft = defineIcon("PanelsTopLeft", "Arrange workspace panels", "Application", [p("M3 3h18v18H3zM3 8h18M9 8v13")]);
export const Bell = defineIcon("Bell", "Open notifications", "Application", [p("M5 17h14l-2-4V9a5 5 0 0 0-10 0v4zM10 21h4M12 2v2")]);
export const BellOff = defineIcon("BellOff", "Mute notifications", "Application", [p("M3 3l18 18M8 5a5 5 0 0 1 9 4v4M7 9v4l-2 4h12M10 21h4")]);
export const CircleHelp = defineIcon("CircleHelp", "Open contextual help", "Application", [p("M12 16v-3c5-2 3-7-1-7-2 0-3 1-3 3M12 19h.01"), c(12,12,10)]);
export const HelpCircle = CircleHelp;
export const ZoomIn = defineIcon("ZoomIn", "Zoom into geometry", "Application", [p("M14 14l7 7M7 9h6M10 6v6"), c(10,9,6)]);
export const ZoomOut = defineIcon("ZoomOut", "Zoom out from geometry", "Application", [p("M14 14l7 7M7 9h6"), c(10,9,6)]);
export const ChevronDown = defineIcon("ChevronDown", "Expand or open choices", "Application", [p("M5 9l7 7 7-7")]);
export const ChevronUp = defineIcon("ChevronUp", "Collapse choices", "Application", [p("M5 15l7-7 7 7")]);
export const ChevronLeft = defineIcon("ChevronLeft", "Previous or back", "Application", [p("M15 5l-7 7 7 7")]);
export const ChevronRight = defineIcon("ChevronRight", "Next or expand", "Application", [p("M9 5l7 7-7 7")]);
export const ChevronsLeft = defineIcon("ChevronsLeft", "Move to first item", "Application", [p("M12 5l-7 7 7 7M20 5l-7 7 7 7")]);
export const ChevronsRight = defineIcon("ChevronsRight", "Move to last item", "Application", [p("M4 5l7 7-7 7M12 5l7 7-7 7")]);
export const Link2 = defineIcon("Link2", "Link two items", "Application", [p("M9 15l6-6M8 12l-2 2a3 3 0 0 0 4 4l2-2M12 8l2-2a3 3 0 0 1 4 4l-2 2")]);
export const Unlink = defineIcon("Unlink", "Disconnect linked items", "Application", [p("M3 3l18 18M8 12l-2 2a3 3 0 0 0 4 4l2-2M12 8l2-2a3 3 0 0 1 4 4l-2 2M4 8H1M8 4V1M20 16h3M16 20v3")]);
export const Move = defineIcon("Move", "Move in the view plane", "Application", [p("M12 2v20M2 12h20M8 6l4-4 4 4M8 18l4 4 4-4M6 8l-4 4 4 4M18 8l4 4-4 4")]);
export const RotateCw = defineIcon("RotateCw", "Rotate clockwise", "Application", [p("M20 10a8 8 0 1 0 0 6M20 4v6h-6")]);
export const RotateCcw = defineIcon("RotateCcw", "Rotate counterclockwise", "Application", [p("M4 10a8 8 0 1 1 0 6M4 4v6h6")]);
export const Filter = defineIcon("Filter", "Filter visible items", "Application", [p("M3 4h18l-7 8v7l-4 2v-9z")]);
export const List = defineIcon("List", "Show items as a list", "Application", [p("M8 5h13M8 12h13M8 19h13M3 5h.1M3 12h.1M3 19h.1")]);
export const ListFilter = defineIcon("ListFilter", "Filter list by criteria", "Application", [p("M3 5h18M6 11h12M9 17h6")]);
export const Check = defineIcon("Check", "Confirm selection or action", "Application", [p("M4 12l5 5L20 6")]);
export const ExternalLink = defineIcon("ExternalLink", "Open in another window", "Application", [p("M14 3h7v7M21 3L10 14M10 3H3v18h18v-7")]);
export const Maximize2 = defineIcon("Maximize2", "Expand view", "Application", [p("M14 3h7v7M21 3l-7 7M3 14v7h7M3 21l7-7")]);
export const Minimize2 = defineIcon("Minimize2", "Restore view size", "Application", [p("M3 10h7V3M10 10L3 3M14 21v-7h7M14 14l7 7")]);
export const Info = defineIcon("Info", "Show information", "Application", [p("M12 10v7M12 6h.01"), c(12,12,10)]);
export const Settings = defineIcon("Settings", "Configure preferences", "Application", [p("M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"), c(12,12,6), c(12,12,2)]);

// Side indicators use one cube convention: +X right, +Y back, +Z up.
// Hidden faces are dashed; arrowheads identify the viewing direction as well as fill.
const cubeOutline = p("M12 4l7 4v8l-7 4-7-4V8zM5 8l7 4 7-4M12 12v8");
const sideFace = (d: string, hidden = false): IconNode => ["path", { d, fill:"currentColor", fillOpacity:.28, ...(hidden ? {strokeDasharray:"2 2"} : {}) }];
export const CameraTopIcon = defineIcon("CameraTopIcon", "Top view (+Z)", "Viewport", [sideFace("M12 4l7 4-7 4-7-4z"), cubeOutline, p("M9 2h6")]);
export const CameraBottomIcon = defineIcon("CameraBottomIcon", "Bottom view (-Z), hidden lower face", "Viewport", [cubeOutline, sideFace("M5 16l7-4 7 4-7 4z",true), p("M9 22h6")]);
export const CameraFrontIcon = defineIcon("CameraFrontIcon", "Front view (-Y)", "Viewport", [sideFace("M5 8l7 4v8l-7-4z"), cubeOutline, p("M2 14l2-2M2 14v-3")]);
export const CameraBackIcon = defineIcon("CameraBackIcon", "Back view (+Y), hidden rear face", "Viewport", [cubeOutline, sideFace("M12 4l7 4v8l-7-4z",true), p("M22 10l-2 2M22 10v3")]);
export const CameraLeftIcon = defineIcon("CameraLeftIcon", "Left view (-X), hidden left face", "Viewport", [cubeOutline, sideFace("M12 4v8l-7 4V8z",true), p("M2 7h3M2 7l2-2")]);
export const CameraRightIcon = defineIcon("CameraRightIcon", "Right view (+X)", "Viewport", [sideFace("M12 12l7-4v8l-7 4z"), cubeOutline, p("M22 17h-3M22 17l-2 2")]);
export const CameraIsometricIcon = defineIcon("CameraIsometricIcon", "Isometric view of all three axes", "Viewport", [sideFace("M12 4l7 4v8l-7 4-7-4V8z"), cubeOutline, p("M12 1v2M21 19l-2-1M3 19l2-1")]);

// Right-panel primary tab icons (single expandable right-side shell).
export const PanelTreeIcon = defineIcon("PanelTreeIcon", "Scene tree, layers, stackup, and studies tab", "Navigation", [r(3, 3, 7, 4, 1), r(13, 10, 8, 4, 1), r(13, 17, 8, 4, 1), p("M6.5 7v12h6.5M6.5 12h6.5")]);
export const PanelInspectIcon = defineIcon("PanelInspectIcon", "Selection inspector, nets, and pin-groups tab", "Navigation", [r(3, 3, 18, 18, 2), p("M15 3v18M7 9h4M7 13h3"), c(18.5, 11, 1.5)]);
export const PanelSetupIcon = defineIcon("PanelSetupIcon", "Study setup, materials, BCs, and solver tab", "Navigation", [p("M4 7h8M16 7h4M4 12h4M12 12h8M4 17h10M18 17h2"), c(14, 7, 2), c(10, 12, 2), c(16, 17, 2)]);
export const PanelResultsIcon = defineIcon("PanelResultsIcon", "Field overlays, plots, and comparison tab", "Navigation", [p("M4 4v16h16"), p("M7 16l4-5 3 3 5-7"), c(19, 7, 1.2)]);
export const PanelActivityIcon = defineIcon("PanelActivityIcon", "Issues, probes, console, and notifications tab", "Navigation", [r(3, 4, 18, 16, 2), p("M6 12h3l2-4 2 8 2-4h3")]);

// 4-base + coupled / mixed-physics study icons.
export const StudyPiIcon = defineIcon("StudyPiIcon", "Power integrity core study", "Electrical", [r(3, 5, 18, 14, 2), p("M13 8l-4 5h4l-2 4"), p("M6 10h2M6 14h2M17 10h1M17 14h1")]);
export const StudySiIcon = defineIcon("StudySiIcon", "Signal integrity core study", "RF / SI", [r(3, 5, 18, 14, 2), p("M5 12c2.5-4 4.5-4 7 0s4.5 4 7 0"), p("M5 12c2.5 4 4.5 4 7 0s4.5-4 7 0")]);
export const StudyThermalIcon = defineIcon("StudyThermalIcon", "Thermal core study", "Thermal", [r(3, 5, 18, 14, 2), p("M9 15a2.5 2.5 0 1 1 2 0V9a1 1 0 0 0-2 0z"), p("M15 9c1.5 1.5-1.5 3 0 4.5S13.5 16 15 17")]);
export const StudyEmIcon = defineIcon("StudyEmIcon", "Electromagnetics core study", "RF / SI", [r(3, 5, 18, 14, 2), p("M12 16v-4"), c(12, 11, 1.2), p("M8.5 14a5 5 0 0 1 7 0M6.5 11.5a8 8 0 0 1 11 0")]);
export const CoupledElectrothermalIcon = defineIcon("CoupledElectrothermalIcon", "Coupled PI Joule heating and thermal study", "Thermal", [p("M9 3 4 11h5l-2 7 6-9H8z"), p("M17 6a1.5 1.5 0 0 1 3 0v7.5a3 3 0 1 1-3 0zM18.5 10v4")]);
export const CoupledChtAirflowIcon = defineIcon("CoupledChtAirflowIcon", "Coupled conjugate heat transfer and airflow study", "Thermal", [p("M3 7h9c2.5 0 2.5-3.5 0-3.5M3 12h13c2.5 0 2.5 3.5 0 3.5"), p("M18 13a2.2 2.2 0 1 1 2 0v6.5a2 2 0 1 1-2 0z"), p("M4 18h8")]);
export const CoupledThermomechIcon = defineIcon("CoupledThermomechIcon", "Coupled thermal stress and warpage study", "Geometry", [p("M4 17l8-4 8 4M4 13l8-4 8 4"), p("M6 6l6-2 6 2M12 4v5"), p("M4 17c4 2 12 2 16 0")]);
export const CoupledEmThermalIcon = defineIcon("CoupledEmThermalIcon", "Coupled electromagnetic loss and thermal study", "RF / SI", [p("M4 14a6 6 0 0 1 6-6M4 18a10 10 0 0 1 10-10"), c(4, 18, 1.2), p("M17 6a1.5 1.5 0 0 1 3 0v7.5a3 3 0 1 1-3 0zM18.5 10v4")]);
export const CoupledSiPdnIcon = defineIcon("CoupledSiPdnIcon", "Coupled signal integrity and PDN co-analysis", "RF / SI", [p("M3 8c3-4 6 4 9 0s6-4 9 0"), p("M3 16h18"), p("M7 13v6M12 12v8M17 14v4")]);
export const StudyOpticalIcon = defineIcon("StudyOpticalIcon", "Optical and photonic extension study", "RF / SI", [p("M3 12h5M16 12h5M9 7l3 5-3 5M15 7l-3 5 3 5"), c(12, 12, 1.4)]);

// Undo / Redo, history, revision diff, and simulation profile icons.
export const HistoryStackIcon = defineIcon("HistoryStackIcon", "Transactional undo and redo history stack", "Application", [p("M4 8l8-4 8 4-8 4zM4 12l8 4 8-4M4 16l8 4 8-4"), p("M17 4l3 2-2 3")]);
export const RevisionDiffIcon = defineIcon("RevisionDiffIcon", "Study revision diff and CAD drift check", "Results", [r(3, 4, 8, 16, 1.5), r(13, 4, 8, 16, 1.5), p("M6 9h2M6 13h2M16 11h2M17 10v2M10 19l4-4")]);
export const SimulationProfileIcon = defineIcon("SimulationProfileIcon", "Simulation accuracy and runtime profile", "Application", [p("M4 16a8 8 0 1 1 16 0"), p("M12 16l4-5"), c(12, 16, 1.5), p("M6 19h12")]);

// ECAD + MCAD viewport HUD and 3D visualization engine icons.
export const ClipPlaneXIcon = defineIcon("ClipPlaneXIcon", "Section clip plane normal to X axis", "Viewport", [r(4, 4, 16, 16, 1.5), p("M12 2v20M7 9l3 6M10 9l-3 6")]);
export const ClipPlaneYIcon = defineIcon("ClipPlaneYIcon", "Section clip plane normal to Y axis", "Viewport", [r(4, 4, 16, 16, 1.5), p("M2 12h20M15 5l-2 3-2-3M13 8v2.5")]);
export const ClipPlaneZIcon = defineIcon("ClipPlaneZIcon", "Section clip plane normal to Z axis", "Viewport", [p("M12 3l8 4.5-8 4.5-8-4.5zM4 16.5L12 21l8-4.5"), p("M2 12h20M10 14h4l-4 3h4")]);
export const ProjectionOrthoIcon = defineIcon("ProjectionOrthoIcon", "Orthographic parallel projection", "Viewport", [r(6, 6, 12, 12, 1), p("M2 6h4M2 18h4M18 6h4M18 18h4M6 12h12")]);
export const ProjectionPerspectiveIcon = defineIcon("ProjectionPerspectiveIcon", "Perspective vanishing-point projection", "Viewport", [p("M4 18l5-12h6l5 12zM4 18h16M9 12h6M12 2v4")]);
export const ExplodeAssemblyIcon = defineIcon("ExplodeAssemblyIcon", "Explode stacked boards and enclosure parts", "Geometry", [p("M4 7l8-3 8 3-8 3zM4 17l8-3 8 3-8 3zM12 10v4M9 12l3-2 3 2"), p("M12 21v-2M12 3V1")]);
export const PinGroupSplitIcon = defineIcon("PinGroupSplitIcon", "Split net pins into explicit terminal groups", "Electrical", [c(6, 12, 2), c(18, 6, 2), c(18, 12, 2), c(18, 18, 2), p("M8 12h4l4-6M12 12h4M12 12l4 6")]);
export const CrossProbeIcon = defineIcon("CrossProbeIcon", "Bidirectional schematic, PCB, 3D, and plot cross-probe", "Results", [r(3, 5, 7, 14, 1), r(14, 5, 7, 14, 1), p("M10 10h4M12.5 8l2 2-2 2M14 14h-4M11.5 12l-2 2 2 2")]);
export const StudioLightingIcon = defineIcon("StudioLightingIcon", "Studio lighting and environment preset", "Viewport", [c(12, 12, 4.5), p("M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1")]);
export const OitTransparencyIcon = defineIcon("OitTransparencyIcon", "Order-independent multi-layer transparency", "Viewport", [r(4, 4, 11, 11, 1.5), ["rect", { x: 9, y: 9, width: 11, height: 11, rx: 1.5, fill: "currentColor", fillOpacity: .2 }], p("M9 15h6M15 9v6")]);
export const VectorGlyphIcon = defineIcon("VectorGlyphIcon", "Instanced 3D velocity or current vector arrows", "Results", [p("M3 8h9M9 5l3 3-3 3M6 16h12M15 13l3 3-3 3M16 7h4M18 5l2 2-2 2")]);
export const MeshCutCellIcon = defineIcon("MeshCutCellIcon", "Cut-cell octree mesh quality overlay", "Geometry", [r(3, 3, 18, 18, 1), p("M12 3v18M3 12h18M12 7.5h9M16.5 3v9M4 19L19 4")]);
export const StreamlinesIcon = defineIcon("StreamlinesIcon", "3D airflow streamlines seeded from inlets and fans", "Thermal", [p("M3 6c5 0 6 4 11 4h7M18 7l3 3-3 3M3 13c4 0 5 5 11 5h7M3 18c2 0 4-1 6-2")]);
export const SankeyFlowIcon = defineIcon("SankeyFlowIcon", "Power and loss energy-balance Sankey flow", "Results", [p("M3 5h3c5 0 5 6 10 6h5M3 11h3c4 0 4 2 10 2h5M3 18h3c4 0 5-3 10-3h5M3 4v16M21 9v8")]);
export const TransientPlayIcon = defineIcon("TransientPlayIcon", "Play or scrub transient simulation frames", "Results", [c(12, 12, 9), p("M10 8.5l6 3.5-6 3.5z"), p("M12 3v2M19.8 7.5l-1.7 1")]);
export const IsolateSelectedIcon = defineIcon("IsolateSelectedIcon", "Isolate selected net, part, or board occurrence", "Viewport", [p("M7 3H3v4M17 3h4v4M3 17v4h4M21 17v4h-4"), c(12, 12, 3.2), p("M12 7v1.8M12 15.2V17M7 12h1.8M15.2 12H17")]);

// Refined replacements resolving panelIcons.ts duplicates and weak mappings.
export const EvPowertrainIcon = defineIcon("EvPowertrainIcon", "EV powertrain and traction bus toolbox", "Electrical", [p("M4 14l2-5h11l3 5v4H4z"), c(8, 18, 2), c(16, 18, 2), p("M12 10l-1.5 2.5h2L11 15")]);
export const BatteryStudyIcon = defineIcon("BatteryStudyIcon", "Board battery-life and runtime study", "Electrical", [r(3, 6, 15, 12, 2), p("M18 10h2v4h-2M7 10v4M10.5 10v4M14 10v4"), p("M7 3h7")]);
export const LiveRfArrayIcon = defineIcon("LiveRfArrayIcon", "Live RF phased-array stream workbench", "RF / SI", [c(6, 18, 1.5), c(12, 18, 1.5), c(18, 18, 1.5), p("M6 16.5V12M12 16.5V12M18 16.5V12M4 9a11 11 0 0 1 16 0M7 11.5a7 7 0 0 1 10 0")]);
export const InspectorPanelIcon = defineIcon("InspectorPanelIcon", "Right-side analysis and selection inspector", "Navigation", [r(3, 3, 18, 18, 2), p("M14 3v18M16.5 8h2.5M16.5 12h2.5M16.5 16h2"), p("M7 9l4 3-2.2.8L8 15z")]);
export const ProtocolSuiteIcon = defineIcon("ProtocolSuiteIcon", "High-speed SI protocol compliance workspace", "RF / SI", [p("M3 7h18M3 17h18M5 12h3l2-3 4 6 2-3h3"), c(6, 7, 1), c(18, 17, 1)]);
export const ExternalEngineIcon = defineIcon("ExternalEngineIcon", "Connected external solver engine hub", "Application", [c(12, 12, 3), c(5, 6, 2), c(19, 6, 2), c(12, 20, 2), p("M7 7l3 3M17 7l-3 3M12 15v3")]);
export const EmergeExamplesIcon = defineIcon("EmergeExamplesIcon", "EMerge antenna and RF example library", "RF / SI", [r(3, 4, 18, 16, 2), p("M7 16V9l5 4 5-4v7"), c(12, 8, 1.2)]);
export const EmSetupIcon = defineIcon("EmSetupIcon", "Electromagnetic solver port and domain setup", "RF / SI", [r(4, 4, 16, 16, 2), p("M8 15a4 4 0 0 1 8 0M10 15a2 2 0 0 1 4 0M12 8v3"), c(12, 16, .8)]);
export const FieldContourIcon = defineIcon("FieldContourIcon", "Electromagnetic field contour and pattern manager", "Results", [r(3, 3, 18, 18, 2), p("M6 16c1-6 4-9 9-9M8 18c1-4 3-6 7-6M11 18c.5-2 1.8-3 4-3")]);
export const RailAssistantIcon = defineIcon("RailAssistantIcon", "Guided PI rail setup assistant", "Electrical", [p("M4 8h10M4 16h16M14 5l3 3-3 3"), c(18, 8, 2), p("M7 16v-4M12 16v-2")]);
export const AboutSpikeIcon = defineIcon("AboutSpikeIcon", "About SPIKE application information", "Application", [p("M12 2l8.5 5v10L12 22l-8.5-5V7z"), p("M12 11v6M12 8h.01")]);
export const MultiBoardStackIcon = defineIcon("MultiBoardStackIcon", "Multi-board layers, nets, and connector manager", "Geometry", [p("M3 7l9-4 9 4-9 4zM3 12l9 4 9-4M3 17l9 4 9-4"), p("M12 11v10")]);
export const Keyboard = defineIcon("Keyboard", "Keyboard shortcuts and command bindings", "Application", [r(2, 5, 20, 14, 2), p("M6 9h.01M10 9h.01M14 9h.01M18 9h.01M6 12.5h.01M10 12.5h.01M14 12.5h.01M18 12.5h.01M7 16h10")]);
export const Puzzle = defineIcon("Puzzle", "Extensions and modular solver plugins", "Application", [p("M9 3h6v3a2 2 0 1 0 0 4v3h-3a2 2 0 1 0-4 0H5v-3a2 2 0 1 1 0-4V6h4z")]);

export const PowerIntegrityIcon = BatteryCharging;
export const SignalIntegrityIcon = ChartSpline;
export const ThermalAnalysisIcon = ThermometerSun;
export const RFFieldIcon = RadioTower;
export const MCADAssemblyIcon = Boxes;
export const BoardIcon = CircuitBoard;
export const PortIcon = Plug;
export const MeshIcon = Grid3X3;
export const ProbeIcon = Crosshair;
export const MaterialIcon = Layers3;
export const PlotIcon = ChartScatter;
export const TableIcon = TableProperties;
export const ReportIcon = FileChartColumn;
export const PythonIcon = SquareTerminal;

// Existing consumers share the canonical action geometry as they migrate to
// semantic names. Aliases intentionally do not duplicate gallery entries.
export const Orbit = OrbitViewIcon;
export const Hand = PanViewIcon;
export const Focus = FitViewIcon;
export const MousePointer2 = SelectToolIcon;
export const AlertTriangle = WarningStatusIcon;
export const CircleCheck = ReadyStatusIcon;
export const CheckCircle2 = ReadyStatusIcon;
export const CircleX = ErrorStatusIcon;
export const XCircle = ErrorStatusIcon;
export const Clock = PendingStatusIcon;

export const workbenchIconInventory: readonly WorkbenchIconMeta[] = inventory;
