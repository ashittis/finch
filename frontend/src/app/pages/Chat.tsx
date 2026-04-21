import React, { useEffect, useState, useRef, useCallback } from 'react';
import { getChatSessions, createChatSession, sendChatMessageStream, getChatHistory } from '../lib/api';
import type { ChatSession, ChatMessage, ResearchData, RiskData, ScenarioData } from '../lib/types';
import ReactMarkdown from 'react-markdown';
import {
  Send, Plus, MessageSquare, Search, Menu,
  FolderOpen, Layers, Code2,
  Swords, FlaskConical, Shield, GitBranch, BookOpen,
  TrendingUp, TrendingDown, BarChart2, AlertTriangle, CheckCircle2,
} from 'lucide-react';

// ─── Mode Definitions ────────────────────────────────────────────────────────

const AGENT_MODES = [
  {
    id: 'standard',
    label: 'Standard',
    icon: MessageSquare,
    desc: 'Single analyst response',
    color: 'rgb(var(--color-text-secondary))',
    activeColor: '#22c55e',
  },
  {
    id: 'debate',
    label: 'Debate',
    icon: Swords,
    desc: 'Bull · Bear · Analyst · Synthesis',
    color: 'rgb(var(--color-text-secondary))',
    activeColor: '#22c55e',
  },
  {
    id: 'research',
    label: 'Research',
    icon: FlaskConical,
    desc: 'Fundamental · Technical · Sentiment',
    color: 'rgb(var(--color-text-secondary))',
    activeColor: '#3b82f6',
  },
  {
    id: 'risk',
    label: 'Risk Scanner',
    icon: Shield,
    desc: 'Portfolio risk assessment',
    color: 'rgb(var(--color-text-secondary))',
    activeColor: '#f59e0b',
  },
  {
    id: 'scenario',
    label: 'Scenario',
    icon: GitBranch,
    desc: 'What-if analysis',
    color: 'rgb(var(--color-text-secondary))',
    activeColor: '#a855f7',
  },
  {
    id: 'educator',
    label: 'Educator',
    icon: BookOpen,
    desc: 'Learn investment concepts',
    color: 'rgb(var(--color-text-secondary))',
    activeColor: '#06b6d4',
  },
] as const;

type ModeId = typeof AGENT_MODES[number]['id'];

function getModeConfig(id: ModeId) {
  return AGENT_MODES.find(m => m.id === id)!;
}

// ─── Streaming Message Component ─────────────────────────────────────────────

function StreamingText({ text }: { text: string }) {
  return (
    <span>
      {text}
      <span
        className="inline-block w-0.5 h-4 ml-0.5 align-middle animate-pulse"
        style={{ background: '#22c55e', verticalAlign: 'text-bottom' }}
      />
    </span>
  );
}

// ─── Debate Panel ─────────────────────────────────────────────────────────────

function DebatePanel({ debate }: { debate: NonNullable<ChatMessage['debate']> }) {
  return (
    <div className="space-y-2 mt-2">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
        <AgentCard
          label="Bull"
          color="#22c55e"
          confidence={debate.bull.confidenceScore}
          perspective={debate.bull.perspective}
          evidence={debate.bull.evidence}
        />
        <AgentCard
          label="Bear"
          color="#ef4444"
          confidence={debate.bear.confidenceScore}
          perspective={debate.bear.perspective}
          evidence={debate.bear.evidence}
        />
        <AgentCard
          label="Analysis"
          color="rgb(var(--color-text-primary))"
          confidence={debate.analyst.confidenceScore}
          perspective={debate.analyst.perspective}
          evidence={debate.analyst.evidence}
        />
      </div>
      <SynthesisCard label="Synthesis" text={debate.synthesis} />
    </div>
  );
}

// ─── Research Panel ────────────────────────────────────────────────────────────

