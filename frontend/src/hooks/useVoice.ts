import { useRef, useState } from 'react'

/* eslint-disable @typescript-eslint/no-explicit-any */
const Recognition: any = typeof window !== 'undefined' &&
  ((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition)

/** Browser speech-to-text (en-IN understands Hinglish in Latin script). */
export function useVoice(onText: (text: string) => void) {
  const [listening, setListening] = useState(false)
  const current = useRef<any>(null)
  const toggle = () => {
    if (listening) return current.current?.stop()
    const recognition = new Recognition()
    recognition.lang = 'en-IN'
    recognition.onresult = (event: any) => onText(event.results[0][0].transcript)
    recognition.onend = recognition.onerror = () => setListening(false)
    current.current = recognition
    recognition.start()
    setListening(true)
  }
  return { supported: Boolean(Recognition), listening, toggle }
}
