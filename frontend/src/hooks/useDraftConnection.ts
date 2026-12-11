import { useEffect, useRef, useState } from 'react'
import type { Room, Session } from '../types'

/** Reconnect transport and estimate server time; game decisions stay on the server. */
export function useDraftConnection(session: Session | null, onError: (message: string) => void) {
  const [room, setRoom] = useState<Room | null>(null)
  const [status, setStatus] = useState('Conectando')
  const [now, setNow] = useState(Date.now() / 1000)
  const socket = useRef<WebSocket | null>(null)
  const offset = useRef(0)

  useEffect(() => {
    if (room?.phase !== 'auction') return
    setNow(Date.now() / 1000 + offset.current)
    const interval = setInterval(() => setNow(Date.now() / 1000 + offset.current), 100)
    return () => clearInterval(interval)
  }, [room?.phase])

  useEffect(() => {
    if (!session) return
    let stopped = false
    let retry: ReturnType<typeof setTimeout>
    let current: WebSocket
    function connect() {
      setStatus('Conectando')
      current = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/${session!.code}`)
      socket.current = current
      current.onopen = () => {
        if (!stopped) current.send(JSON.stringify({ token: session!.token }))
      }
      current.onmessage = event => {
        try {
          const data = JSON.parse(event.data)
          if (data.type === 'error') onError(data.message)
          if (data.type === 'state') {
            offset.current = data.room.server_time - Date.now() / 1000
            setRoom(data.room)
            setStatus('Online')
          }
        } catch {
          onError('O servidor enviou uma resposta inválida. Atualize a página para reconectar.')
        }
      }
      current.onclose = event => {
        if (stopped) return
        setStatus(event.code === 4001 ? 'Conectado em outra aba' : event.code === 1008 ? 'Sessão inválida' : 'Reconectando')
        if (![4001, 1008].includes(event.code)) retry = setTimeout(connect, 1500)
      }
      current.onerror = () => setStatus('Falha de conexão')
    }
    connect()
    return () => { stopped = true; clearTimeout(retry); current.close(); socket.current = null }
  }, [session, onError])

  return { room, setRoom, status, now, socket }
}