function ResearchPanel({ research }: { research: ResearchData }) {
  return (
    <div className="space-y-2 mt-2">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
        <AgentCard
          label="Fundamental"
          color="#3b82f6"
          confidence={research.fundamental.confidenceScore}
          perspective={research.fundamental.perspective}
          evidence={research.fundamental.keyFindings}
          evidenceLabel="Key Finding"
          Icon={BarChart2}
        />
        <AgentCard
          label="Technical"
          color="#a855f7"
          confidence={research.technical.confidenceScore}
          perspective={research.technical.perspective}
          evidence={research.technical.keyFindings}
          evidenceLabel="Signal"
          Icon={TrendingUp}
        />
        <AgentCard
          label="Sentiment"
          color="#f59e0b"
          confidence={research.sentiment.confidenceScore}
          perspective={research.sentiment.perspective}
          evidence={research.sentiment.keyFindings}
          evidenceLabel="Indicator"
          Icon={TrendingDown}
        />
      </div>
      <SynthesisCard label="Research Report" text={research.synthesis} />
    </div>
  );
}

// ─── Risk Scanner Panel ────────────────────────────────────────────────────────

const RISK_COLORS: Record<string, string> = {
  'LOW': '#22c55e',
  'MEDIUM': '#f59e0b',
  'HIGH': '#ef4444',
  'VERY HIGH': '#7f1d1d',
};

