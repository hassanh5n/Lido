import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, Globe, Loader2, Sparkles, Workflow } from "lucide-react";
import { SAMPLE_PRESETS } from "../config";

const LOADING_STAGES = [
  "Fetching homepage & service pages...",
  "Extracting treatments, pricing & hours...",
  "Wiring n8n booking webhook...",
];

interface UrlEntryProps {
  url: string;
  onUrlChange: (url: string) => void;
  onSubmit: (url: string) => void;
  isLoading: boolean;
  error: string | null;
}

export function UrlEntry({
  url,
  onUrlChange,
  onSubmit,
  isLoading,
  error,
}: UrlEntryProps) {
  const [stageIndex, setStageIndex] = useState(0);

  useEffect(() => {
    if (!isLoading) {
      setStageIndex(0);
      return;
    }

    const interval = window.setInterval(() => {
      setStageIndex((prev) => (prev + 1) % LOADING_STAGES.length);
    }, 2000);

    return () => window.clearInterval(interval);
  }, [isLoading]);

  const handleFormSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!url.trim() || isLoading) return;
    onSubmit(url.trim());
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <header className="bg-slate-900 text-white border-b border-slate-800">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-emerald-500/15 border border-emerald-400/30 flex items-center justify-center">
              <Workflow className="h-4 w-4 text-emerald-400" />
            </div>
            <span className="font-semibold tracking-tight text-sm sm:text-base">
              AI Receptionist Sandbox
            </span>
          </div>
          <span className="text-xs font-mono text-slate-400 bg-slate-800/80 border border-slate-700 px-2.5 py-1 rounded-full">
            FastAPI + n8n Live Pipeline
          </span>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="w-full max-w-2xl">
          <div className="text-center mb-8">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium mb-4">
              <Sparkles className="h-3.5 w-3.5" />
              Trained-on-Their-Site Live Demo
            </div>
            <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-slate-900 mb-3">
              Test an AI Receptionist Trained on Your Website
            </h1>
            <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
              Paste your clinic, salon, or studio URL. In ~8 seconds, chat with an AI booking agent wired live to an n8n calendar workflow.
            </p>
          </div>

          <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 sm:p-6">
            <form onSubmit={handleFormSubmit} className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Globe className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={url}
                  onChange={(e) => onUrlChange(e.target.value)}
                  placeholder="https://yourclinic.co.uk"
                  disabled={isLoading}
                  aria-label="Business website URL"
                  className="w-full pl-10 pr-4 py-3 rounded-xl border border-slate-300 bg-white text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-900 focus:border-slate-900 disabled:bg-slate-100 disabled:text-slate-500 text-sm sm:text-base"
                />
              </div>
              <button
                type="submit"
                disabled={isLoading || !url.trim()}
                className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-slate-900 text-white font-medium text-sm sm:text-base hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-900 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors whitespace-nowrap"
              >
                {isLoading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Building...
                  </>
                ) : (
                  <>
                    Build Live Demo
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
            </form>

            {isLoading && (
              <div className="mt-4 flex items-center gap-3 px-4 py-3 rounded-xl bg-slate-900 text-slate-100 text-sm">
                <Loader2 className="h-4 w-4 text-emerald-400 animate-spin shrink-0" />
                <span className="font-mono text-xs sm:text-sm">
                  {LOADING_STAGES[stageIndex]}
                </span>
              </div>
            )}

            {error && !isLoading && (
              <div
                role="alert"
                className="mt-4 px-4 py-3 rounded-xl bg-red-50 border border-red-200 text-red-800 text-sm"
              >
                {error}
              </div>
            )}

            <div className="mt-5 pt-4 border-t border-slate-100">
              <p className="text-xs font-medium text-slate-500 uppercase tracking-wider mb-2.5">
                Or try a sample preset
              </p>
              <div className="flex flex-wrap gap-2">
                {SAMPLE_PRESETS.map((preset) => (
                  <button
                    key={preset.url}
                    type="button"
                    disabled={isLoading}
                    onClick={() => {
                      onUrlChange(preset.url);
                      onSubmit(preset.url);
                    }}
                    className="px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 hover:border-slate-300 text-slate-700 text-xs font-medium transition-colors disabled:opacity-50"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
