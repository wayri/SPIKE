// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
import { useEffect, useState } from "react";
import { FileArchive, FolderOpen } from "./icons";
import { BUNDLED_EXAMPLES, formatExampleSize, listBundledExamples, type BundledExampleMeta } from "./bundledExamples";
import "./bundledExamples.css";

export default function BundledExamplesPanel({
  onOpenExample,
  busyFile = null,
}: {
  onOpenExample: (fileName: string) => void | Promise<void>;
  busyFile?: string | null;
}) {
  const [examples, setExamples] = useState<BundledExampleMeta[]>(() => [...BUNDLED_EXAMPLES]);

  useEffect(() => {
    let active = true;
    void listBundledExamples().then(list => { if (active) setExamples(list); });
    return () => { active = false; };
  }, []);

  return (
    <section className="bundled-examples" aria-label="Base example .spike packages">
      <header className="bundled-examples-head">
        <div>
          <h3><FileArchive size={14} aria-hidden="true" /> Base example packages ({examples.length})</h3>
          <small>Verified v3 .spike bundles shipped with SPIKE — click any package to open immediately.</small>
        </div>
      </header>
      <div className="bundled-examples-grid">
        {examples.map(item => {
          const busy = busyFile === item.fileName;
          return (
            <div key={item.id} className="bundled-example-card">
              <div className="bundled-example-top">
                <b>{item.title}</b>
                <span className="bundled-example-badge">{item.domain}</span>
              </div>
              <p>{item.summary}</p>
              <div className="bundled-example-foot">
                <small>{item.fileName}{item.sizeBytes ? ` · ${formatExampleSize(item.sizeBytes)}` : ""}</small>
                <button
                  type="button"
                  className="spike-control--primary spike-control--compact"
                  disabled={Boolean(busyFile)}
                  onClick={() => void onOpenExample(item.fileName)}
                >
                  <FolderOpen size={12} aria-hidden="true" /> {busy ? "Opening…" : "Open"}
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