function RiskPanel({ risk }: { risk: RiskData }) {
  const color = RISK_COLORS[risk.overallRiskLevel] || '#f59e0b';
  return (
    <div className="space-y-3 mt-2">
      {/* Risk level header */}
      <div
        className="flex items-center gap-3 p-3 rounded-lg"
        style={{ background: `${color}18`, border: `1px solid ${color}40` }}
      >
        <AlertTriangle className="w-5 h-5 flex-shrink-0" style={{ color }} />
        <div className="flex-1">
          <span className="text-xs font-semibold uppercase tracking-wide" style={{ color }}>
            Risk Level: {risk.overallRiskLevel}
          </span>
          <div className="mt-1 h-1.5 rounded-full overflow-hidden" style={{ background: 'rgb(var(--color-bg-tertiary))' }}>
            <div className="h-full rounded-full transition-all" style={{ width: `${risk.riskScore}%`, background: color }} />
          </div>
        </div>
        <span className="text-sm font-mono font-semibold" style={{ color }}>{risk.riskScore}/100</span>
      </div>

      {/* Main analysis */}
      <div className="p-4 text-sm leading-relaxed rounded-lg" style={{ background: 'rgb(var(--color-bg-secondary))', border: '1px solid rgb(var(--color-border))' }}>
        <p style={{ color: 'rgb(var(--color-text-primary))' }}>{risk.perspective}</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
        {/* Risk factors */}
        {risk.risks && risk.risks.length > 0 && (
          <div className="p-3 rounded-lg" style={{ background: 'rgb(var(--color-bg-secondary))', border: '1px solid rgb(var(--color-border))' }}>
            <div className="text-xs font-semibold uppercase tracking-wide mb-2" style={{ color: '#ef4444' }}>Risk Factors</div>
            <ul className="space-y-1">
              {risk.risks.map((r, i) => (
                <li key={i} className="text-xs flex items-start gap-1.5" style={{ color: 'rgb(var(--color-text-secondary))' }}>
                  <span style={{ color: '#ef4444' }}>·</span>
                  {typeof r === 'string' ? r : r.factor}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Mitigations */}
        {risk.mitigations && risk.mitigations.length > 0 && (
          <div className="p-3 rounded-lg" style={{ background: 'rgb(var(--color-bg-secondary))', border: '1px solid rgb(var(--color-border))' }}>
            <div className="text-xs font-semibold uppercase tracking-wide mb-2" style={{ color: '#22c55e' }}>Mitigations</div>
            <ul className="space-y-1">
              {risk.mitigations.map((m, i) => (
                <li key={i} className="text-xs flex items-start gap-1.5" style={{ color: 'rgb(var(--color-text-secondary))' }}>
                  <CheckCircle2 className="w-3 h-3 flex-shrink-0 mt-0.5" style={{ color: '#22c55e' }} />
                  {m}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Scenario Panel ────────────────────────────────────────────────────────────

const IMPACT_COLORS: Record<string, string> = {
  'MILD': '#22c55e',
  'MODERATE': '#f59e0b',
  'SEVERE': '#ef4444',
  'CATASTROPHIC': '#7f1d1d',
};

function ScenarioPanel({ scenario }: { scenario: ScenarioData }) {
  const color = IMPACT_COLORS[scenario.impactLevel] || '#f59e0b';
  const isNegative = scenario.estimatedImpact < 0;
  return (
    <div className="space-y-3 mt-2">
      {/* Scenario title + impact */}
      <div
        className="flex items-center justify-between p-3 rounded-lg"
        style={{ background: `${color}18`, border: `1px solid ${color}40` }}
      >
        <div>
          <div className="text-xs font-semibold uppercase tracking-wide" style={{ color }}>{scenario.scenarioTitle}</div>
          <div className="text-xs mt-0.5" style={{ color: 'rgb(var(--color-text-tertiary))' }}>{scenario.impactLevel} impact</div>
        </div>
        <div className="text-xl font-bold font-mono" style={{ color }}>
          {isNegative ? '' : '+'}{scenario.estimatedImpact?.toFixed(1)}%
        </div>
      </div>

      {/* Analysis */}
      <div className="p-4 text-sm leading-relaxed rounded-lg" style={{ background: 'rgb(var(--color-bg-secondary))', border: '1px solid rgb(var(--color-border))' }}>
        <p style={{ color: 'rgb(var(--color-text-primary))' }}>{scenario.perspective}</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
        {/* Holding impacts */}
        {scenario.holdingImpacts && scenario.holdingImpacts.length > 0 && (
          <div className="p-3 rounded-lg" style={{ background: 'rgb(var(--color-bg-secondary))', border: '1px solid rgb(var(--color-border))' }}>
            <div className="text-xs font-semibold uppercase tracking-wide mb-2" style={{ color: 'rgb(var(--color-text-tertiary))' }}>Holding Impacts</div>
            <ul className="space-y-1.5">
              {scenario.holdingImpacts.slice(0, 6).map((h, i) => (
                <li key={i} className="text-xs flex items-center justify-between">
                  <span className="font-mono font-medium" style={{ color: 'rgb(var(--color-text-primary))' }}>{h.symbol}</span>
                  <span className="font-mono" style={{ color: (h.estimatedChange || 0) >= 0 ? '#22c55e' : '#ef4444' }}>
                    {(h.estimatedChange || 0) >= 0 ? '+' : ''}{(h.estimatedChange || 0).toFixed(1)}%
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Defensive actions */}
        {scenario.defensiveActions && scenario.defensiveActions.length > 0 && (
          <div className="p-3 rounded-lg" style={{ background: 'rgb(var(--color-bg-secondary))', border: '1px solid rgb(var(--color-border))' }}>
            <div className="text-xs font-semibold uppercase tracking-wide mb-2" style={{ color: '#a855f7' }}>Defensive Actions</div>
            <ul className="space-y-1">
              {scenario.defensiveActions.map((a, i) => (
                <li key={i} className="text-xs flex items-start gap-1.5" style={{ color: 'rgb(var(--color-text-secondary))' }}>
                  <span style={{ color: '#a855f7' }}>·</span>{a}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Shared Sub-components ─────────────────────────────────────────────────────

function AgentCard({
  label, color, confidence, perspective, evidence, evidenceLabel = 'Evidence', Icon,
}: {
  label: string; color: string; confidence: number; perspective: string;
  evidence: string[]; evidenceLabel?: string;
  Icon?: React.ComponentType<{ className?: string; strokeWidth?: number }>;
}) {
  return (
    <div
      className="p-4 text-sm space-y-2"
      style={{
        background: 'rgb(var(--color-bg-secondary))',
        border: '1px solid rgb(var(--color-border))',
        borderLeft: `2px solid ${color}`,
        borderRadius: '8px',
      }}
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          {Icon && <Icon className="w-3 h-3" strokeWidth={2} />}
          <span className="text-xs font-semibold uppercase tracking-wide" style={{ color }}>{label}</span>
        </div>
        <span className="text-xs font-mono" style={{ color }}>{confidence}%</span>
      </div>
      <p className="text-xs leading-relaxed" style={{ color: 'rgb(var(--color-text-secondary))' }}>
        {perspective}
      </p>
      {evidence.length > 0 && (
        <ul className="space-y-1">
          {evidence.map((item, i) => (
            <li key={i} className="text-xs" style={{ color: 'rgb(var(--color-text-tertiary))' }}>
              · {item}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function SynthesisCard({ label, text }: { label: string; text: string }) {
  return (
    <div
      className="p-4"
      style={{
        background: 'rgb(var(--color-bg-secondary))',
        border: '1px solid rgb(var(--color-border))',
        borderRadius: '8px',
      }}
    >
      <div className="text-xs font-semibold uppercase tracking-wide mb-1.5" style={{ color: 'rgb(var(--color-text-tertiary))' }}>
        {label}
      </div>
      <p className="text-sm leading-relaxed" style={{ color: 'rgb(var(--color-text-primary))' }}>
        {text}
      </p>
    </div>
  );
}

// ─── Main Chat Component ──────────────────────────────────────────────────────

export default function Chat() {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [activeMode, setActiveMode] = useState<ModeId>('standard');
  const [loading, setLoading] = useState(false);
  const [streamingText, setStreamingText] = useState('');
  const [streamingStatus, setStreamingStatus] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => { loadSessions(); }, []);
  useEffect(() => { if (activeSessionId) loadMessages(activeSessionId); }, [activeSessionId]);
  useEffect(() => { scrollToBottom(); }, [messages, streamingText]);

  async function loadSessions() {
    try {
      const data = await getChatSessions();
      setSessions(data);
      if (data.length > 0 && !activeSessionId) setActiveSessionId(data[0].id);
    } catch (err) { console.error(err); }
  }

  async function loadMessages(sessionId: number) {
    try {
      const data = await getChatHistory(sessionId);
      setMessages(data);
    } catch (err) { console.error(err); }
  }

  async function handleNewSession() {
    try {
      const newSession = await createChatSession();
      setSessions([newSession, ...sessions]);
      setActiveSessionId(newSession.id);
      setMessages([]);
    } catch (err) { console.error(err); }
  }

  async function handleSendMessage() {
    if (!input.trim() || !activeSessionId || loading) return;
    setLoading(true);
    const userInput = input;
    setInput('');
    setStreamingText('');
    setStreamingStatus('');

    const optimisticUserMsg: ChatMessage = {
      id: Date.now(),
      role: 'USER',
      content: userInput,
      timestamp: new Date().toISOString(),
      currentHash: '',
      previousHash: '',
    };
    setMessages(prev => [...prev, optimisticUserMsg]);

    try {
      let userMsgFromServer: ChatMessage | null = null;

      await sendChatMessageStream(
        activeSessionId,
        userInput,
        activeMode,
        (chunk) => {
          setStreamingText(prev => prev + chunk);
        },
        (status) => {
          setStreamingStatus(status);
        },
        (assistantMsg) => {
          setStreamingText('');
          setStreamingStatus('');
          setMessages(prev => {
            // Replace optimistic user message with real one if we got it
            const withoutOptimistic = userMsgFromServer
              ? prev.filter(m => m.id !== optimisticUserMsg.id)
              : prev;
            return [...withoutOptimistic, assistantMsg];
          });
        },
        (userMsg) => {
          userMsgFromServer = userMsg;
          setMessages(prev => prev.map(m => m.id === optimisticUserMsg.id ? userMsg : m));
        },
      );
    } catch (err) {
      console.error(err);
      setStreamingText('');
      setStreamingStatus('');
    } finally {
      setLoading(false);
    }
  }

  function scrollToBottom() {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const currentModeConfig = getModeConfig(activeMode);

  const navItems = [
    { icon: MessageSquare, label: 'Chats' },
    { icon: FolderOpen, label: 'Projects' },
    { icon: Layers, label: 'Holdings' },
    { icon: Code2, label: 'Reports' },
  ];

  return (
    <div
      className="flex h-[calc(100vh-7rem)] relative"
      style={{ fontFamily: "'Söhne', 'ui-sans-serif', system-ui, sans-serif" }}
    >
      {/* ── SIDEBAR ── */}
      <div
        className={`${sidebarOpen ? 'w-[260px]' : 'w-0'} transition-all duration-200 flex-col overflow-hidden hidden md:flex flex-shrink-0`}
        style={{ background: 'rgb(var(--color-bg-secondary))', borderRight: '1px solid rgb(var(--color-border))' }}
      >
        <div className="flex items-center justify-between px-4 pt-4 pb-2">
          <span className="text-base font-semibold tracking-tight" style={{ color: 'rgb(var(--color-text-primary))' }}>CHAT</span>
          <button onClick={() => setSidebarOpen(false)} className="p-1.5 rounded-md transition-colors" style={{ color: 'rgb(var(--color-text-tertiary))' }}>
            <Menu className="w-4 h-4" />
          </button>
        </div>

        <div className="px-3 pt-1 pb-2">
          <button
            onClick={handleNewSession}
            className="w-full flex items-center gap-2.5 px-3 py-2 text-sm font-medium transition-colors"
            style={{ color: 'rgb(var(--color-text-primary))', borderRadius: '6px' }}
            onMouseEnter={e => (e.currentTarget.style.background = 'rgb(var(--color-bg-tertiary))')}
            onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
          >
            <Plus className="w-4 h-4" strokeWidth={2} />
            New chat
          </button>
        </div>

        <div className="px-3 pb-2">
          {navItems.map(({ icon: Icon, label }) => (
            <button
              key={label}
              className="w-full flex items-center gap-2.5 px-3 py-2 text-sm transition-colors"
              style={{ color: 'rgb(var(--color-text-secondary))', borderRadius: '6px' }}
              onMouseEnter={e => (e.currentTarget.style.background = 'rgb(var(--color-bg-tertiary))')}
              onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
            >
              <Icon className="w-4 h-4" strokeWidth={1.75} />
              {label}
            </button>
          ))}
        </div>

        <div className="mx-3 my-1" style={{ height: '1px', background: 'rgb(var(--color-border))' }} />

        <div className="px-3 py-2">
          <button
            className="w-full flex items-center gap-2.5 px-3 py-2 text-sm transition-colors"
            style={{ color: 'rgb(var(--color-text-secondary))', borderRadius: '6px' }}
            onMouseEnter={e => (e.currentTarget.style.background = 'rgb(var(--color-bg-tertiary))')}
            onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
          >
            <Search className="w-4 h-4" strokeWidth={1.75} />
            Search
          </button>
        </div>

        <div className="px-6 pt-3 pb-1">
          <span className="text-xs font-medium uppercase tracking-widest" style={{ color: 'rgb(var(--color-text-tertiary))' }}>Recents</span>
        </div>

        <div className="flex-1 overflow-y-auto px-3 custom-scrollbar">
          <div className="space-y-0.5">
            {sessions.map((session) => (
              <button
                key={session.id}
                onClick={() => setActiveSessionId(session.id)}
                className="w-full text-left px-3 py-2 text-sm transition-colors"
                style={{
                  borderRadius: '6px',
                  color: activeSessionId === session.id ? 'rgb(var(--color-text-primary))' : 'rgb(var(--color-text-secondary))',
                  background: activeSessionId === session.id ? 'rgb(var(--color-bg-tertiary))' : 'transparent',
                }}
                onMouseEnter={e => { if (activeSessionId !== session.id) e.currentTarget.style.background = 'rgb(var(--color-bg-tertiary))'; }}
                onMouseLeave={e => { if (activeSessionId !== session.id) e.currentTarget.style.background = 'transparent'; }}
              >
                <div className="truncate leading-snug">{session.title || 'New chat'}</div>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* ── MAIN AREA ── */}
      <div className="flex-1 flex flex-col min-w-0">

        {/* Mobile header */}
        <div className="md:hidden flex items-center gap-3 p-4" style={{ borderBottom: '1px solid rgb(var(--color-border))' }}>
          <button onClick={() => setSidebarOpen(!sidebarOpen)} className="p-2 rounded-lg" style={{ color: 'rgb(var(--color-text-secondary))' }}>
            <Menu className="w-5 h-5" />
          </button>
          <h2 className="text-base font-semibold">FINCH Analyst</h2>
        </div>

        {!sidebarOpen && (
          <div className="hidden md:flex items-center gap-3 px-4 py-3">
            <button onClick={() => setSidebarOpen(true)} className="p-1.5 rounded-md transition-colors" style={{ color: 'rgb(var(--color-text-tertiary))' }}>
              <Menu className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Messages */}
        <div className="flex-1 overflow-y-auto custom-scrollbar">
          {messages.length === 0 && !loading ? (
            <div className="flex items-center justify-center h-full p-8">
              <div className="text-center max-w-xl">
                <h3 className="text-2xl font-semibold mb-3" style={{ color: 'rgb(var(--color-text-primary))' }}>FINCH Analyst</h3>
                <p className="text-base leading-relaxed mb-6" style={{ color: 'rgb(var(--color-text-secondary))' }}>
                  Ask me anything about your portfolio, market trends, or investment strategies.
                  Choose a mode below to tailor the analysis style.
                </p>
                {/* Mode cards in empty state */}
                <div className="grid grid-cols-2 md:grid-cols-3 gap-2 text-left">
                  {AGENT_MODES.map(mode => {
                    const Icon = mode.icon;
                    return (
                      <button
                        key={mode.id}
                        onClick={() => setActiveMode(mode.id)}
                        className="p-3 rounded-lg text-left transition-all"
                        style={{
                          background: activeMode === mode.id ? `${mode.activeColor}18` : 'rgb(var(--color-bg-secondary))',
                          border: `1px solid ${activeMode === mode.id ? `${mode.activeColor}40` : 'rgb(var(--color-border))'}`,
                        }}
                      >
                        <Icon className="w-4 h-4 mb-1.5" style={{ color: activeMode === mode.id ? mode.activeColor : 'rgb(var(--color-text-tertiary))' }} strokeWidth={1.75} />
                        <div className="text-sm font-medium" style={{ color: activeMode === mode.id ? mode.activeColor : 'rgb(var(--color-text-primary))' }}>{mode.label}</div>
                        <div className="text-xs mt-0.5" style={{ color: 'rgb(var(--color-text-tertiary))' }}>{mode.desc}</div>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto px-6 py-8 space-y-8">
              {messages.map((message) => (
                <div key={message.id}>
                  {message.role === 'USER' ? (
                    <div className="flex gap-3 items-start">
                      <div className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5 text-xs font-bold" style={{ background: 'rgb(var(--color-bg-tertiary))', color: 'rgb(var(--color-text-primary))' }}>U</div>
                      <p className="flex-1 pt-0.5 text-sm leading-relaxed" style={{ color: 'rgb(var(--color-text-primary))' }}>{message.content}</p>
                    </div>
                  ) : (
                    <div className="flex gap-3 items-start">
                      <div className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5 text-xs font-bold" style={{ background: '#22c55e', color: '#000' }}>F</div>
                      <div className="flex-1 space-y-4">
                        {/* Mode badge */}
                        {message.mode && message.mode !== 'standard' && (
                          <div className="inline-flex items-center gap-1.5 mb-1">
                            {(() => {
                              const cfg = AGENT_MODES.find(m => m.id === message.mode);
                              if (!cfg) return null;
                              const Icon = cfg.icon;
                              return (
                                <span
                                  className="flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium"
                                  style={{ background: `${cfg.activeColor}18`, color: cfg.activeColor, border: `1px solid ${cfg.activeColor}40` }}
                                >
                                  <Icon className="w-3 h-3" strokeWidth={2} />{cfg.label}
                                </span>
                              );
                            })()}
                          </div>
                        )}

                        {/* Main text — use ReactMarkdown for educator/standard */}
                        {message.content && (
                          <div className="text-sm leading-relaxed prose prose-sm max-w-none" style={{ color: 'rgb(var(--color-text-primary))' }}>
                            <ReactMarkdown>{message.content}</ReactMarkdown>
                          </div>
                        )}

                        {/* Mode-specific panels */}
                        {message.debate && <DebatePanel debate={message.debate} />}
                        {message.research && <ResearchPanel research={message.research} />}
                        {message.risk && <RiskPanel risk={message.risk as RiskData} />}
                        {message.scenario && <ScenarioPanel scenario={message.scenario as ScenarioData} />}
                      </div>
                    </div>
                  )}
                </div>
              ))}

              {/* Streaming response */}
              {loading && (
                <div className="flex gap-3 items-start">
                  <div className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 text-xs font-bold" style={{ background: '#22c55e', color: '#000' }}>F</div>
                  <div className="flex-1">
                    {streamingStatus && !streamingText && (
                      <div className="flex items-center gap-2 mb-2">
                        <div className="flex gap-1">
                          {[0, 1, 2].map(i => (
                            <div key={i} className="w-1.5 h-1.5 rounded-full streaming-dot" style={{ background: 'rgb(var(--color-text-tertiary))', animationDelay: `${i * 0.15}s` }} />
                          ))}
                        </div>
                        <span className="text-xs" style={{ color: 'rgb(var(--color-text-tertiary))' }}>{streamingStatus}</span>
                      </div>
                    )}
                    {streamingText ? (
                      <div className="text-sm leading-relaxed" style={{ color: 'rgb(var(--color-text-primary))' }}>
                        <StreamingText text={streamingText} />
                      </div>
                    ) : !streamingStatus && (
                      <div className="flex gap-1.5 pt-2.5">
                        {[0, 1, 2].map(i => (
                          <div key={i} className="w-1.5 h-1.5 rounded-full streaming-dot" style={{ background: 'rgb(var(--color-text-tertiary))', animationDelay: `${i * 0.15}s` }} />
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* ── INPUT BAR ── */}
        <div className="px-4 pb-4 pt-2" style={{ borderTop: '1px solid rgb(var(--color-border))' }}>
          <div className="max-w-3xl mx-auto">
            <div
              className="flex flex-col"
              style={{ background: 'rgb(var(--color-bg-secondary))', border: '1px solid rgb(var(--color-border))', borderRadius: '12px', overflow: 'visible' }}
            >
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyPress={handleKeyPress}
                placeholder={`Message FINCH (${currentModeConfig.label} mode)...`}
                className="flex-1 bg-transparent border-none outline-none resize-none text-sm py-3 px-4"
                style={{ color: 'rgb(var(--color-text-primary))', maxHeight: '128px', fontFamily: 'inherit' }}
                rows={1}
                disabled={loading}
              />

              {/* Bottom toolbar with horizontal mode pills */}
              <div className="flex items-center justify-between px-3 pb-2.5 pt-1 gap-2">
                {/* Horizontal mode pills */}
                <div className="flex items-center gap-1 flex-wrap">
                  {AGENT_MODES.map(mode => {
                    const Icon = mode.icon;
                    const isActive = activeMode === mode.id;
                    return (
                      <button
                        key={mode.id}
                        onClick={() => setActiveMode(mode.id)}
                        title={mode.desc}
                        className="flex items-center gap-1 px-2.5 py-1 text-xs font-medium transition-all"
                        style={{
                          borderRadius: '20px',
                          background: isActive ? `${mode.activeColor}18` : 'transparent',
                          color: isActive ? mode.activeColor : 'rgb(var(--color-text-tertiary))',
                          border: isActive ? `1px solid ${mode.activeColor}40` : '1px solid transparent',
                        }}
                        onMouseEnter={e => {
                          if (!isActive) {
                            e.currentTarget.style.background = 'rgb(var(--color-bg-tertiary))';
                            e.currentTarget.style.color = 'rgb(var(--color-text-secondary))';
                          }
                        }}
                        onMouseLeave={e => {
                          if (!isActive) {
                            e.currentTarget.style.background = 'transparent';
                            e.currentTarget.style.color = 'rgb(var(--color-text-tertiary))';
                          }
                        }}
                      >
                        <Icon className="w-3 h-3" strokeWidth={2} />
                        <span className="hidden sm:inline">{mode.label}</span>
                      </button>
                    );
                  })}
                </div>

                {/* Send */}
                <button
                  onClick={handleSendMessage}
                  disabled={!input.trim() || loading}
                  className="w-8 h-8 flex items-center justify-center rounded-lg transition-all flex-shrink-0"
                  style={{
                    background: input.trim() && !loading ? '#22c55e' : 'rgb(var(--color-bg-tertiary))',
                    color: input.trim() && !loading ? '#000' : 'rgb(var(--color-text-tertiary))',
                    cursor: !input.trim() || loading ? 'not-allowed' : 'pointer',
                  }}
                >
                  <Send className="w-3.5 h-3.5" strokeWidth={2} />
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
