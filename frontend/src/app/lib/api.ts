import type {
  Holding,
  PortfolioSummary,
  PortfolioGrowth,
  Allocation,
  NewsItem,
  ChatSession,
  ChatMessage,
  ChatResponse,
  IntegrityStatus,
  RecommendationResponse,
  ResearchData,
  RiskData,
  ScenarioData,
} from './types';

const BASE = '/api';

async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`API error ${res.status}: ${detail}`);
  }
  return res.json();
}

export async function getHoldings(): Promise<Holding[]> {
  return apiFetch<Holding[]>('/portfolio/holdings');
}

export async function getPortfolioSummary(): Promise<PortfolioSummary> {
  return apiFetch<PortfolioSummary>('/portfolio/summary');
}

export async function getPortfolioGrowth(range: string): Promise<PortfolioGrowth[]> {
  return apiFetch<PortfolioGrowth[]>(`/portfolio/growth?range=${range}`);
}

export async function getAllocation(): Promise<Allocation[]> {
  return apiFetch<Allocation[]>('/portfolio/allocation');
}

export async function addAsset(
  ticker: string,
  quantity: number,
  avgBuyPrice: number,
  assetType: string = 'STOCK'
): Promise<Holding> {
  return apiFetch<Holding>('/portfolio/assets', {
    method: 'POST',
    body: JSON.stringify({ ticker, quantity, avgBuyPrice, assetType }),
  });
}

export async function removeAsset(
  ticker: string,
  quantity: number
): Promise<{ message: string }> {
  return apiFetch<{ message: string }>('/portfolio/assets', {
    method: 'DELETE',
    body: JSON.stringify({ ticker, quantity }),
  });
}

export async function getMarketNews(): Promise<NewsItem[]> {
  return apiFetch<NewsItem[]>('/news/market');
}

export async function getPortfolioNews(): Promise<NewsItem[]> {
  return apiFetch<NewsItem[]>('/news/portfolio');
}

export async function createChatSession(): Promise<ChatSession> {
  return apiFetch<ChatSession>('/chat/sessions', { method: 'POST' });
}

export async function getChatSessions(): Promise<ChatSession[]> {
  return apiFetch<ChatSession[]>('/chat/sessions');
}

export async function sendChatMessage(
  sessionId: number,
  message: string,
  mode: string = 'standard'
): Promise<ChatResponse> {
  return apiFetch<ChatResponse>(`/chat/sessions/${sessionId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ message, mode }),
  });
}

export async function sendChatMessageStream(
  sessionId: number,
  message: string,
  mode: string,
  onChunk: (text: string) => void,
  onStatus: (text: string) => void,
  onDone: (message: ChatMessage) => void,
  onUserMessage: (message: ChatMessage) => void,
): Promise<void> {
  const response = await fetch(`${BASE}/chat/sessions/${sessionId}/messages/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, mode }),
  });

  if (!response.ok) {
    throw new Error(`Stream error ${response.status}`);
  }

  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      try {
        const event = JSON.parse(line.slice(6));
        if (event.type === 'chunk') {
          onChunk(event.text);
        } else if (event.type === 'status') {
          onStatus(event.text);
        } else if (event.type === 'user_message') {
          onUserMessage(event.message);
        } else if (event.type === 'done') {
          onDone(event.message);
        } else if (event.error) {
          throw new Error(event.error);
        }
      } catch {
        // ignore parse errors on incomplete lines
      }
    }
  }
}

export async function getChatHistory(sessionId: number): Promise<ChatMessage[]> {
  return apiFetch<ChatMessage[]>(`/chat/sessions/${sessionId}/messages`);
}

export async function verifyChatIntegrity(sessionId: number): Promise<IntegrityStatus> {
  return apiFetch<IntegrityStatus>(`/chat/sessions/${sessionId}/integrity`);
}

export async function getRecommendation(
  type: string,
  monthlyInvestment: number
): Promise<RecommendationResponse> {
  return apiFetch<RecommendationResponse>(`/recommendations/${type}`, {
    method: 'POST',
    body: JSON.stringify({ monthlyInvestment }),
  });
}

export async function getRecommendationHistory(): Promise<RecommendationResponse[]> {
  return apiFetch<RecommendationResponse[]>('/recommendations/history');
}

export async function verifyAllIntegrity(): Promise<Record<string, string>> {
  return apiFetch<Record<string, string>>('/integrity/all');
}
