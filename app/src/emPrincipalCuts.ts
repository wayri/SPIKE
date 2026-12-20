// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/** Presentation-only principal cuts: select saved samples, never resample angles. */
export type PrincipalCut = { label: string; anglesDeg: number[]; relativeDb: number[] };
export function savedPrincipalCuts(raw: unknown): PrincipalCut[] {
  if (!raw || typeof raw !== "object") return [];
  const p = raw as Record<string, unknown>;
  const theta = p.theta_deg, phi = p.phi_deg, db = p.relative_amplitude_db;
  const grid = (v: unknown): v is number[] => Array.isArray(v) && v.every((n, i) => typeof n === "number" && Number.isFinite(n) && (i === 0 || n > v[i - 1]));
  if (!grid(theta) || !grid(phi) || theta.length < 3 || theta[0] !== 0 || theta[theta.length - 1] !== 180
    || !Array.isArray(db) || db.length !== theta.length * phi.length || db.length > 100000
    || !db.every(v => typeof v === "number" && Number.isFinite(v))) return [];
  return [0, 90].flatMap(base => {
    const a = phi.indexOf(base), b = phi.indexOf(base + 180);
    if (a < 0 || b < 0) return [];
    const indices = theta.map((_, i) => i * phi.length + a);
    const anglesDeg = [...theta];
    for (let i = theta.length - 2; i >= 0; i--) { anglesDeg.push(360 - theta[i]); indices.push(i * phi.length + b); }
    return [{ label: `φ = ${base}° / ${base + 180}°`, anglesDeg, relativeDb: indices.map(i => db[i] as number) }];
  });
}
