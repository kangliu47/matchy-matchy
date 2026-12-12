import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { forgetParticipant, rememberParticipant, request, savedParticipant } from './api';
import type { Decision, Pair, Session } from './api';
import './styles.css';
import { keyboardAction } from './keyboard';
import { fieldsAgree } from './matching';

const options: { value: Decision; label: string; detail: string }[] = [
  { value: 'same', label: 'Same person', detail: 'Evidence supports one person' },
  { value: 'separate', label: 'Keep separate', detail: 'Evidence supports different people' },
  { value: 'abstain', label: 'Not enough evidence', detail: 'Evidence is missing or conflicting' },
];

function EvidenceBoard({ pair, highlight, setHighlight }: { pair: Pair; highlight: boolean; setHighlight: (value: boolean) => void }) {
  const fields = [
    ['First name', 'first_name'], ['Last name', 'last_name'], ['Employer', 'employer'],
    ['Occupation', 'occupation'], ['Region', 'location'], ['Profile reference', 'profile'], ['Source', 'source'],
  ] as const;
  return <section className="board" aria-label="Record comparison">
    <div className="spotting"><label><input type="checkbox" checked={highlight} onChange={event => setHighlight(event.target.checked)} /> Highlight matching fields</label><span>Equal text only · shared names are not proof.</span></div>
    <table>
      <colgroup><col className="field-column" /><col /><col /></colgroup>
      <thead><tr><th scope="col">Compare the evidence</th><th scope="col">Record A</th><th scope="col">Record B</th></tr></thead>
      <tbody>{fields.map(([label, field]) => {
        const agrees = highlight && fieldsAgree(pair.left[field], pair.right[field]);
        return <tr key={field}>
          <th scope="row">{label}</th>
          {(['left', 'right'] as const).map(side => <td key={side} className={`${field.endsWith('name') ? 'record-name' : ''} ${agrees ? 'agreement' : ''}`}>
            {pair[side][field].trim() || <span className="missing">Not provided</span>}
            {agrees && <span className="agreement-label">Equal text<span className="sr-only"> after case, Unicode and spacing normalization; not proof of identity</span></span>}
          </td>)}
        </tr>;
      })}</tbody>
    </table>
    <div className="source"><h2>Source evidence</h2><div>{pair.evidence.map((clue, index) => <p key={index}>{clue}</p>)}</div></div>
  </section>;
}

