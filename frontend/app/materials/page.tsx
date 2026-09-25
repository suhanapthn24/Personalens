"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { DocumentSummary } from "@/types";
import { AlertTriangle, CheckCircle2, FileText, FileUp, Library, Loader2 } from "lucide-react";

const COURSE_ID = "ml101";
const USER_ID = "demo_user";

const STATUS_STYLE: Record<string, string> = {
  processed: "badge-success",
  processing: "badge-primary",
  uploaded: "badge-neutral",
  failed: "badge-danger",
};

function LibrarySkeleton() {
  return (
    <div className="space-y-2">
      {Array.from({ length: 3 }).map((_, i) => (
        <div key={i} className="card flex items-center gap-3">
          <div className="skeleton w-9 h-9 rounded-lg shrink-0" />
          <div className="flex-1 space-y-2">
            <div className="skeleton h-4 w-1/3" />
            <div className="skeleton h-3 w-1/2" />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function MaterialsPage() {
  const [docs, setDocs] = useState<DocumentSummary[] | null>(null);
  const [docsError, setDocsError] = useState<string | null>(null);
  const [status, setStatus] = useState<"idle" | "uploading" | "done" | "error">("idle");
  const [result, setResult] = useState<{ chunk_count: number; concept_count: number; filename: string } | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  const refreshDocs = useCallback(() => {
    api.listDocuments(COURSE_ID).then(setDocs).catch((e) => setDocsError(e.message));
  }, []);

  useEffect(() => {
    refreshDocs();
  }, [refreshDocs]);

  async function handleFile(file: File) {
    setStatus("uploading");
    setUploadError(null);
    try {
      const res = await api.uploadDocument(COURSE_ID, USER_ID, file);
      setResult(res);
      setStatus("done");
      refreshDocs();
    } catch (e) {
      setUploadError((e as Error).message);
      setStatus("error");
    }
  }

  return (
    <div className="max-w-2xl">
      <div className="mb-6 flex items-center gap-3">
        <div className="flex items-center justify-center w-11 h-11 rounded-xl bg-primary/10 text-primary shrink-0">
          <Library size={22} />
        </div>
        <div>
          <h1 className="text-2xl font-semibold text-foreground">Course Materials</h1>
          <p className="text-muted-foreground mt-1 text-sm">
            PDF, PPTX, DOCX, or TXT. PersonaLens extracts text, chunks it, embeds it into vector
            memory, and extracts concepts into the knowledge graph. Everything below survives a
            backend restart.
          </p>
        </div>
      </div>

      <label
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
        }}
        className={`card flex flex-col items-center justify-center gap-2 border-2 border-dashed py-10 cursor-pointer transition-colors ${
          dragging ? "border-primary bg-primary/5" : "border-border hover:border-primary/50"
        }`}
      >
        {status === "uploading" ? (
          <Loader2 size={26} className="text-primary animate-spin" />
        ) : (
          <FileUp size={26} className="text-muted-foreground" />
        )}
        <span className="text-foreground font-medium">
          {status === "uploading" ? "Processing…" : "Click or drag a file here"}
        </span>
        <span className="text-xs text-muted-foreground">.pdf .pptx .docx .txt .md</span>
        <input
          type="file"
          accept=".pdf,.pptx,.docx,.txt,.md"
          className="hidden"
          disabled={status === "uploading"}
          onChange={(e) => e.target.files && handleFile(e.target.files[0])}
        />
      </label>

      {status === "error" && (
        <div className="alert mt-4">
          <AlertTriangle size={18} className="shrink-0 mt-0.5" />
          <span>{uploadError}</span>
        </div>
      )}

      {status === "done" && result && (
        <div className="card mt-4 !border-success/30 !bg-success/5">
          <div className="flex items-start gap-3">
            <CheckCircle2 size={20} className="text-success shrink-0 mt-0.5" />
            <div>
              <p className="font-medium text-foreground mb-1">{result.filename} processed successfully.</p>
              <p className="text-sm text-muted-foreground">
                {result.chunk_count} chunks embedded · {result.concept_count} new concepts extracted
              </p>
            </div>
          </div>
        </div>
      )}

      <h2 className="text-sm font-medium text-muted-foreground mt-8 mb-3">Already uploaded</h2>

      {docsError && (
        <div className="alert mb-4">
          <AlertTriangle size={18} className="shrink-0 mt-0.5" />
          <span>Could not reach the backend at NEXT_PUBLIC_API_BASE_URL ({docsError}).</span>
        </div>
      )}

      {!docsError && docs === null && <LibrarySkeleton />}

      {docs && docs.length === 0 && (
        <div className="card text-muted-foreground">Nothing uploaded yet for this course.</div>
      )}

      <div className="space-y-2">
        {docs?.map((d) => (
          <div key={d.document_id} className="card flex items-center gap-3">
            <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-muted text-muted-foreground shrink-0">
              <FileText size={18} />
            </div>
            <div className="flex-1 min-w-0">
              <div className="font-medium text-foreground truncate">{d.filename}</div>
              <div className="text-xs text-muted-foreground mt-0.5">
                {d.chunk_count} chunk{d.chunk_count === 1 ? "" : "s"} embedded
                {d.uploaded_at && ` · uploaded ${new Date(d.uploaded_at).toLocaleString()}`}
              </div>
            </div>
            <span className={`badge shrink-0 ${STATUS_STYLE[d.status] || "badge-neutral"}`}>{d.status}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
