export type Decision = 'same' | 'separate' | 'abstain';
export type EvidenceRecord = { first_name: string; last_name: string; employer: string; occupation: string; location: string; profile: string; source: string };
export type Pair = { left: EvidenceRecord; right: EvidenceRecord; evidence: string[] };
type Progress = { participant: string; total: number; submitted: number };
export type Session = Progress & (
  | { stage: 'practice'; pair: Pair }
  | { stage: 'play'; pair: Pair; token: string }
  | { stage: 'complete'; uncertain: number; same: number; separate: number }
);

export async function request<T>(route: string, body: Record<string, string>): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 12000);
  try {
    const response = await fetch(`/api/${route}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Same-Firm': 'desktop' },
      body: JSON.stringify(body),
      signal: controller.signal,
      cache: 'no-store',
    });
    if (!response.headers.get('Content-Type')?.includes('application/json')) {
      throw new Error('Open the URL printed by the Python desktop launcher.');
    }
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'The local preview could not complete this request.');
    return data as T;
  } catch (error) {
    if (error instanceof TypeError || (error instanceof DOMException && error.name === 'AbortError')) {
      throw new Error('The local preview did not confirm this request. Retry or reload saved progress.');
    }
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}

const storageKey = 'matchy-contacts-v1-participant';
export function savedParticipant(): string {
  try { return localStorage.getItem(storageKey) || ''; } catch { return ''; }
}
export function rememberParticipant(participant: string): boolean {
  try { localStorage.setItem(storageKey, participant); return true; } catch { return false; }
}
export function forgetParticipant(): void {
  try { localStorage.removeItem(storageKey); } catch { /* The visible code still permits resume. */ }
}
