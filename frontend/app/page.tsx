"use client";

import { useMemo, useRef, useState } from "react";
import { Header } from "@/components/Header";
import { IntakePanel } from "@/components/IntakePanel";
import { TracePanel, type TraceStatus } from "@/components/TracePanel";
import { DispositionCard, type ChunkInfo } from "@/components/DispositionCard";
import { streamTriage } from "@/lib/api";
import type { Disposition, ReasoningStep, TriageRequest } from "@/lib/types";

export default function Home() {
  const [steps, setSteps] = useState<ReasoningStep[]>([]);
  const [disposition, setDisposition] = useState<Disposition | null>(null);
  const [status, setStatus] = useState<TraceStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  // chunk_id -> {source, text} from guideline_retrieve observations, so the
  // disposition's citations can expand to the actual retrieved passage.
  const chunkText = useMemo(() => {
    const map: Record<string, ChunkInfo> = {};
    for (const step of steps) {
      if (step.step_type === "observe" && step.tool_name === "guideline_retrieve") {
        const result = step.tool_result as {
          chunks?: { source: string; chunk_id: string; text: string }[];
        };
        for (const c of result?.chunks ?? []) {
          map[c.chunk_id] = { source: c.source, text: c.text };
        }
      }
    }
    return map;
  }, [steps]);

  const runTriage = (req: TriageRequest) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setSteps([]);
    setDisposition(null);
    setError(null);
    setStatus("running");

    streamTriage(
      req,
      {
        onStep: (step) => setSteps((prev) => [...prev, step]),
        onDisposition: (d) => setDisposition(d),
        onError: (msg) => {
          setError(msg);
          setStatus("error");
        },
      },
      controller.signal,
    ).then(() => setStatus((s) => (s === "error" ? "error" : "done")));
  };

  const running = status === "running";

  return (
    <div className="flex min-h-[100dvh] flex-col lg:h-[100dvh] lg:min-h-0 lg:overflow-hidden">
      <Header />

      <main className="mx-auto flex w-full max-w-[1410px] min-h-0 flex-1 flex-col gap-4 px-4 pb-5 sm:px-6 sm:pb-6 mt-3">
        <div className="panel-grid grid min-h-0 flex-1 grid-cols-1 gap-4 sm:gap-5 lg:grid-cols-[minmax(300px,360px)_minmax(0,1fr)_minmax(340px,400px)]">
          <IntakePanel onSubmit={runTriage} running={running} />
          <TracePanel steps={steps} status={status} error={error} />
          <DispositionCard disposition={disposition} chunkText={chunkText} />
        </div>

        <p className="px-2 text-2xs leading-relaxed text-ink-3">
          Decision support only. Every clinical claim traces to a deterministic tool result or a
          retrieved guideline. Research and education artifact, not a substitute for clinical
          judgment.
        </p>
      </main>
    </div>
  );
}
