// TypeScript type definitions for FINCH

export interface Holding {
  id: string;
  symbol: string;
  name: string;
  shares: number;
  avgCost: number;
  currentPrice: number;
  value: number;
  allocation: number;
  dailyChange: number;
  dailyChangePercent: number;
  profitLoss: number;
  profitLossPercent: number;
  sector: string;
  assetType: 'STOCK' | 'GOLD' | 'BOND' | 'COMMODITY';
}

export interface PortfolioSummary {
  totalValue: number;
  totalInvested: number;
  totalGain: number;
  totalGainPercent: number;
  dailyChange: number;
  dailyChangePercent: number;
  holdingsCount: number;
}

export interface PortfolioGrowth {
  time: string;
  value: number;
}

export interface Allocation {
  name: string;
  fullName: string;
  value: number;
  sector: string;
  assetType?: string;
}

export interface NewsItem {
  id: string;
  headline: string;
  source: string;
  publishedAt: string;
  summary: string;
  url: string;
  relatedSymbols: string[];
  thumbnail: string;
}

export interface ChatSession {
  id: number;
  portfolioId: number;
  title: string | null;
  createdAt: string;
  lastActiveAt: string | null;
}

export interface DebateAgent {
  perspective: string;
  confidenceScore: number;
  evidence: string[];
}

export interface DebateData {
  bull: DebateAgent;
  bear: DebateAgent;
  analyst: DebateAgent;
  synthesis: string;
}

export interface ChatMessage {
  id: number;
  role: 'USER' | 'ASSISTANT' | 'SYSTEM';
  content: string;
  timestamp: string;
  currentHash: string;
  previousHash: string;
  mode?: string;
  debate?: DebateData | null;
  research?: ResearchData | null;
  risk?: RiskData | null;
  scenario?: ScenarioData | null;
}

export interface ResearchAgent {
  perspective: string;
  confidenceScore: number;
  keyFindings: string[];
}

export interface ResearchData {
  fundamental: ResearchAgent;
  technical: ResearchAgent;
  sentiment: ResearchAgent;
  synthesis: string;
}

export interface RiskData {
  overallRiskLevel: 'LOW' | 'MEDIUM' | 'HIGH' | 'VERY HIGH';
  riskScore: number;
  perspective: string;
  risks: Array<{ factor: string; severity: string }>;
  mitigations: string[];
}

export interface ScenarioData {
  scenarioTitle: string;
  perspective: string;
  estimatedImpact: number;
  impactLevel: 'MILD' | 'MODERATE' | 'SEVERE' | 'CATASTROPHIC';
  holdingImpacts: Array<{ symbol: string; estimatedChange: number; reasoning: string }>;
  defensiveActions: string[];
}

export interface ChatResponse {
  userMessage: ChatMessage;
  assistantMessage: ChatMessage & {
    debate?: DebateData | null;
    research?: ResearchData | null;
    risk?: RiskData | null;
    scenario?: ScenarioData | null;
  };
}

export interface IntegrityStatus {
  status: 'OK' | 'FAILED' | 'ERROR';
  sessionId?: number;
  verifiedAt: string;
}

export interface RecommendationResponse {
  id: number;
  type: string;
  data: Record<string, unknown>;
  explanation: string;
  integrityVerified: boolean;
  createdAt: string;
}
