'use client';

import React, { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { 
  MessageSquare, Plus, Trash2, Edit2, LogOut, Check, X, Send, 
  ChevronRight, Terminal, Scale, Info,
  History, Loader2 
} from 'lucide-react';

import InspectorPanel from '@/components/Inspector/InspectorPanel';

interface Session {
  session_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

interface Message {
  message_id: string;
  role: 'user' | 'assistant';
  content: string;
  predicted_sections?: Array<{
    section: string;
    offense: string;
    description: string;
    punishment: string;
    cognizable: string;
    bailable: string;
    court: string;
    url: string;
    confidence_score: number;
    reason: string;
  }>;
  request_id?: string;
}

export default function DashboardPage() {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  
  const [inputQuery, setInputQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState<string | null>(null);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [activeRequestId, setActiveRequestId] = useState<string | null>(null);
  const [expandedCards, setExpandedCards] = useState<Set<string>>(new Set());

  const toggleCardExpanded = (key: string) => {
    setExpandedCards(prev => {
      const next = new Set(prev);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  };
  
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editTitleInput, setEditTitleInput] = useState('');
  const [pageLoading, setPageLoading] = useState(true);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

  // Helper: build headers with auth token
  const authHeaders = (extra: Record<string, string> = {}): Record<string, string> => {
    const token = typeof window !== 'undefined' ? localStorage.getItem('auth_token') : null;
    return {
      ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
      ...extra,
    };
  };

  // Check authentication
  useEffect(() => {
    const checkAuth = async () => {
      try {
        const res = await fetch(`${apiUrl}/api/auth/me`, {
          headers: authHeaders(),
          credentials: 'include',
        });
        if (!res.ok) throw new Error('Not authenticated');
        const data = await res.json();
        setEmail(data.email);
        fetchSessions();
      } catch (err) {
        router.push('/login');
      } finally {
        setPageLoading(false);
      }
    };
    checkAuth();
  }, [router, apiUrl]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, stage]);

  const fetchSessions = async () => {
    try {
      const res = await fetch(`${apiUrl}/api/sessions`, {
        headers: authHeaders(),
        credentials: 'include',
      });
      if (res.ok) {
        const data = await res.json();
        setSessions(data);
      }
    } catch (err) {
      console.error('Error fetching sessions:', err);
    }
  };

  const goHome = () => {
    setActiveSessionId(null);
    setMessages([]);
    setActiveRequestId(null);
    setStage(null);
    setInputQuery('');
    router.push('/');
  };

  const selectSession = async (sessionId: string) => {
    setActiveSessionId(sessionId);
    setMessages([]);
    setActiveRequestId(null);
    setStage(null);
    try {
      const res = await fetch(`${apiUrl}/api/sessions/${sessionId}/messages`, {
        headers: authHeaders(),
        credentials: 'include',
      });
      if (res.ok) {
        const data = await res.json();
        setMessages(data);
      }
    } catch (err) {
      console.error('Error loading session messages:', err);
    }
  };

  const handleCreateSession = async () => {
    try {
      const res = await fetch(`${apiUrl}/api/sessions`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ title: 'New Chat' }),
        credentials: 'include',
      });
      if (res.ok) {
        const newSession = await res.json();
        setSessions(prev => [newSession, ...prev]);
        selectSession(newSession.session_id);
      }
    } catch (err) {
      console.error('Error creating session:', err);
    }
  };

  const handleStartRename = (session: Session, e: React.MouseEvent) => {
    e.stopPropagation();
    setEditingSessionId(session.session_id);
    setEditTitleInput(session.title);
  };

  const handleSaveRename = async (sessionId: string, e: React.FormEvent) => {
    e.preventDefault();
    if (!editTitleInput.trim()) return;
    try {
      const res = await fetch(`${apiUrl}/api/sessions/${sessionId}`, {
        method: 'PUT',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ title: editTitleInput }),
        credentials: 'include',
      });
      if (res.ok) {
        setSessions(prev => prev.map(s => s.session_id === sessionId ? { ...s, title: editTitleInput } : s));
        setEditingSessionId(null);
      }
    } catch (err) {
      console.error('Error renaming session:', err);
    }
  };

  const handleDeleteSession = async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm('Are you sure you want to delete this session?')) return;
    try {
      const res = await fetch(`${apiUrl}/api/sessions/${sessionId}`, {
        method: 'DELETE',
        headers: authHeaders(),
        credentials: 'include',
      });
      if (res.ok) {
        setSessions(prev => prev.filter(s => s.session_id !== sessionId));
        if (activeSessionId === sessionId) {
          setActiveSessionId(null);
          setMessages([]);
          setActiveRequestId(null);
        }
      }
    } catch (err) {
      console.error('Error deleting session:', err);
    }
  };

  const handleLogout = async () => {
    try {
      await fetch(`${apiUrl}/api/auth/logout`, {
        method: 'POST',
        headers: authHeaders(),
        credentials: 'include',
      });
      localStorage.removeItem('auth_token');
      router.push('/login');
    } catch (err) {
      console.error('Error during logout:', err);
      router.push('/login');
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputQuery.trim() || loading) return;

    let currentSessionId = activeSessionId;
    if (!currentSessionId) {
      try {
        const res = await fetch(`${apiUrl}/api/sessions`, {
          method: 'POST',
          headers: authHeaders({ 'Content-Type': 'application/json' }),
          body: JSON.stringify({ title: inputQuery.substring(0, 30) }),
          credentials: 'include',
        });
        if (res.ok) {
          const newSession = await res.json();
          setSessions(prev => [newSession, ...prev]);
          currentSessionId = newSession.session_id;
          setActiveSessionId(currentSessionId);
        } else {
          return;
        }
      } catch (err) {
        console.error('Failed to create session:', err);
        return;
      }
    }

    const queryText = inputQuery;
    setInputQuery('');
    setLoading(true);
    setStage('guardrail');

    const tempUserMsg: Message = {
      message_id: `temp-user-${Date.now()}`,
      role: 'user',
      content: queryText
    };
    setMessages(prev => [...prev, tempUserMsg]);

    try {
      const response = await fetch(`${apiUrl}/api/chat/stream`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ session_id: currentSessionId, user_query: queryText }),
        credentials: 'include',
      });

      if (!response.ok) throw new Error('Failed to start chat stream.');

      const reader = response.body?.getReader();
      if (!reader) throw new Error('Readable stream not supported by browser.');

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (!line.trim()) continue;
          if (line.startsWith('event: ')) continue;

          if (line.startsWith('data: ')) {
            const dataStr = line.substring(6).trim();
            try {
              const payload = JSON.parse(dataStr);
              if (payload.stage) {
                setStage(payload.stage);
              } else if (payload.predicted_sections) {
                const assistantMsg: Message = {
                  message_id: `msg-${Date.now()}`,
                  role: 'assistant',
                  content: payload.final_answer,
                  predicted_sections: payload.predicted_sections,
                  request_id: payload.request_id
                };
                setMessages(prev => [...prev, assistantMsg]);
                setActiveRequestId(payload.request_id);
                setInspectorOpen(true);
                setStage(null);
              } else if (payload.error) {
                throw new Error(payload.error);
              }
            } catch (jsonErr) {
              console.error('Error parsing SSE data chunk:', jsonErr);
            }
          }
        }
      }
      fetchSessions();
    } catch (err: any) {
      console.error(err);
      const errMsg: Message = {
        message_id: `temp-err-${Date.now()}`,
        role: 'assistant',
        content: err.message || 'An error occurred connecting to the assistant pipeline.'
      };
      setMessages(prev => [...prev, errMsg]);
      setStage(null);
    } finally {
      setLoading(false);
    }
  };

  const handleMessageClick = (msg: Message) => {
    if (msg.role === 'assistant' && msg.request_id) {
      setActiveRequestId(msg.request_id);
      setInspectorOpen(true);
    }
  };

  if (pageLoading) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-ivory text-warmgray">
        <Loader2 className="w-8 h-8 animate-spin text-accent mb-3" />
        <span className="text-sm font-medium">Verifying session...</span>
      </div>
    );
  }

  const getStageLabel = (currentStage: string) => {
    switch (currentStage) {
      case 'guardrail': return 'Analyzing crime category / safety...';
      case 'rewrite': return 'Rewriting search query context...';
      case 'retrieve': return 'Searching legal database...';
      case 'rerank': return 'Reranking candidates...';
      case 'generate': return 'Generating predictions...';
      case 'persist': return 'Saving records...';
      default: return 'Processing...';
    }
  };

  const sampleQueries = [
    { title: "Online financial fraud", text: "Someone online cheated me and took 50,000 rupees by promising double returns." },
    { title: "Physical altercation", text: "My neighbor got into a fight and voluntarily punched me in the face, causing a black eye." },
    { title: "Home robbery / theft", text: "When I returned home from vacation, my door lock was broken and my laptop was stolen." },
    { title: "Death threats received", text: "An acquaintance sent me continuous text messages threatening to kill my family." }
  ];

  return (
    <div className="min-h-screen flex bg-ivory overflow-hidden">

      {/* ── LEFT SIDEBAR ── */}
      <aside className="w-64 bg-navy flex flex-col z-10 shrink-0">
        
        {/* Title */}
        <div 
          onClick={goHome}
          className="h-14 flex items-center gap-2.5 px-5 border-b border-white/10 cursor-pointer hover:bg-white/5 transition-all select-none"
        >
          <Scale className="w-5 h-5 text-amber" />
          <span className="font-heading font-bold text-white tracking-wide text-base">
            IPC Finder
          </span>
        </div>

        {/* New Chat Button */}
        <div className="p-3">
          <button
            onClick={handleCreateSession}
            className="w-full flex items-center justify-center gap-2 bg-white/10 hover:bg-white/15 text-white font-medium text-sm py-2.5 px-4 rounded-lg border border-white/10 hover:border-white/20 transition-all"
          >
            <Plus className="w-4 h-4" />
            New Chat
          </button>
        </div>

        {/* Sessions Scroll List */}
        <div className="flex-1 overflow-y-auto sidebar-scroll px-2 space-y-0.5">
          <div className="text-[11px] font-semibold text-white/40 uppercase tracking-wider px-3 py-2 flex items-center gap-1.5">
            <History className="w-3 h-3" />
            Chat History
          </div>

          {sessions.length === 0 ? (
            <div className="text-center text-xs text-white/30 py-6">
              No recent chats
            </div>
          ) : (
            sessions.map((s) => (
              <div
                key={s.session_id}
                onClick={() => selectSession(s.session_id)}
                className={`group flex items-center justify-between px-3 py-2.5 rounded-lg cursor-pointer text-sm transition-all ${
                  activeSessionId === s.session_id 
                    ? 'bg-white/15 text-white' 
                    : 'text-white/60 hover:bg-white/8 hover:text-white/80'
                }`}
              >
                <div className="flex items-center gap-2 truncate pr-2">
                  <MessageSquare className="w-3.5 h-3.5 text-white/40 shrink-0" />
                  {editingSessionId === s.session_id ? (
                    <form 
                      onSubmit={(e) => handleSaveRename(s.session_id, e)} 
                      onClick={(e) => e.stopPropagation()}
                      className="flex items-center gap-1"
                    >
                      <input
                        type="text"
                        value={editTitleInput}
                        onChange={(e) => setEditTitleInput(e.target.value)}
                        autoFocus
                        className="bg-navy-dark border border-amber rounded px-1.5 py-0.5 text-xs text-white focus:outline-none w-28"
                      />
                      <button type="submit" className="text-emerald-400 hover:text-emerald-300">
                        <Check className="w-3.5 h-3.5" />
                      </button>
                      <button 
                        type="button" 
                        onClick={() => setEditingSessionId(null)}
                        className="text-red-400 hover:text-red-300"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </form>
                  ) : (
                    <span className="truncate text-xs">{s.title}</span>
                  )}
                </div>

                {editingSessionId !== s.session_id && (
                  <div className="opacity-0 group-hover:opacity-100 flex items-center gap-0.5 shrink-0">
                    <button
                      onClick={(e) => handleStartRename(s, e)}
                      className="p-1 text-white/40 hover:text-white rounded"
                    >
                      <Edit2 className="w-3 h-3" />
                    </button>
                    <button
                      onClick={(e) => handleDeleteSession(s.session_id, e)}
                      className="p-1 text-white/40 hover:text-red-400 rounded"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        {/* User profile footer */}
        <div className="p-3 border-t border-white/10 flex items-center justify-between">
          <div className="truncate pr-2">
            <span className="block text-[10px] text-white/40">Logged in as</span>
            <span className="truncate block text-xs text-white/80 font-medium">{email}</span>
          </div>
          <button
            onClick={handleLogout}
            className="p-2 text-white/40 hover:text-red-400 hover:bg-white/10 rounded-lg transition-all"
            title="Log out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>

      {/* ── CHAT AREA ── */}
      <main className="flex-1 flex flex-col h-screen bg-ivory relative z-10">
        
        {/* Top Header */}
        <header className="h-14 border-b border-warmgray-border px-6 flex items-center justify-between bg-white">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-charcoal">
              {activeSessionId 
                ? sessions.find(s => s.session_id === activeSessionId)?.title 
                : 'Workspace'
              }
            </span>
          </div>
          <button
            onClick={() => setInspectorOpen(!inspectorOpen)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium transition-all ${
              inspectorOpen 
                ? 'bg-accent/10 border-accent/30 text-accent' 
                : 'border-warmgray-border text-warmgray hover:text-charcoal hover:border-gray-400'
            }`}
          >
            <Terminal className="w-3.5 h-3.5" />
            {inspectorOpen ? 'Hide Inspector' : 'Show Inspector'}
          </button>
        </header>

        {/* Message Panel */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          
          {messages.length === 0 ? (
            /* EMPTY STATE */
            <div className="max-w-2xl mx-auto py-12 flex flex-col items-center">
              
              <div className="inline-flex items-center justify-center w-14 h-14 rounded-xl bg-navy text-white mb-6">
                <Scale className="w-7 h-7" />
              </div>

              <h2 className="text-xl font-heading font-bold text-charcoal text-center">
                Search Indian Penal Code (IPC) Sections
              </h2>
              <p className="text-base text-warmgray text-center max-w-lg mt-2">
                Describe a crime incident, offense, or FIR report. We&apos;ll find the relevant IPC sections for you.
              </p>

              {/* Sample query cards */}
              <div className="grid grid-cols-2 gap-4 w-full mt-10">
                {sampleQueries.map((item, idx) => (
                  <div
                    key={idx}
                    onClick={() => setInputQuery(item.text)}
                    className="p-5 rounded-lg bg-white border border-warmgray-border hover:border-accent/40 hover:shadow-md cursor-pointer transition-all group flex flex-col justify-between"
                  >
                    <div>
                      <div className="text-sm font-semibold text-charcoal group-hover:text-accent transition-colors">
                        {item.title}
                      </div>
                      <p className="text-xs text-warmgray mt-1.5 leading-relaxed truncate-2-lines">
                        {item.text}
                      </p>
                    </div>
                    <div className="flex justify-end mt-4">
                      <ChevronRight className="w-4 h-4 text-warmgray/40 group-hover:text-accent transition-colors" />
                    </div>
                  </div>
                ))}
              </div>

              {/* Info banner */}
              <div className="mt-10 p-4 rounded-lg bg-amber-light border border-amber-border text-xs text-warmgray flex items-start gap-2.5 max-w-xl">
                <Info className="w-4 h-4 text-amber shrink-0 mt-0.5" />
                <span>
                  <strong className="text-charcoal">How it works:</strong> Your query is analyzed, rewritten for optimal search, matched against our IPC database using hybrid vector search, reranked for relevance, and summarized with predicted sections.
                </span>
              </div>
            </div>
          ) : (
            /* MESSAGES LIST */
            <div className="max-w-3xl mx-auto space-y-6">
              {messages.map((msg) => (
                <div 
                  key={msg.message_id}
                  className={`flex flex-col ${
                    msg.role === 'user' ? 'items-end' : 'items-start'
                  }`}
                >
                  
                  {/* Message bubble */}
                  <div 
                    onClick={() => handleMessageClick(msg)}
                    className={`max-w-[85%] rounded-lg px-5 py-4 text-base leading-relaxed ${
                      msg.role === 'user'
                        ? 'bg-accent text-white rounded-br-none shadow-sm'
                        : 'bg-white border border-warmgray-border text-charcoal rounded-bl-none shadow-sm'
                    } ${msg.role === 'assistant' && msg.request_id ? 'cursor-pointer hover:border-accent/40 group transition-all' : ''}`}
                  >
                    <p>{msg.content}</p>

                    {msg.role === 'assistant' && msg.request_id && (
                      <div className="mt-3 pt-2 border-t border-warmgray-border/60 flex items-center justify-between text-xs text-warmgray group-hover:text-accent transition-colors">
                        <span className="flex items-center gap-1">
                          <Terminal className="w-3 h-3" />
                          Diagnostics available
                        </span>
                        <span>Click to view</span>
                      </div>
                    )}
                  </div>

                  {/* IPC Section Result Cards */}
                  {msg.role === 'assistant' && msg.predicted_sections && msg.predicted_sections.length > 0 && (
                    <div className="w-full mt-4 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                      {msg.predicted_sections.map((sec, sIdx) => {
                        const cardKey = `${msg.message_id}-${sec.section}`;
                        const isExpanded = expandedCards.has(cardKey);
                        return (
                          <div 
                            key={sIdx}
                            onClick={(e) => e.stopPropagation()}
                            className="bg-white border border-warmgray-border rounded-lg p-5 flex flex-col justify-between shadow-sm hover:shadow-md hover:border-accent/30 transition-all"
                          >
                            {/* Top row */}
                            <div className="flex justify-between items-start mb-3">
                              <span className="bg-amber-light text-amber border border-amber-border text-xs font-bold px-2.5 py-0.5 rounded-full">
                                Sec. {sec.section}
                              </span>
                              <span className="text-xs text-warmgray font-mono font-bold">
                                {(sec.confidence_score * 100).toFixed(0)}% Match
                              </span>
                            </div>

                            {/* Section details */}
                            <div>
                              <div className="text-sm font-semibold text-charcoal leading-tight mb-2 truncate" title={sec.offense}>
                                {sec.offense}
                              </div>
                              <p className={`text-xs text-warmgray leading-relaxed mb-1 ${isExpanded ? '' : 'line-clamp-3'}`}>
                                {sec.description}
                              </p>
                              {sec.description && sec.description.length > 100 && (
                                <button
                                  type="button"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    toggleCardExpanded(cardKey);
                                  }}
                                  className="text-accent hover:text-accent-hover text-xs font-bold mb-3 hover:underline cursor-pointer block"
                                >
                                  {isExpanded ? 'Read Less' : 'Read More'}
                                </button>
                              )}
                            </div>

                            {/* Metadata row */}
                            <div className="pt-3 border-t border-warmgray-border space-y-1.5 text-xs">
                              <div className="flex justify-between">
                                <span className="text-warmgray">Cognizability:</span>
                                <span className="text-charcoal font-medium">{sec.cognizable}</span>
                              </div>
                              <div className="flex justify-between">
                                <span className="text-warmgray">Bailment:</span>
                                <span className="text-charcoal font-medium">{sec.bailable}</span>
                              </div>
                              <div className="flex justify-between">
                                <span className="text-warmgray">Punishment:</span>
                                <span className="text-charcoal font-medium truncate w-28 text-right" title={sec.punishment}>
                                  {sec.punishment}
                                </span>
                              </div>
                            </div>

                            {/* External link */}
                            {sec.url && (
                              <a 
                                href={sec.url} 
                                target="_blank" 
                                rel="noopener noreferrer"
                                onClick={(e) => e.stopPropagation()}
                                className="mt-3 block text-center bg-ivory hover:bg-warmgray-light border border-warmgray-border hover:border-accent/30 text-accent text-xs font-medium py-2 rounded-lg transition-colors"
                              >
                                Read Full Provision
                              </a>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              ))}

              {/* SSE streaming indicator */}
              {loading && stage && (
                <div className="flex flex-col items-start space-y-2">
                  <div className="bg-white border border-warmgray-border rounded-lg rounded-bl-none px-5 py-4 text-sm text-warmgray shadow-sm flex items-center gap-3">
                    <Loader2 className="w-4 h-4 animate-spin text-accent" />
                    <span>{getStageLabel(stage)}</span>
                  </div>
                </div>
              )}
              
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input Bar */}
        <div className="p-6 border-t border-warmgray-border bg-white">
          <form onSubmit={handleSendMessage} className="max-w-3xl mx-auto relative flex items-center bg-ivory border border-warmgray-border focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/20 rounded-lg p-1.5 transition-all">
            <input
              type="text"
              required
              disabled={loading}
              placeholder={activeSessionId ? "Describe the crime or incident details..." : "Enter incident report to begin new chat..."}
              value={inputQuery}
              onChange={(e) => setInputQuery(e.target.value)}
              className="flex-1 bg-transparent px-4 py-2.5 text-base text-charcoal placeholder-warmgray focus:outline-none disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={loading || !inputQuery.trim()}
              className="bg-accent hover:bg-accent-hover text-white p-2.5 rounded-lg shadow-sm active:scale-[0.96] transition-all disabled:opacity-40"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </main>

      {/* INSPECTOR PANEL */}
      {inspectorOpen && (
        <InspectorPanel
          requestId={activeRequestId}
          onClose={() => setInspectorOpen(false)}
        />
      )}
    </div>
  );
}
