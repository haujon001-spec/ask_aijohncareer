import React, { useState } from 'react'
import {
  proposeGapCorrection,
  approveProfileUpdate,
  rejectGapCorrection,
  backupOutputsForGapFix,
  runJd
} from '../../utils/jdApi'
import { SECTION_SCHEMAS } from '../../../shared/profileSchema'

// Splits the scorecard "GAPS & RISKS" text into one entry per "- " bullet
// (wrapped continuation lines are joined back onto their bullet).
export function parseGapItems(text) {
  const items = []
  for (const raw of String(text || '').split('\n')) {
    const line = raw.trim()
    if (!line || /^[-–—_=\s]+$/.test(line) || /^\d+\.$/.test(line)) continue
    const bullet = line.match(/^[-•*]\s+(.*)$/)
    if (bullet) items.push(bullet[1])
    else if (items.length) items[items.length - 1] += ` ${line}`
  }
  return items
}

function boldify(text) {
  return String(text)
    .split(/(\*\*[^*]+\*\*)/g)
    .map((part, i) =>
      part.startsWith('**') && part.endsWith('**') ? <strong key={i}>{part.slice(2, -2)}</strong> : <React.Fragment key={i}>{part}</React.Fragment>
    )
}

function draftLines(item) {
  if (item.operation === 'upsertEntry') {
    return Object.entries(item.entry || {}).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join('; ') : v}`)
  }
  return item.items || []
}

// One challengeable gap. Flow: note -> (optional follow-up answers) -> polished
// draft -> Approve (back up outputs, save to profile, regenerate all three
// documents) or Reject (discard, nothing written).
function GapChallenge({ gap, jdFile, llm, customModel, onRegenerated }) {
  const [open, setOpen] = useState(false)
  const [conversation, setConversation] = useState([])
  const [input, setInput] = useState('')
  const [questions, setQuestions] = useState(null)
  const [draft, setDraft] = useState(null) // { proposalId, summary, items }
  const [busy, setBusy] = useState(null) // 'thinking' | 'saving' | 'regenerating'
  const [error, setError] = useState(null)

  const reset = () => {
    setConversation([])
    setInput('')
    setQuestions(null)
    setDraft(null)
    setError(null)
  }

  const send = async () => {
    const text = input.trim()
    if (!text) return
    const next = [...conversation, { role: 'user', text }]
    setConversation(next)
    setInput('')
    setQuestions(null)
    setError(null)
    setBusy('thinking')
    try {
      const res = await proposeGapCorrection({ jdFile, gap, conversation: next, llm, customModel })
      if (res.status === 'needs_followup') {
        setConversation([...next, { role: 'assistant', text: res.questions.join('\n') }])
        setQuestions(res.questions)
      } else if (res.status === 'draft') {
        setDraft({ proposalId: res.proposalId, summary: res.summary, items: res.items })
      } else {
        setError(
          'The assistant could not turn that into a verifiable profile addition. Try adding more specific detail in your own words (what you led or did, and the outcome).'
        )
        setConversation(next.slice(0, -1))
        setInput(text)
      }
    } catch (err) {
      setError(err.message)
      setConversation(next.slice(0, -1))
      setInput(text)
    } finally {
      setBusy(null)
    }
  }

  const reject = async () => {
    try {
      await rejectGapCorrection(draft.proposalId)
    } catch {
      // pending drafts expire by themselves after 24h; nothing was written either way
    }
    reset()
  }

  const approve = async () => {
    setError(null)
    let stage = 'saving'
    try {
      setBusy('saving')
      await backupOutputsForGapFix(jdFile)
      await approveProfileUpdate({ proposalId: draft.proposalId, approvedItemIds: draft.items.map((i) => i.id) })
      stage = 'regenerating'
      setBusy('regenerating')
      const response = await runJd({
        jdFile,
        llm,
        mode: 'all',
        refreshBlueprint: false,
        generateDocx: true,
        generatePdf: false,
        resumeAdjustment: false,
        customModel
      })
      if (response.cancelled) throw new Error('Regeneration was cancelled; the profile was already updated.')
      reset()
      onRegenerated({ ...response, customModel })
    } catch (err) {
      setError(
        stage === 'regenerating'
          ? `Profile updated, but regeneration failed: ${err.message}. Re-run the JD from the JD Run step.`
          : err.message
      )
    } finally {
      setBusy(null)
    }
  }

  if (!open) {
    return (
      <button type="button" className="jd-button-copy" onClick={() => setOpen(true)}>
        This gap is wrong — fix it
      </button>
    )
  }

  const working = busy !== null
  return (
    <div className="jd-details" style={{ margin: '8px 0 14px', padding: 12 }}>
      <div style={{ fontSize: 13, color: 'var(--portal-text-muted)', marginBottom: 8 }}>
        Challenging: <em>{gap}</em>
      </div>

      {conversation.map((m, i) => (
        <div key={i} style={{ marginBottom: 6, fontSize: 13.5 }}>
          <strong>{m.role === 'user' ? 'You' : 'Assistant'}:</strong>{' '}
          <span style={{ whiteSpace: 'pre-wrap' }}>{m.text}</span>
        </div>
      ))}

      {!draft && (
        <>
          <textarea
            rows={4}
            value={input}
            disabled={working}
            placeholder={
              questions
                ? 'Answer the question(s) above…'
                : 'In your own words: what do you actually know or did that covers this gap? Rough wording and typos are fine — it will be polished for you to review.'
            }
            onChange={(e) => setInput(e.target.value)}
            style={{ width: '100%' }}
          />
          <div style={{ marginTop: 8, display: 'flex', gap: 8 }}>
            <button type="button" className="jd-button" onClick={send} disabled={working || !input.trim()}>
              {busy === 'thinking' ? 'Thinking…' : questions ? 'Send answer' : 'Send'}
            </button>
            <button type="button" className="jd-button-secondary" onClick={() => { reset(); setOpen(false) }} disabled={working}>
              Cancel
            </button>
          </div>
        </>
      )}

      {draft && (
        <div>
          <strong>Review the polished wording</strong>
          {draft.summary && <p style={{ margin: '6px 0', fontSize: 13 }}>{draft.summary}</p>}
          {draft.items.map((item) => (
            <div key={item.id} className="jd-history-job" style={{ margin: '8px 0', padding: 10 }}>
              <div style={{ fontSize: 12, color: 'var(--portal-text-muted)' }}>
                Will be added to: {SECTION_SCHEMAS[item.section]?.label || item.section}
                {item.identity ? ` · ${Object.values(item.identity).filter(Boolean).join(' · ')}` : ''}
                {item.field ? ` · ${item.field}` : ''}
              </div>
              {draftLines(item).map((line, i) => (
                <div key={i} style={{ fontSize: 14, margin: '4px 0' }}>{boldify(line)}</div>
              ))}
              <div style={{ fontSize: 12, color: 'var(--portal-text-muted)' }}>
                <em>Based on your words:</em> "{item.groundingQuote}"
              </div>
            </div>
          ))}
          <div className="jd-banner jd-banner--warning" style={{ marginTop: 8 }}>
            Approve saves this to <code>john_profile.json</code> (backed up first), then regenerates the Scorecard, Resume and Cover
            Letter with <strong>{llm === 'custom' ? 'your custom model' : llm}</strong> — this takes a few minutes and uses LLM credits.
            Today's current documents are backed up first. Reject changes nothing.
            <div style={{ marginTop: 10, display: 'flex', gap: 8 }}>
              <button type="button" className="jd-button" onClick={approve} disabled={working}>
                {busy === 'saving' ? 'Saving…' : busy === 'regenerating' ? 'Regenerating all three documents…' : 'Approve & regenerate'}
              </button>
              <button type="button" className="jd-button-secondary" onClick={reject} disabled={working}>
                Reject
              </button>
            </div>
          </div>
        </div>
      )}

      {error && <div className="jd-banner jd-banner--error" style={{ marginTop: 8 }}>{error}</div>}
    </div>
  )
}

export default GapChallenge
