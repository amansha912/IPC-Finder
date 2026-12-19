'use client';

import React, { useState, useEffect } from 'react';
import { X, Terminal, Cpu, Database, Activity, Loader2 } from 'lucide-react';

interface InspectorPanelProps {
  requestId: string | null;
  onClose: () => void;
}

export default function InspectorPanel({ requestId, onClose }: InspectorPanelProps) {
  const [activeTab, setActiveTab] = useState<'prompt' | 'tokens' | 'cache' | 'logs'>('prompt');
  const [loading, setLoading] = useState(false);
  const [debugData, setDebugData] = useState<any>(null);
  const [error, setError] = useState('');

  const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

  useEffect(() => {
    if (!requestId) {
      setDebugData(null);
      setError('');
      return;
    }

    const fetchDebugData = async () => {
      setLoading(true);
      setError('');
      try {
        const token = localStorage.getItem('auth_token');
        const res = await fetch(`${apiUrl}/api/debug/${requestId}`, {
          method: 'GET',
          headers: token ? { 'Authorization': `Bearer ${token}` } : {},
          credentials: 'include',
        });
        if (!res.ok) {
          throw new Error('Failed to fetch debug logs for this message.');
        }
        const data = await res.json();
        setDebugData(data);
      } catch (err: any) {
        setError(err.message || 'An error occurred fetching logs.');
        setDebugData(null);
      } finally {
        setLoading(false);
      }
    };

    fetchDebugData();
  }, [requestId, apiUrl]);

  if (!requestId) {
    return (
      <div className="w-96 shrink-0 border-l border-warmgray-border bg-white flex flex-col items-center justify-center p-6 text-center text-warmgray">
        <Activity className="w-8 h-8 text-warmgray/40 mb-2 animate-pulse" />
        <p className="text-sm font-medium">Select a response to view pipeline diagnostics</p>
      </div>
    );
  }

  const tabClass = (tab: string) =>
    `flex-1 py-3 text-center border-b-2 font-medium transition-all text-xs ${
      activeTab === tab
        ? 'border-accent text-accent bg-accent/5'
        : 'border-transparent text-warmgray hover:text-charcoal'
    }`;

  return (
    <div className="w-96 shrink-0 border-l border-warmgray-border bg-white flex flex-col h-full text-charcoal font-sans relative">
      
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3.5 border-b border-warmgray-border bg-ivory">
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-accent" />
          <span className="text-sm font-semibold tracking-wide">Developer Inspector</span>
        </div>
        <button 
          onClick={onClose} 
          className="text-warmgray hover:text-charcoal p-1 rounded-md hover:bg-warmgray-light transition-colors"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-warmgray-border bg-ivory">
        <button onClick={() => setActiveTab('prompt')} className={tabClass('prompt')}>Prompt</button>
        <button onClick={() => setActiveTab('tokens')} className={tabClass('tokens')}>Tokens</button>
        <button onClick={() => setActiveTab('cache')} className={tabClass('cache')}>Cache</button>
        <button onClick={() => setActiveTab('logs')} className={tabClass('logs')}>Logs</button>
      </div>

      {/* Tab Contents */}
      <div className="flex-1 overflow-y-auto p-4">
        {loading ? (
          <div className="h-full flex items-center justify-center flex-col gap-2 text-warmgray text-sm">
            <Loader2 className="w-6 h-6 animate-spin text-accent" />
            <span>Loading diagnostics...</span>
          </div>
        ) : error ? (
          <div className="h-full flex items-center justify-center text-center p-4 text-muted_red text-xs">
            <p>{error}</p>
          </div>
        ) : !debugData ? (
          <div className="h-full flex items-center justify-center text-warmgray text-xs">
            No debug log entry captured for this request.
          </div>
        ) : (
          <>
            {/* Tab: Prompt */}
            {activeTab === 'prompt' && (
              <div className="space-y-4">
                <div>
                  <h3 className="text-xs font-semibold text-accent uppercase tracking-wider mb-2">SYSTEM_PROMPT</h3>
                  <pre className="bg-ivory p-3 rounded-lg border border-warmgray-border text-[11px] font-mono whitespace-pre-wrap leading-relaxed text-charcoal">
                    {debugData.system_prompt}
                  </pre>
                </div>
                <div>
                  <h3 className="text-xs font-semibold text-accent uppercase tracking-wider mb-2">USER_PROMPT</h3>
                  <pre className="bg-ivory p-3 rounded-lg border border-warmgray-border text-[11px] font-mono whitespace-pre-wrap leading-relaxed text-charcoal">
                    {debugData.user_prompt || "No user prompt was generated (fallback triggered)."}
                  </pre>
                </div>
              </div>
            )}

            {/* Tab: Tokens */}
            {activeTab === 'tokens' && (
              <div className="space-y-4">
                <h3 className="text-xs font-semibold text-warmgray uppercase tracking-wider">Token Cost Breakdown</h3>
                
                {/* Cost summary card */}
                <div className="bg-accent/10 border border-accent/20 p-4 rounded-lg flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <Cpu className="w-5 h-5 text-accent" />
                    <span className="text-xs text-charcoal font-medium">Estimated Cost</span>
                  </div>
                  <span className="text-base font-bold text-accent">
                    ${(
                      (debugData.token_usage?.rewrite?.cost || 0) +
                      (debugData.token_usage?.generate?.cost || 0) +
                      (debugData.token_usage?.embedding?.cost || 0)
                    ).toFixed(6)}
                  </span>
                </div>

                <div className="space-y-3">
                  {debugData.token_usage?.generate && (
                    <div className="bg-ivory border border-warmgray-border p-3.5 rounded-lg space-y-2">
                      <div className="flex justify-between items-center text-xs">
                        <span className="font-semibold text-charcoal">LLM Generation</span>
                        <span className="text-[10px] text-warmgray font-mono">{debugData.token_usage.generate.model}</span>
                      </div>
                      <div className="grid grid-cols-3 gap-2 text-center text-[10px] text-warmgray font-mono">
                        <div className="bg-white p-1.5 rounded border border-warmgray-border">
                          <div>Prompt</div>
                          <div className="text-charcoal font-semibold mt-0.5">{debugData.token_usage.generate.prompt_tokens}</div>
                        </div>
                        <div className="bg-white p-1.5 rounded border border-warmgray-border">
                          <div>Completion</div>
                          <div className="text-charcoal font-semibold mt-0.5">{debugData.token_usage.generate.completion_tokens}</div>
                        </div>
                        <div className="bg-white p-1.5 rounded border border-warmgray-border">
                          <div>Cost</div>
                          <div className="text-sage font-semibold mt-0.5">${debugData.token_usage.generate.cost.toFixed(5)}</div>
                        </div>
                      </div>
                    </div>
                  )}

                  {debugData.token_usage?.rewrite && (
                    <div className="bg-ivory border border-warmgray-border p-3.5 rounded-lg space-y-2">
                      <div className="flex justify-between items-center text-xs">
                        <span className="font-semibold text-charcoal">LLM Query Rewrite</span>
                        <span className="text-[10px] text-warmgray font-mono">{debugData.token_usage.rewrite.model}</span>
                      </div>
                      <div className="grid grid-cols-3 gap-2 text-center text-[10px] text-warmgray font-mono">
                        <div className="bg-white p-1.5 rounded border border-warmgray-border">
                          <div>Prompt</div>
                          <div className="text-charcoal font-semibold mt-0.5">{debugData.token_usage.rewrite.prompt_tokens}</div>
                        </div>
                        <div className="bg-white p-1.5 rounded border border-warmgray-border">
                          <div>Completion</div>
                          <div className="text-charcoal font-semibold mt-0.5">{debugData.token_usage.rewrite.completion_tokens}</div>
                        </div>
                        <div className="bg-white p-1.5 rounded border border-warmgray-border">
                          <div>Cost</div>
                          <div className="text-sage font-semibold mt-0.5">${debugData.token_usage.rewrite.cost.toFixed(5)}</div>
                        </div>
                      </div>
                    </div>
                  )}

                  {debugData.token_usage?.embedding && (
                    <div className="bg-ivory border border-warmgray-border p-3.5 rounded-lg space-y-2">
                      <div className="flex justify-between items-center text-xs">
                        <span className="font-semibold text-charcoal">Cohere Embedding</span>
                        <span className="text-[10px] text-warmgray font-mono">{debugData.token_usage.embedding.model}</span>
                      </div>
                      <div className="flex gap-2 text-center text-[10px] text-warmgray font-mono">
                        <div className="flex-1 bg-white p-1.5 rounded border border-warmgray-border">
                          <div>Prompt Tokens</div>
                          <div className="text-charcoal font-semibold mt-0.5">{debugData.token_usage.embedding.prompt_tokens}</div>
                        </div>
                        <div className="flex-1 bg-white p-1.5 rounded border border-warmgray-border">
                          <div>Cost</div>
                          <div className="text-sage font-semibold mt-0.5">${debugData.token_usage.embedding.cost.toFixed(6)}</div>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Tab: Cache */}
            {activeTab === 'cache' && (
              <div className="space-y-4">
                <h3 className="text-xs font-semibold text-warmgray uppercase tracking-wider mb-3">Cache Performance</h3>
                
                <div className="space-y-3">
                  <div className="bg-ivory border border-warmgray-border p-4 rounded-lg flex items-center justify-between">
                    <div>
                      <div className="text-sm font-semibold text-charcoal">Answer Cache</div>
                      <div className="text-[10px] text-warmgray mt-0.5">Short-circuits LLM generation for identical query</div>
                    </div>
                    <span className={`text-[10px] font-bold px-2 py-1 rounded font-mono ${debugData.cache_hits?.answer ? 'bg-emerald-50 text-sage border border-emerald-200' : 'bg-red-50 text-muted_red border border-red-200'}`}>
                      {debugData.cache_hits?.answer ? 'HIT' : 'MISS'}
                    </span>
                  </div>

                  <div className="bg-ivory border border-warmgray-border p-4 rounded-lg flex items-center justify-between">
                    <div>
                      <div className="text-sm font-semibold text-charcoal">Embedding Cache</div>
                      <div className="text-[10px] text-warmgray mt-0.5">Saves Cohere embedding calculation costs</div>
                    </div>
                    <span className={`text-[10px] font-bold px-2 py-1 rounded font-mono ${debugData.cache_hits?.embedding ? 'bg-emerald-50 text-sage border border-emerald-200' : 'bg-red-50 text-muted_red border border-red-200'}`}>
                      {debugData.cache_hits?.embedding ? 'HIT' : 'MISS'}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {/* Tab: Logs */}
            {activeTab === 'logs' && (
              <div className="space-y-4">
                <h3 className="text-xs font-semibold text-warmgray uppercase tracking-wider mb-2">Execution Pipeline Logs</h3>
                
                <div className="relative border-l-2 border-warmgray-border pl-4 ml-2 space-y-5">
                  {debugData.stage_summaries?.map((stage: any, idx: number) => (
                    <div key={idx} className="relative">
                      <span className="absolute -left-[21px] top-0.5 w-2.5 h-2.5 rounded-full bg-accent ring-4 ring-white border border-white" />
                      
                      <div className="flex items-center justify-between text-xs font-semibold">
                        <span className="text-charcoal capitalize">{stage.stage} Stage</span>
                        <span className="text-warmgray font-mono font-normal text-[10px]">
                          {stage.latency_ms ? `${stage.latency_ms.toFixed(1)}ms` : '0ms'}
                        </span>
                      </div>
                      <p className="text-[11px] text-warmgray mt-1 leading-relaxed">
                        {stage.details}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
