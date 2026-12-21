// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/// <reference types="vite/client" />
import { ArrowLeft, ArrowRight, BookOpen, Bookmark, Copy, Search, X } from "./icons";
import { Children, isValidElement, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { APP_VERSION } from "./appVersion";
import { helpTopics } from "./HelpTopics";
import HelpMarkdown, { CopyCode } from "./HelpMarkdown";
import { helpSlug, searchHelp, type HelpTopic } from "./helpModel";
import { usePanelPresentation } from "./panelPresentation";
import reference from "./helpReference.generated.json";
import controls from "./helpControls.generated.json";
import "./helpCenter.css";

const documents = import.meta.glob([
  "../../docs/WORKBENCH_HANDBOOK.md", "../../docs/USER_TASK_SEQUENCES.md",
  "../../docs/HELP_FAQ.md", "../../docs/CLI.md", "../../docs/CLI_WORKFLOW.md",
  "../../docs/ERROR_CODE_CATALOG.md", "../../docs/THERMAL_USER_GUIDE.md",
  "../../docs/SI_USER_GUIDE.md", "../../docs/ESP32_QUICKSTART.md",
  "../../docs/SIMULATION_STUDIES.md", "../../docs/LOCAL_LLM_MCP.md",
  "../../docs/ODB_AND_HARNESS_EXTENSIONS.md", "../../docs/MCAD_EXPORT.md",
  "../../docs/RESULT_VISUALIZATION_AND_LIMITS.md", "../../docs/SOLVER_STATUS.md",
  "../../docs/EMI_WORKFLOW.md", "../../docs/THERMAL_WORKFLOW.md",
  "../../docs/SI_WORKFLOW.md", "../../docs/PI_PATH_ANALYSIS.md",
  "../../docs/EXTERNAL_ENGINE_INTEROPERABILITY.md", "../../docs/PROJECT_FORMAT.md",
  "../../docs/PYTHON_WORKSPACE.md", "../../docs/WAYRICAD_QUICK_SUITE_CAPABILITY_MATRIX.md",
  "../../docs/SOLVER_MATHEMATICS.md", "../../docs/SOLVER_HANDBOOK.md",
  "../../docs/SOLVER_REFERENCES.md", "../../docs/MESHING_ENGINE.md",
  "../../docs/UI_QUICKSTART.md", "../../docs/UI_NAVIGATION.md", "../../docs/ANALYSIS_GALLERY.md",
  "../../docs/FIELD_VISUALIZATION.md", "../../docs/BLENDER_RENDER_PLAN.md", "../../docs/PART_LIMITS.md",
  "../../docs/SOLVER_SUITE.md", "../../docs/SOLVER_BLOCKS.md", "../../docs/SOLVER_MANAGER.md",
  "../../docs/COMMAND_ACCESS.md", "../../docs/INTERFACE_LAYOUTS.md",
  "../../docs/RESULT_SCREENSHOTS.md", "../../docs/COSIMULATION_DIGITAL_TWIN.md",
  "../../docs/EMERGE_ANTENNA_WALKTHROUGH.md", "../../docs/VIRTUAL_EMI_EMERGE_TUTORIAL.md",
  "../../docs/MULTIBOARD_HARNESS_ASSEMBLIES.md", "../../docs/MULTIBOARD_COUPLED_ANALYSIS.md",
  "../../examples/README.md", "../../examples/analysis_gallery/README.md",
  "../../antigravity-plugin/spike/README.md",
], { eager: true, query: "?raw", import: "default" }) as Record<string, string>;
const rootDocuments = import.meta.glob(["../../TROUBLESHOOTING.md", "../../QUICK_REFERENCE.md"], { eager: true, query: "?raw", import: "default" }) as Record<string, string>;

function plain(node: ReactNode): string {
  return Children.toArray(node).map(child => isValidElement<{ children?: ReactNode }>(child) ? plain(child.props.children) : typeof child === "string" || typeof child === "number" ? String(child) : "").join(" ");
}
const categoryFor = (path: string) => /WORKBENCH_HANDBOOK|USER_TASK|HELP_FAQ|ESP32_QUICKSTART/.test(path) ? "Workflows & FAQ" : /CLI/.test(path) ? "CLI" : /ERROR|TROUBLESHOOT/.test(path) ? "Diagnostics" : /antigravity-plugin/.test(path) ? "CLI & MCP" : "Reference library";
const controlGroups = Array.from(new Set(controls.map(control => control.file)));
const humanName = (file: string) => file.replace(/\.tsx$/, "").replace(/([a-z])([A-Z])/g, "$1 $2");
const errorTopic = (code: string) => `diagnostic:${code}`;
const categories = ["All", "Start here", "Workflows & FAQ", "Controls", "CLI", "CLI & MCP", "Diagnostics", "Reference library", "Evidence", "Bookmarks"];
const screenshots = [
  { file: "v055/spike-v055-viewport.png", title: "SPIKE v0.5.5 3D board viewport", caption: "Live browser capture against SPIKE v0.5.5 dist after importing examples/esp32/source/iot-esp-eth-ind.kicad_pcb. Shows the Clean header, floating ViewportHudPill, and 3D board geometry with stand-in component bodies (no solver executed).", source: "v0.5.5 capture (commit 69405ff7)" },
  { file: "v055/spike-v055-universal-search.png", title: "Universal search (Ctrl+K)", caption: "Live Ctrl+K search overlay in SPIKE v0.5.5 filtering PI workspaces, setup actions, and project files without executing a solve.", source: "v0.5.5 capture (commit 69405ff7)" },
  { file: "v055/spike-v055-select-search-crop.png", title: "SelectSearchLayer dropdown", caption: "Rounded option rows with uniform 1px borders and inset vertical category pills rendered with SelectSearchLayer.tsx and SelectSearchLayer.css (mounted in the desktop shell).", source: "v0.5.5 visual verification (2026-12-20)" },
  { file: "v055/spike-v055-multiboard-autolink.png", title: "Multi-board Auto-Link proposals", caption: "Live Vite render of AssemblyConnectorLinks.tsx hydrated with unlinked connectors from examples/packages/mezzanine_power_si.spike: 94% match, Board-to-Board Mate, GND return check, and 10 normalized/exact pin pairs.", source: "v0.5.5 component capture" },
  { file: "v055/spike-v055-emerge-examples.png", title: "EMerge 3.0 example gallery", caption: "Live Vite render of EMergeExamples.tsx displaying retained radiation sphere, dielectric radome cuts, and complex near-field E/H plane plots from examples/emerge/gui_workflow/ (unvalidated physical models).", source: "v0.5.5 component capture" },
  { file: "v055/spike-workflow-demo.gif", title: "End-to-end v0.5.5 UI workflow animation", caption: "Nine-frame animated walkthrough sequenced from the real captures above: clean shell, ESP32 2D/3D import, orbit, menu, Ctrl+K search, SelectSearchLayer, Multi-board Auto-Link, and EMerge gallery. No fabricated solver fields.", source: "v0.5.5 animated capture" },
];

function ControlReference({ file }: { file: string }) {
  const items = controls.filter(control => control.file === file);
  const [query, setQuery] = useState("");
  const visible = items.filter(item => `${item.label} ${item.section} ${item.description} ${item.options.join(" ")}`.toLowerCase().includes(query.toLowerCase()));
  return <><p>Controls in {humanName(file)}. Labels and tooltips come from the current interface. Values and availability depend on the active project.</p><label className="help-local-search">Filter this reference<input value={query} onChange={event => setQuery(event.target.value)} placeholder="Button, field, menu or option" /></label><p>{visible.length} of {items.length} control locations</p>{visible.map(item => <section className="help-control" key={item.id}><h3>{item.label}</h3><span className="help-tag">{item.kind === "Tool" ? "Ribbon button" : item.kind === "MenuItem" ? "Menu command" : item.kind}{item.section ? ` · ${item.section}` : ""}</span>{item.description && <p>{item.description}</p>}{item.dynamic && <p>The label is supplied by the active item or configuration.</p>}{item.inputType && <p>Input type: <code>{item.inputType}</code></p>}{item.options.length > 0 && <p>Choices: {item.options.join(" · ")}</p>}{(item.min || item.max || item.step) && <p>Declared range: {item.min || "no fixed minimum"} to {item.max || "no fixed maximum"}; step {item.step || "default"}.</p>}{item.disabled && <p>Conditionally available. Check the selected object, input validation, active operation and runtime readiness.</p>}<details><summary>Source reference</summary><p><code>app/src/{item.file}:{item.line}</code></p>{item.disabled && <p>Availability expression: <code>{item.disabled}</code></p>}</details></section>)}</>;
}
function readSaved(key: string): string[] { try { const value: unknown = JSON.parse(localStorage.getItem(key) ?? "[]"); return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : []; } catch { return []; } }
function saveLocal(key: string, value: string[]) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* Nonessential preferences. */ } }
function Checklist() {
  const labels = ["Import and inspect source quality", "Review endpoints, returns and units", "Select a supported solver and model", "Pass preflight and inspect mesh", "Run and inspect status/convergence", "Inspect fields, probes and limits", "Save .spike v3 project and export evidence"];
  const [checked, setChecked] = useState<string[]>(() => readSaved("spike.help.checklist"));
  return <section className="help-checklist"><h2>Analysis checklist</h2><p>Your local progress marker; checking a box does not run or validate an analysis.</p>{labels.map(label => <label key={label}><input type="checkbox" checked={checked.includes(label)} onChange={() => { const next = checked.includes(label) ? checked.filter(value => value !== label) : [...checked, label]; setChecked(next); saveLocal("spike.help.checklist", next); }} />{label}</label>)}<small>{checked.length} / {labels.length} marked complete</small></section>;
}
function makeTopics(): HelpTopic[] {
  return [
    { id: "home", title: "Welcome to SPIKE Help", category: "Start here", keywords: "guide getting started v0.5.5 workflow handbook FAQ checklist", body: <><p className="help-lead">Find a workflow. Understand a control. Resolve a failure.</p><p>This offline guide covers SPIKE v{APP_VERSION}: built-in PI/SI/thermal/EMI solvers, opt-in <b>Gmsh 5.0.0</b>, <b>Elmer FEM</b>, <b>EMerge 3.0.10</b>, and <b>Optycal 0.2.0</b>, <b>multi-board Auto-Link</b>, native <code>.spike</code> v3 packages, CLI commands, and the <b>110-tool MCP server</b>.</p><div className="help-stats"><span><b>{controlGroups.length}</b> interface components</span><span><b>{controls.length}</b> control locations</span><span><b>{reference.commands.length}</b> CLI pages</span><span><b>{reference.errors.length}</b> diagnostics</span></div><p>Start with the <a href="#help/picture-guide" data-help-topic="picture-guide">v0.5.5 picture walkthrough</a>, <a href="#help/feature-coverage" data-help-topic="feature-coverage">feature coverage map</a>, <a href="#help/volume-engines" data-help-topic="volume-engines">Elmer FEM &amp; Gmsh 5.0.0</a>, <a href="#help/multi-board-graph" data-help-topic="multi-board-graph">Multi-board Auto-Link</a>, or <a href="#help/local-llm-mcp" data-help-topic="local-llm-mcp">CLI, MCP &amp; Antigravity plugin</a>.</p><Checklist /></> },
    ...helpTopics().filter(topic => topic.id !== "error-codes").map(topic => ({ ...topic, category: topic.id === "feature-coverage" || topic.id === "recorded-pic-dc" ? "Evidence" : "Start here" })),
    ...Object.entries({ ...documents, ...rootDocuments }).map(([path, markdown]) => ({ id: `doc:${path.replace(/^\.\.\/\.\.\//, "")}`, source: path.replace(/^\.\.\/\.\.\//, ""), title: markdown.match(/^#\s+(.+)$/m)?.[1] ?? path.split("/").pop()!, keywords: path, markdown, category: categoryFor(path) })),
    ...controlGroups.map(file => ({ id: `controls:${file}`, title: `${humanName(file)} controls`, keywords: controls.filter(item => item.file === file).map(item => `${item.label} ${item.description} ${item.section} ${item.options.join(" ")}`).join(" "), category: "Controls", body: <ControlReference key={file} file={file} /> })),
    ...reference.commands.map(command => ({ id: `cli:${command.command}`, title: command.command, keywords: `${command.summary} ${command.usage}`, category: "CLI", body: <><p>{command.summary}</p><p>Generated from the SPIKE CLI parser. Use <code>.\spike.cmd</code> in a Windows checkout in place of the executable name.</p><CopyCode text={command.usage} /><h2>Exit codes</h2><p>0 = success; 1 = usage/input error; 2 = analysis failure; 3 = validation failure; 4 = warning gate.</p></> })),
    ...reference.errors.map(entry => ({ id: errorTopic(entry.code), title: `${entry.code} · ${entry.title}`, keywords: `${entry.domain} ${entry.message} ${entry.action}`, category: "Diagnostics", body: <><span className="help-tag">{entry.domain} · classification {entry.classification}</span><h2>Meaning</h2><p>{entry.message}</p><h2>Resolution</h2><p>{entry.action}</p><div className="help-stats"><span>Recoverable <b>{entry.recoverable ? "Yes" : "No"}</b></span><span>Retryable <b>{entry.retryable ? "Yes, after the prescribed action" : "No"}</b></span></div><CopyCode text={entry.code} /></> })),
    { id: "evidence", title: "Screenshots and v0.5.5 captures", category: "Evidence", keywords: "screenshots captures v0.5.5 animation gif multiboard emerge", body: <><p>Offline captures from SPIKE v0.5.5 (commit <code>69405ff7</code>). Select any image to enlarge. Each caption discloses exactly what ran and what remains unvalidated.</p>{screenshots.map(item => <section key={item.file}><h2>{item.title}</h2><figure><button className="help-image-button" aria-label={`Enlarge ${item.title}`} onClick={event => { if (event.target === event.currentTarget) event.currentTarget.querySelector("img")?.click(); }}><img loading="lazy" src={`/help/${item.file}`} alt={item.title} /></button><figcaption>{item.caption}<br />Source: {item.source}</figcaption></figure></section>)}</> },
  ];
}

export default function HelpCenter({ onClose, diagnosticCode, context }: { onClose: () => void; diagnosticCode?: string; context?: string }) {
  const { ownerDocument, ownerWindow } = usePanelPresentation();
  const topics = useMemo(makeTopics, []);
  const initial = diagnosticCode && topics.some(topic => topic.id === errorTopic(diagnosticCode)) ? errorTopic(diagnosticCode) : "home";
  const [history, setHistory] = useState([initial]), [position, setPosition] = useState(0);
  const [query, setQuery] = useState(diagnosticCode && initial === "home" ? diagnosticCode : ""), [category, setCategory] = useState("All");
  const [bookmarks, setBookmarks] = useState(() => readSaved("spike.help.bookmarks"));
  const [limit, setLimit] = useState(80), [notice, setNotice] = useState("");
  const [lightbox, setLightbox] = useState<{ src: string; alt: string } | null>(null);
  const [toc, setToc] = useState<{ id: string; label: string }[]>([]);
  const modal = useRef<HTMLElement>(null), article = useRef<HTMLElement>(null), search = useRef<HTMLInputElement>(null), pendingAnchor = useRef("");
  const active = history[position], current = topics.find(topic => topic.id === active) ?? topics[0];
  const indexed = useMemo(() => topics.map(topic => ({ ...topic, text: `${topic.keywords} ${topic.markdown ?? plain(topic.body)}` })), [topics]);
  const filtered = useMemo(() => searchHelp(indexed.filter(topic => category === "All" || (category === "Bookmarks" ? bookmarks.includes(topic.id) : topic.category === category)), query), [indexed, category, bookmarks, query]);
  function scrollToAnchor(anchor: string) { const heading = Array.from(article.current?.querySelectorAll<HTMLElement>("[id]") ?? []).find(element => element.id === anchor); if (heading) heading.scrollIntoView({ block: "start" }); else article.current?.scrollTo({ top: 0 }); }
  function navigate(id: string, anchor = "") {
    if (!topics.some(topic => topic.id === id)) { setNotice("That help article is not included in this build."); return; }
    pendingAnchor.current = anchor; if (id === active) { scrollToAnchor(anchor); return; }
    setHistory(previous => [...previous.slice(0, position + 1), id]); setPosition(position + 1); setNotice("");
  }
  useEffect(() => {
    if (!diagnosticCode) return;
    const id = errorTopic(diagnosticCode);
    if (topics.some(topic => topic.id === id)) { setHistory([id]); setPosition(0); setQuery(""); }
    else { setQuery(diagnosticCode); setNotice(`No registered entry for ${diagnosticCode}. Preserve the exact event and verify app/worker versions.`); }
  }, [diagnosticCode, topics]);
  useEffect(() => { setLimit(80); }, [query, category]);
  useEffect(() => {
    const headings = Array.from(article.current?.querySelectorAll<HTMLElement>("h2, h3") ?? []);
    headings.forEach((heading, index) => { if (!heading.id) heading.id = `${helpSlug(heading.textContent ?? "section")}-${index}`; });
    setToc(headings.map(heading => ({ id: heading.id, label: heading.textContent ?? "" })));
    scrollToAnchor(pendingAnchor.current); pendingAnchor.current = "";
    article.current?.focus({ preventScroll: true });
  }, [active]);
  useEffect(() => { const previous = ownerDocument?.activeElement as HTMLElement | null; search.current?.focus(); return () => { if (previous?.isConnected) previous.focus(); }; }, [ownerDocument]);
  useEffect(() => {
    const doc = ownerDocument, view = ownerWindow; if (!doc || !view) return;
    const key = (event: KeyboardEvent) => {
      if (modal.current?.closest("[hidden]")) return;
      const embedded = Boolean(modal.current?.closest(".focus-tool-content"));
      if (embedded && !lightbox) {
        if (!modal.current?.contains(event.target as Node)) return;
        if (event.key === "F10" || event.altKey || ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k")) return;
      }
      event.stopImmediatePropagation();
      if (event.key === "Escape") { event.preventDefault(); if (lightbox) setLightbox(null); else onClose(); }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "f") { event.preventDefault(); search.current?.focus(); }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") event.preventDefault();
      if (event.key === "Tab" && (!embedded || lightbox)) {
        const scope = lightbox ? modal.current?.querySelector(".help-lightbox") : modal.current;
        const focusable = Array.from(scope?.querySelectorAll<HTMLElement>('button:not(:disabled), input, select, a[href], summary, [tabindex="0"]') ?? []).filter(element => element.getClientRects().length > 0);
        const first = focusable[0], last = focusable[focusable.length - 1];
        if (event.shiftKey && (doc.activeElement === first || !focusable.includes(doc.activeElement as HTMLElement))) { event.preventDefault(); last?.focus(); }
        else if (!event.shiftKey && (doc.activeElement === last || !focusable.includes(doc.activeElement as HTMLElement))) { event.preventDefault(); first?.focus(); }
      }
    };
    view.addEventListener("keydown", key, true); return () => view.removeEventListener("keydown", key, true);
  }, [ownerDocument, ownerWindow, onClose, lightbox]);
  const hasTopic = (id: string) => topics.some(topic => topic.id === id);
  const setSearch = (value: string) => { if (value.startsWith("help:")) { const [id, anchor = ""] = value.slice(5).split("#"); if (hasTopic(id)) { navigate(id, anchor); setQuery(""); return; } } setQuery(value); };
  return <div className="modal-shade help-shade" role="dialog" aria-modal="true" aria-label="SPIKE help and user guide"><section ref={modal} className="help-center help-browser">
    <header><div><BookOpen size={22} /><span><b>SPIKE Help</b><small>Offline guide · v{APP_VERSION}{context ? ` · ${context} workspace` : ""}</small></span></div><div className="help-header-actions"><button onClick={() => navigate("doc:docs/WORKBENCH_HANDBOOK.md")}>Workbench handbook</button><button type="button" className="spike-panel-close spike-control--icon" aria-label="Close help" title="Close help" onClick={onClose}><X size={15} /></button></div></header>
    <div className="help-layout"><aside className="help-sidebar"><label className="help-search"><Search size={17} /><input ref={search} aria-label="Search all help" value={query} onChange={event => setSearch(event.target.value)} placeholder="Search topics, buttons, errors…" /></label><select aria-label="Help category" value={category} onChange={event => setCategory(event.target.value)}>{categories.map(name => <option key={name}>{name}</option>)}</select><div className="help-result-count" role="status">{filtered.length} articles{query ? ` matching “${query}”` : ""}</div><nav aria-label="Help articles">{filtered.slice(0, limit).map(topic => <button key={topic.id} aria-current={active === topic.id ? "page" : undefined} className={active === topic.id ? "active" : ""} onClick={() => navigate(topic.id)}><small>{topic.category}</small><span>{topic.title}</span>{query && <em>{topic.text.slice(Math.max(0, topic.text.toLowerCase().indexOf(query.toLowerCase()) - 35), Math.max(0, topic.text.toLowerCase().indexOf(query.toLowerCase()) - 35) + 145)}</em>}</button>)}{!filtered.length && <p className="help-empty">No matching articles. Try fewer words or select All.</p>}{filtered.length > limit && <button onClick={() => setLimit(limit + 80)}>Show more articles ({filtered.length - limit} remaining)</button>}</nav></aside>
    <div className="help-reading"><div className="help-toolbar"><button aria-label="Back in help" disabled={position === 0} onClick={() => setPosition(position - 1)}><ArrowLeft size={16} /></button><button aria-label="Forward in help" disabled={position === history.length - 1} onClick={() => setPosition(position + 1)}><ArrowRight size={16} /></button><button onClick={() => navigate("home")}>Home</button><span>{current.category}</span><button aria-label={bookmarks.includes(active) ? "Remove bookmark" : "Bookmark article"} aria-pressed={bookmarks.includes(active)} onClick={() => { const next = bookmarks.includes(active) ? bookmarks.filter(id => id !== active) : [...bookmarks, active]; setBookmarks(next); saveLocal("spike.help.bookmarks", next); }}><Bookmark size={16} fill={bookmarks.includes(active) ? "currentColor" : "none"} /></button><button onClick={() => void navigator.clipboard.writeText(`help:${active}`).then(() => setNotice("Help link copied. Paste it into help search to open this article."), () => setNotice(`Copy this help address: help:${active}`))}><Copy size={14} /> Link</button><button onClick={() => ownerWindow?.print()}>Print</button></div>
    {notice && <div className="help-notice" role="status">{notice}</div>}
    <article key={active} ref={article} tabIndex={-1} onClick={event => { const target = event.target as Element | null; const element = target?.nodeType === 1 ? target : null; const link = element?.closest<HTMLAnchorElement>("a[data-help-topic]"); if (link?.dataset.helpTopic) { event.preventDefault(); navigate(link.dataset.helpTopic); return; } const image = element?.tagName === "IMG" ? element as HTMLImageElement : element?.closest("[data-help-image]")?.querySelector<HTMLImageElement>("img"); if (image) { event.preventDefault(); setLightbox({ src: image.src, alt: image.alt }); } }}><div className="help-eyebrow">SPIKE / {current.category}</div><h1>{current.title}</h1>{toc.length > 2 && <details className="help-toc"><summary>On this page · {toc.length} sections</summary>{toc.map(item => <button key={item.id} onClick={() => scrollToAnchor(item.id)}>{item.label}</button>)}</details>}{current.markdown ? <HelpMarkdown text={current.markdown} source={current.source ?? ""} navigate={navigate} hasTopic={hasTopic} /> : current.body}<div className="help-related"><h2>Continue learning</h2><button onClick={() => navigate("doc:docs/WORKBENCH_HANDBOOK.md")}>Workbench handbook</button><button onClick={() => navigate("doc:docs/HELP_FAQ.md")}>FAQ & recovery</button><button onClick={() => { setCategory("Controls"); setQuery(""); }}>Browse controls</button><button onClick={() => navigate("picture-guide")}>Picture walkthrough</button><button onClick={() => navigate("feature-coverage")}>Feature coverage & gaps</button><button onClick={() => navigate("evidence")}>Screenshots & results</button></div></article></div></div>
    <footer><span>Offline reference · Result validity and runtime diagnostics take precedence.</span><small>Ctrl+F search · Esc close</small></footer>
    {lightbox && <div className="help-lightbox" role="dialog" aria-label="Enlarged screenshot" aria-modal="true"><button autoFocus onClick={() => setLightbox(null)}><X size={18} /> Close image</button><img src={lightbox.src} alt={lightbox.alt} /><p>{lightbox.alt}</p></div>}
  </section></div>;
}
