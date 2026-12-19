import { FormEvent, useEffect, useState } from 'react'
import { Layout } from '@/components/layout/Layout'
import { authService } from '@/services/authService'
import { User } from '@/types/auth'
import axios from 'axios'

export const ProfilePage = () => {
  const [user, setUser] = useState<User | null>(null)
  const [provider, setProvider] = useState<'openai' | 'gemini'>('openai')
  const [apiKey, setApiKey] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    authService.getProfile().then((profile: User) => {
      setUser(profile)
      if (profile.llmClient) setProvider(profile.llmClient)
    }).catch(() => setError('Unable to load your profile.'))
  }, [])

  const save = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const updated = await authService.updateProfile({ llmClient: provider, apiKey })
      setUser(updated)
      setApiKey('')
      setMessage('API key saved.')
    } catch (err) {
      if (axios.isAxiosError(err) && err.response?.data?.code === 'LLM_ENCRYPTION_NOT_CONFIGURED') {
        setError('API key storage is not configured on the server. Contact the administrator.')
      } else {
        setError('Unable to save the API key. Please try again.')
      }
    } finally {
      setBusy(false)
    }
  }

  const remove = async () => {
    if (!window.confirm('Delete your saved API key?')) return
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const updated = await authService.updateProfile({ llmClient: null, apiKey: null })
      setUser(updated)
      setApiKey('')
      setMessage('API key deleted.')
    } catch {
      setError('Unable to delete the API key. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Layout>
      <div className="max-w-xl space-y-6">
        <h1 className="text-3xl font-bold text-gray-900">Profile</h1>
        {user && <p>{user.firstName} {user.lastName} · {user.email}</p>}
        <section className="bg-white rounded-lg shadow-sm p-6 space-y-4">
          <h2 className="text-xl font-semibold">AI provider</h2>
          {user && <p>{user.hasApiKey ? `A key for ${user.llmClient === 'openai' ? 'OpenAI' : 'Gemini'} is saved.` : 'No API key saved.'}</p>}
          <form onSubmit={save} className="space-y-4">
            <div className="flex gap-2">
              <label className="sr-only" htmlFor="provider">Provider</label>
              <select id="provider" value={provider} onChange={(event) => setProvider(event.target.value as 'openai' | 'gemini')}>
                <option value="openai">OpenAI</option>
                <option value="gemini">Gemini</option>
              </select>
              <label className="sr-only" htmlFor="api-key">API key</label>
              <input id="api-key" className="flex-1 min-w-0" type="password" autoComplete="off" required value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder="Enter API key" />
            </div>
            <button type="submit" className="btn btn-primary" disabled={busy || !user}>Save key</button>
            {user?.hasApiKey && <button type="button" className="ml-4 text-red-700" disabled={busy} onClick={remove}>Delete key</button>}
          </form>
          {message && <p role="status">{message}</p>}
          {error && <p role="alert" className="text-red-700">{error}</p>}
        </section>
      </div>
    </Layout>
  )
}
