// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import {
  PanelActivityIcon,
  PanelInspectIcon,
  PanelResultsIcon,
  PanelSetupIcon,
  PanelTreeIcon,
  type LucideIcon,
} from "../icons";
import type { RightPanelTab } from "../commandRegistry";
import "../buttonStandard.css";
import "./RightPanelTabRail.css";

export type RightPanelTabSpec = {
  id: RightPanelTab;
  label: string;
  title: string;
  icon: LucideIcon;
  badge?: number;
};

export const RIGHT_PANEL_TAB_SPECS: readonly RightPanelTabSpec[] = [
  { id: "tree", label: "Tree", title: "Scene tree, layers, stackup, and studies", icon: PanelTreeIcon },
  { id: "inspect", label: "Inspect", title: "Selection inspector, nets, and pin groups", icon: PanelInspectIcon },
  { id: "setup", label: "Setup", title: "Study setup, profiles, BCs, mesh, and solver", icon: PanelSetupIcon },
  { id: "results", label: "Results", title: "Field overlays, plots, and comparison", icon: PanelResultsIcon },
  { id: "activity", label: "Activity", title: "Issues, probes, console, and notifications", icon: PanelActivityIcon },
];

export function nextRightPanelTab(current: RightPanelTab, key: string): RightPanelTab | null {
  const index = RIGHT_PANEL_TAB_SPECS.findIndex(item => item.id === current);
  if (index < 0) return null;
  if (key === "ArrowDown") return RIGHT_PANEL_TAB_SPECS[(index + 1) % RIGHT_PANEL_TAB_SPECS.length].id;
  if (key === "ArrowUp") return RIGHT_PANEL_TAB_SPECS[(index - 1 + RIGHT_PANEL_TAB_SPECS.length) % RIGHT_PANEL_TAB_SPECS.length].id;
  if (key === "Home") return RIGHT_PANEL_TAB_SPECS[0].id;
  if (key === "End") return RIGHT_PANEL_TAB_SPECS[RIGHT_PANEL_TAB_SPECS.length - 1].id;
  return null;
}

type Props = {
  activeTab: RightPanelTab | null;
  panelOpen: boolean;
  badges?: Partial<Record<RightPanelTab, number>>;
  onSelect: (tab: RightPanelTab) => void;
};

export default function RightPanelTabRail({ activeTab, panelOpen, badges, onSelect }: Props) {
  const focusTab = activeTab ?? "tree";
  return <nav className="right-panel-tab-rail" role="tablist" aria-orientation="vertical" aria-label="Right panel tabs">
    {RIGHT_PANEL_TAB_SPECS.map(spec => {
      const Icon = spec.icon;
      const selected = panelOpen && activeTab === spec.id;
      const count = badges?.[spec.id] ?? 0;
      return <button
        key={spec.id}
        id={`right-rail-tab-${spec.id}`}
        type="button"
        role="tab"
        aria-selected={selected}
        aria-label={count > 0 ? `${spec.label} (${count})` : spec.label}
        aria-controls="simulation-workspace"
        tabIndex={focusTab === spec.id ? 0 : -1}
        title={spec.title}
        className={`right-panel-tab-btn${selected ? " is-active" : ""}`}
        onClick={() => onSelect(spec.id)}
        onKeyDown={event => {
          const next = nextRightPanelTab(spec.id, event.key);
          if (!next) return;
          event.preventDefault();
          onSelect(next);
          document.getElementById(`right-rail-tab-${next}`)?.focus();
        }}
      >
        <Icon size={17} aria-hidden="true" />
        <span className="right-panel-tab-label">{spec.label}</span>
        {count > 0 && <em className="right-panel-tab-badge">{count > 99 ? "99+" : count}</em>}
      </button>;
    })}
  </nav>;
}