function App() {
  const [highlight, setHighlight] = useState(true);
  const [session, setSession] = useState<Session | null>(null);
  const [resumeCode, setResumeCode] = useState(savedParticipant);
  const [choice, setChoice] = useState<Decision | null>(null);
  const [explanation, setExplanation] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [storageAvailable, setStorageAvailable] = useState(true);
  const [retryVote, setRetryVote] = useState<Record<string, string> | null>(null);
  const inFlight = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const feedback = useRef<HTMLDivElement>(null);
  const errorBox = useRef<HTMLDivElement>(null);

  const accept = (next: Session) => {
    setStorageAvailable(rememberParticipant(next.participant));
    setResumeCode(next.participant);
    setSession(next);
    setChoice(null);
    setExplanation('');
    setRetryVote(null);
  };
  async function perform(action: () => Promise<void>) {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError('');
    try { await action(); }
    catch (caught) { setError(caught instanceof Error ? caught.message : 'Unable to confirm this request. Please retry.'); }
    finally { inFlight.current = false; setBusy(false); }
  }
  const load = (route: string, body: Record<string, string>) => perform(async () => accept(await request<Session>(route, body)));

  // Resume only an existing local code. Never create a participant on mount.
  useEffect(() => {
    const participant = savedParticipant();
    if (participant) void load('state', { participant });
  }, []);
  useEffect(() => { heading.current?.focus(); }, [session]);
  useEffect(() => { if (explanation) feedback.current?.focus(); }, [explanation]);
  useEffect(() => { if (error) errorBox.current?.focus(); }, [error]);

  function pause() {
    forgetParticipant();
    setSession(null);
    setChoice(null);
    setExplanation('');
    setRetryVote(null);
    setError('');
  }
  function submit() {
    if (!session || !choice) return;
    if (session.stage === 'practice') {
      if (explanation) void load('practice/complete', { participant: session.participant });
      else void perform(async () => {
        const result = await request<{ explanation: string }>('practice/explain', { participant: session.participant, decision: choice });
        setExplanation(result.explanation);
      });
    } else if (session.stage === 'play') {
      const body = retryVote || { participant: session.participant, token: session.token, decision: choice };
      // Preserve this exact request until a confirmed response or explicit reload.
      // A response can be lost after SQLite commits; retries must not change it.
      void perform(async () => {
        setRetryVote(body);
        accept(await request<Session>('vote', body));
      });
    }
  }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const action = keyboardAction(event);
      if (action === 'block-repeat') { event.preventDefault(); return; }
      if (action === null || inFlight.current) return;
      if (action === 'confirm') {
        event.preventDefault();
        if (!session) void load('start', {});
        else if (session.stage === 'complete') pause();
        else submit();
      } else if (session && session.stage !== 'complete' && !explanation && !retryVote) {
        event.preventDefault();
        const index = options.findIndex(option => option.value === choice);
        const next = typeof action === 'number' ? action : index < 0 ? (action === 'right' ? 0 : 2) : (index + (action === 'right' ? 1 : 2)) % 3;
        setChoice(options[next].value);
        document.querySelector<HTMLInputElement>(`input[value="${options[next].value}"]`)?.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [session, choice, explanation, retryVote]);

  const active = session && session.stage !== 'complete';
  return <main className="shell" aria-busy={busy}>
    <header className="topbar"><span className="brand">Matchy <span className="brand-mark">Matchy</span></span>
      <span className="quiet">Case files <span className="divider">/</span> Synthetic records only</span>
      {session && <button className="text-button" disabled={busy} onClick={pause}>Pause / change participant</button>}
    </header>

    {error && <div className="error" role="alert" tabIndex={-1} ref={errorBox}>
      <span>{error}{retryVote && ' The current submission may already be saved; retry sends the same choice.'}</span>
      {session && <button disabled={busy} onClick={() => void load('state', { participant: session.participant })}>Reload saved progress</button>}
    </div>}

    {!session && <section className="welcome">
      <div className="eyebrow">Investigation desk · 01 practice + 10 blind comparisons</div>
      <h1 ref={heading} tabIndex={-1}>Two records.<br />One person?</h1>
      <p className="lead">Look beyond a shared name. Compare the evidence, make a proposal, or flag what you cannot establish.</p>
      <p className="quiet welcome-description">One unscored practice, then ten fictional contact comparisons. No timer, no speed rewards. Your choices are proposals; nothing is merged.</p>
      <button className="primary" disabled={busy} onClick={() => void load('start', {})}>{busy ? 'Opening…' : 'Start with practice'} <kbd>Enter</kbd></button>
      <p className="key-guide"><kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> choose · <kbd>Enter</kbd> confirm · <kbd>Tab</kbd> reach every control</p>
      <form className="resume" onSubmit={event => { event.preventDefault(); void load('resume', { participant: resumeCode.trim().toLowerCase() }); }}>
        <label htmlFor="participant">Already started? Resume with your participant code</label>
        <div><input id="participant" autoComplete="off" spellCheck={false} maxLength={24} value={resumeCode} onChange={event => setResumeCode(event.target.value)} disabled={busy} /><button disabled={busy || !resumeCode.trim()}>Resume saved round</button></div>
      </form>
      <p className="fine-print">Saved on this computer’s preview database. Participant codes help you resume; they are not verified identities.</p>
    </section>}

    {active && <>
      <section className="intro">
        <div><div className="eyebrow" role="status">{session.stage === 'practice' ? 'Practice · unscored' : `Case file ${String(session.submitted + 1).padStart(2, '0')} / ${String(session.total).padStart(2, '0')} · ${session.submitted} submitted`}</div>
          <h1 ref={heading} tabIndex={-1}>Do these describe the same person?</h1>
          <p className="quiet">Shared names are not proof. Missing or conflicting evidence can stay uncertain.</p></div>
        {session.stage === 'play' && <nav aria-label={`Card ${session.submitted + 1} of ${session.total}`}><ol className="steps">{Array.from({ length: session.total }, (_, index) => <li key={index} className={index === session.submitted ? 'current' : ''} aria-current={index === session.submitted ? 'step' : undefined}><span className="sr-only">Card </span>{index + 1}<span className="sr-only">{index < session.submitted ? ', submitted' : index === session.submitted ? ', current' : ', upcoming'}</span></li>)}</ol></nav>}
      </section>
      <div className="case-file" key={`${session.participant}-${session.stage}-${session.submitted}`}><div className="file-tab">{session.stage === 'practice' ? 'Training file / explained' : `File ${String(session.submitted + 1).padStart(2, '0')} / evidence enclosed`}</div><EvidenceBoard pair={session.pair} highlight={highlight} setHighlight={setHighlight} /></div>
      <section className="decision" aria-label="Your proposal">
        <fieldset disabled={busy || !!retryVote || !!explanation}>
          <legend>Your proposal<span className="quiet">{session.stage === 'practice' ? ' · practice choices are never counted' : ' · choose what the evidence supports'}</span></legend>
          <div className="choices">{options.map((option, index) => <label key={option.value} className={`choice ${choice === option.value ? 'selected' : ''}`}>
            <input type="radio" name="decision" value={option.value} aria-keyshortcuts={String(index + 1)} checked={choice === option.value} onChange={() => setChoice(option.value)} />
            <kbd aria-hidden="true">{index + 1}</kbd><span><strong>{option.label}</strong><span className="choice-detail">{option.detail}</span></span>
          </label>)}</div>
        </fieldset>
        {explanation && <div className="explanation" role="status" tabIndex={-1} ref={feedback}><strong>What the evidence establishes</strong><p>{explanation}</p></div>}
        <div className="submit-row"><p className="quiet">{session.stage === 'practice' ? '1 / 2 / 3 or ← → choose. Enter opens the explanation.' : '1 / 2 / 3 or ← → choose. Enter saves and opens the next file.'}</p>
          <button className="primary" disabled={busy || !choice} onClick={submit}>{busy ? 'Confirming…' : session.stage === 'practice' ? (explanation ? 'Begin ten comparisons →' : 'Explain practice') : retryVote ? 'Retry submission →' : 'Submit proposal →'} <kbd>Enter</kbd></button>
        </div>
      </section>
    </>}

    {session?.stage === 'complete' && <section className="completion">
      <div className="eyebrow">Deck complete · investigation debrief</div><h1 ref={heading} tabIndex={-1}>{session.submitted} votes submitted.</h1>
      <p>{session.same} same-person proposals · {session.separate} keep-separate proposals</p>
      <p className="lead">{session.uncertain} uncertain {session.uncertain === 1 ? 'case' : 'cases'} flagged.</p>
      <p>Your proposals are saved for steward review. 0 automatic merges. No records have been resolved or merged.</p>
      <p className="quiet">Thank you for making room for uncertainty. A steward must check the evidence before any record change.</p>
      <button className="primary" onClick={pause}>Return to start <kbd>Enter</kbd></button>
    </section>}

    <footer>
      {session ? <div className="resume-note"><span>Resume code</span><code>{session.participant}</code><span>{storageAvailable ? 'Remembered in this browser' : 'Browser storage unavailable — keep this code'}</span></div> : <span>Shared names are not proof of identity</span>}
      <span>Local preview · proposals for steward review</span>
    </footer>
  </main>;
}

createRoot(document.getElementById('root')!).render(<App />);
