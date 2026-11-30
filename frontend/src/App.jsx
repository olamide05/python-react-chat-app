import { useEffect, useRef, useState } from 'react'
import { io } from 'socket.io-client'
import { QRCodeSVG } from 'qrcode.react'

const LOBBY = null

export default function App() {
  const socketRef = useRef(null)
  const [me, setMe] = useState(null)
  const [name, setName] = useState('')
  const [error, setError] = useState('')
  const [users, setUsers] = useState([])
  const [messages, setMessages] = useState([])
  const [active, setActive] = useState(LOBBY) // null = lobby, else username
  const [text, setText] = useState('')
  const [unread, setUnread] = useState({})
  const [joinUrl, setJoinUrl] = useState('')
  const [showJoin, setShowJoin] = useState(false)
  const bottomRef = useRef(null)
  const activeRef = useRef(active)
  activeRef.current = active

  useEffect(() => {
    const socket = io()
    socketRef.current = socket
    socket.on('register_result', (r) => {
      if (r.ok) setMe(r.username)
      else setError(r.error)
    })
    socket.on('users', setUsers)
    socket.on('history', setMessages) // replaces local list on (re)connect
    socket.on('message', (m) => {
      setMessages((prev) => [...prev, m])
      // unread tracking: key is the conversation partner (or 'lobby')
      setUnread((u) => {
        const key = m.to ? m.from : 'lobby'
        const open = m.to ? activeRef.current === m.from : activeRef.current === LOBBY
        return open ? u : { ...u, [key]: (u[key] || 0) + 1 }
      })
    })
    // re-register after a reconnect (e.g. Wi-Fi blip)
    socket.on('connect', () => {
      const saved = sessionStorage.getItem('chat-name')
      if (saved) socket.emit('register', saved)
    })
    return () => socket.disconnect()
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, active])

  useEffect(() => {
    fetch('/api/info').then((r) => r.json()).then((d) => setJoinUrl(d.url)).catch(() => {})
  }, [])

  const login = (e) => {
    e.preventDefault()
    setError('')
    sessionStorage.setItem('chat-name', name.trim())
    socketRef.current.emit('register', name.trim())
  }

  const send = (e) => {
    e.preventDefault()
    if (!text.trim()) return
    socketRef.current.emit('message', { text, to: active })
    setText('')
  }

  const open = (target) => {
    setActive(target)
    setUnread((u) => ({ ...u, [target ?? 'lobby']: 0 }))
  }

  if (!me) {
    return (
      <form className="login" onSubmit={login}>
        <h1>Chat</h1>
        <input
          autoFocus
          placeholder="Pick a username"
          maxLength={20}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button disabled={!name.trim()}>Join</button>
        {error && <p className="error">{error}</p>}
      </form>
    )
  }

  const visible = messages.filter((m) =>
    active === LOBBY
      ? !m.to
      : m.to && ((m.from === me && m.to === active) || (m.from === active && m.to === me))
  )

  return (
    <div className="app">
      <aside>
        <div className="me">{me}</div>
        <button onClick={() => setShowJoin((v) => !v)}>Invite</button>
        {showJoin && joinUrl && (
          <div className="invite">
            <QRCodeSVG value={joinUrl} size={140} bgColor="#fff" fgColor="#000" />
            <small>{joinUrl}</small>
          </div>
        )}
        <button className={active === LOBBY ? 'on' : ''} onClick={() => open(LOBBY)}>
          # Lobby {unread.lobby > 0 && <b>{unread.lobby}</b>}
        </button>
        {users
          .filter((u) => u !== me)
          .map((u) => (
            <button key={u} className={active === u ? 'on' : ''} onClick={() => open(u)}>
              {u} {unread[u] > 0 && <b>{unread[u]}</b>}
            </button>
          ))}
      </aside>
      <main>
        <header>{active ?? 'Lobby'}</header>
        <div className="msgs">
          {visible.map((m, i) => (
            <div key={i} className={'msg' + (m.from === me ? ' mine' : '')}>
              {m.from !== me && <span className="from">{m.from}</span>}
              {m.text}
              {m.ts && <span className="time">{new Date(m.ts * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>}
            </div>
          ))}
          <div ref={bottomRef} />
        </div>
        <form className="composer" onSubmit={send}>
          <input
            placeholder="Message"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <button>Send</button>
        </form>
      </main>
    </div>
  )
}
