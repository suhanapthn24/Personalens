"use client";
import { useState } from "react";
import { api } from "@/lib/api";

const COURSE_ID = "ml101";
const USER_ID = "demo_user";

export default function UploadPage() {
  const [status, setStatus] = useState<"idle" | "uploading" | "done" | "error">("idle");
  const [result, setResult] = useState<{ chunk_count: number; concept_count: number; filename: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleFile(file: File) {
    setStatus("uploading");
    setError(null);
    try {
      const res = await api.uploadDocument(COURSE_ID, USER_ID, file);
      setResult(res);
      setStatus("done");
    } catch (e) {
      setError((e as Error).message);
      setStatus("error");
    }
  }

  return (
    <div className="max-w-xl">
      <h1 className="text-2xl font-semibold mb-2">Upload Course Material</h1>
      <p className="text-slate-600 mb-6">PDF, PPTX, DOCX, or TXT. PersonaLens extracts text, chunks it, embeds it into vector memory, and extracts concepts into the knowledge graph.</p>

      <label className="card flex flex-col items-center justify-center border-2 border-dashed border-slate-300 py-10 cursor-pointer hover:border-blue-400 transition-colors">
        <span className="text-slate-600">Click or drag a file here</span>
        <input
          type="file"
          accept=".pdf,.pptx,.docx,.txt,.md"
          className="hidden"
          onChange={(e) => e.target.files && handleFile(e.target.files[0])}
        />
      </label>

      {status === "uploading" && <p className="mt-4 text-slate-500">Processing…</p>}
      {status === "error" && <div className="card border-red-200 bg-red-50 text-red-700 mt-4">{error}</div>}
      {status === "done" && result && (
        <div className="card mt-4">
          <p className="font-medium mb-1">{result.filename} processed successfully.</p>
          <p className="text-sm text-slate-600">
            {result.chunk_count} chunks embedded · {result.concept_count} new concepts extracted
          </p>
        </div>
      )}
    </div>
  );
}
