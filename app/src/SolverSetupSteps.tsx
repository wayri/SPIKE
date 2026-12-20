// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import { useId, type KeyboardEvent, type ReactNode } from "react";
import "./SolverSetupSteps.css";

export type SolverSetupStep = { id: string; label: string; description: string; disabled?: boolean; optional?: boolean };

/** Navigation records editing position only. Solver admission remains with the existing run handlers. */
export default function SolverSetupSteps({ label, steps, current, onChange, includeOptional = true, onIncludeOptionalChange }: {
  label: string; steps: readonly SolverSetupStep[]; current: string; onChange: (id: string) => void;
  includeOptional?: boolean; onIncludeOptionalChange?: (include: boolean) => void;
}) {
  const descriptionId = useId();
  const visibleSteps = steps.filter(step => includeOptional || !step.optional || step.id === current);
  const index = visibleSteps.findIndex(step => step.id === current);
  const active = visibleSteps[index];
  const move = (target: SolverSetupStep | undefined) => { if (target && !target.disabled) onChange(target.id); };
  const navigate = (event: KeyboardEvent<HTMLButtonElement>, id: string) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const enabled = steps.filter(step => !step.disabled);
    const position = enabled.findIndex(step => step.id === id);
    const next = event.key === "Home" ? 0 : event.key === "End" ? enabled.length - 1
      : event.key === "ArrowLeft" ? Math.max(0, position - 1)
      : event.key === "ArrowRight" ? Math.min(enabled.length - 1, position + 1) : -1;
    if (position < 0 || next < 0) return;
    event.preventDefault();
    const target = enabled[next];
    move(target);
    const buttons = event.currentTarget.closest("ol")?.querySelectorAll<HTMLButtonElement>("button");
    Array.from(buttons ?? []).find(button => button.dataset.stepId === target.id)?.focus();
  };
  return <div className="solver-setup-steps">
    {onIncludeOptionalChange && steps.some(step => step.optional) && <label className="solver-step-options"><input type="checkbox" checked={includeOptional} onChange={event => onIncludeOptionalChange(event.target.checked)} />Include optional setup steps in Back / Next</label>}
    <nav aria-label={label}><ol>{steps.map((step, position) => <li key={step.id}>
      <button type="button" className={step.id === current ? "selected" : ""} aria-current={step.id === current ? "step" : undefined}
        aria-describedby={step.id === current ? descriptionId : undefined} disabled={step.disabled} onClick={() => move(step)} onKeyDown={event => navigate(event, step.id)} data-step-id={step.id} title={step.description}>
        <span className="solver-step-number" aria-hidden="true">{position + 1}</span><span>{step.label}{step.optional && <small className="solver-step-optional">Optional</small>}</span>
      </button>
    </li>)}</ol></nav>
    <p id={descriptionId} className="solver-step-description">{active?.description ?? "Choose a setup step."}</p>
    <div className="solver-step-navigation"><button type="button" disabled={index <= 0 || Boolean(visibleSteps[index - 1]?.disabled)} onClick={() => move(visibleSteps[index - 1])}>Back</button>
      <span>{index < 0 ? "Choose step" : `${!includeOptional && steps.some(step => step.optional) ? "Core route · " : ""}Step ${index + 1} of ${visibleSteps.length}`}</span>
      <button type="button" disabled={index < 0 || index >= visibleSteps.length - 1 || Boolean(visibleSteps[index + 1]?.disabled)} onClick={() => move(visibleSteps[index + 1])}>Next</button></div>
  </div>;
}

/** Keep editors mounted so drafts, file inputs and local control state survive navigation. */
export function SolverSetupPanel({ active, label, children }: { active: boolean; label: string; children: ReactNode }) {
  return <section className="solver-setup-panel" hidden={!active} aria-label={label}>{children}</section>;
}
