import { useCallback, useEffect, useRef, useState } from 'react'

/* eslint-disable @typescript-eslint/no-explicit-any */
/**
 * One voice system for the whole app, built on the browser's Web Speech APIs:
 *  - speech-to-text (SpeechRecognition) with interim text, language choice and readable error messages
 *  - text-to-speech (speechSynthesis) with mute, stop, no duplicate replies, and interruption.
 * Listening always cancels speech (so Genie never hears itself) and so does typing or sending.
 */
const getRecognition = (): any => typeof window === 'undefined' ? null : (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
const hasSynthesis = () => typeof window !== 'undefined' && 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window

export type VoiceLang = 'en-IN' | 'hi-IN'
export const VOICE_LANGS: { value: VoiceLang; label: string }[] = [
  { value: 'en-IN', label: 'English / Hinglish' }, { value: 'hi-IN', label: 'हिन्दी' },
]

const ERRORS: Record<string, string> = {
  'not-allowed': 'Microphone access is blocked. Allow the microphone for this site in your browser settings, then try again.',
  'service-not-allowed': 'Speech recognition is blocked by the browser or device settings.',
  'audio-capture': 'No microphone was found. Connect one and try again.',
  'no-speech': "I didn't hear anything. Tap the microphone and speak again.",
  'network': 'Speech recognition could not reach its service. Check your internet connection (Chrome sends audio to Google for this).',
  'language-not-supported': 'This browser does not support that language for voice input.',
}

/** Turn a reply into something pleasant to hear. */
export function speakable(text: string): string {
  return text
    .replace(/```[\s\S]*?```/g, ' ').replace(/[*_#`>|]/g, '')
    .replace(/₹\s?([\d,]+(?:\.\d+)?)/g, (_, n: string) => `${n.replace(/,/g, '')} rupees`)
    .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu, '')
    .replace(/\s*\n+\s*/g, '. ').replace(/\s{2,}/g, ' ').trim()
}

function chunks(text: string): string[] {  // long utterances get cut off by some browsers, so speak sentence by sentence
  const parts = text.match(/[^.!?।]+[.!?।]*\s*/g) ?? [text]
  const out: string[] = []
  for (const p of parts) out.length && out[out.length - 1].length + p.length < 160 ? out[out.length - 1] += p : out.push(p)
  return out.slice(0, 8)  // never read an essay aloud
}

const MUTE_KEY = 'twiggy.voice.muted'
const readMuted = () => { try { return localStorage.getItem(MUTE_KEY) === '1' } catch { return false } }

export function useVoice(opts: { lang: VoiceLang; onInterim: (text: string) => void; onFinal: (text: string) => void }) {
  const Recognition = getRecognition()
  const [listening, setListening] = useState(false)
  const [processing, setProcessing] = useState(false)   // between the end of speech and the final transcript
  const [error, setError] = useState('')
  const [speaking, setSpeaking] = useState(false)
  const [muted, setMuted] = useState(readMuted)
  const recognition = useRef<any>(null)
  const lastSpoken = useRef('')
  const optsRef = useRef(opts)
  optsRef.current = opts
  const voices = useRef<SpeechSynthesisVoice[]>([])

  useEffect(() => {
    if (!hasSynthesis()) return
    const load = () => { voices.current = window.speechSynthesis.getVoices() }
    load()
    window.speechSynthesis.addEventListener?.('voiceschanged', load)
    return () => window.speechSynthesis.removeEventListener?.('voiceschanged', load)
  }, [])

  const stopSpeaking = useCallback(() => {
    if (hasSynthesis()) window.speechSynthesis.cancel()
    setSpeaking(false)
  }, [])

  const stopListening = useCallback(() => { recognition.current?.abort?.(); recognition.current = null; setListening(false); setProcessing(false) }, [])

  const start = useCallback(() => {
    if (!Recognition) return
    stopSpeaking()          // interrupt Genie, and keep the microphone from hearing it
    setError('')
    const r = new Recognition()
    r.lang = optsRef.current.lang
    r.interimResults = true
    r.continuous = false
    r.maxAlternatives = 1
    let finalText = ''
    r.onstart = () => setListening(true)
    r.onresult = (event: any) => {
      let interim = ''
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript
        if (event.results[i].isFinal) finalText += piece; else interim += piece
      }
      optsRef.current.onInterim((finalText + interim).trim())
    }
    r.onspeechend = () => setProcessing(true)
    r.onerror = (event: any) => {
      if (event.error === 'aborted') return
      setError(ERRORS[event.error] ?? `Voice input failed (${event.error ?? 'unknown error'}). You can type instead.`)
    }
    r.onend = () => {
      setListening(false); setProcessing(false)
      if (recognition.current === r) recognition.current = null
      const text = finalText.trim()
      if (text) optsRef.current.onFinal(text)
    }
    recognition.current = r
    try { r.start() } catch { setError('Voice input could not start. Wait a moment and try again.'); recognition.current = null }
  }, [Recognition, stopSpeaking])

  const toggleListening = useCallback(() => { recognition.current ? recognition.current.stop() : start() }, [start])  // stop() still delivers what was heard

  const speak = useCallback((text: string, key = text) => {
    if (muted || !hasSynthesis() || key === lastSpoken.current) return   // never repeat the same reply
    const clean = speakable(text)
    if (!clean) return
    lastSpoken.current = key
    try {
      window.speechSynthesis.cancel()
      const hindi = /[\u0900-\u097F]/.test(clean)
      const lang = hindi ? 'hi-IN' : 'en-IN'
      const voice = voices.current.find(v => v.lang === lang) ?? voices.current.find(v => v.lang.startsWith(lang.slice(0, 2)))
      const list = chunks(clean)
      list.forEach((part, i) => {
        const u = new SpeechSynthesisUtterance(part)
        u.lang = lang
        if (voice) u.voice = voice
        if (i === 0) u.onstart = () => setSpeaking(true)
        if (i === list.length - 1) u.onend = u.onerror = () => setSpeaking(false)
        window.speechSynthesis.speak(u)
      })
    } catch { setSpeaking(false) }  // speech is a nicety: a browser quirk must never break the chat
  }, [muted])

  const toggleMute = useCallback(() => {
    setMuted(m => {
      try { localStorage.setItem(MUTE_KEY, m ? '0' : '1') } catch { /* ignore */ }
      if (!m) stopSpeaking()
      return !m
    })
  }, [stopSpeaking])

  useEffect(() => () => { recognition.current?.abort?.(); if (hasSynthesis()) window.speechSynthesis.cancel() }, [])

  return {
    inputSupported: Boolean(Recognition), outputSupported: hasSynthesis(),
    listening, processing, speaking, muted, error, clearError: () => setError(''),
    toggleListening, stopListening, speak, stopSpeaking, toggleMute,
  }
}
